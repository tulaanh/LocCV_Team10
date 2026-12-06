import csv
import io
import logging
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select, func, case, update, delete, text
from sqlalchemy.exc import IntegrityError

from ..ai import PROMPT_VERSION, cache_key, job_snapshot
from ..job_availability import expired
from ..auth import candidate, recruiter
from ..database import get_db
from ..embeddings import EmbeddingFailure, cosine_similarity, ensure_cv_embedding, ensure_job_embedding, vector_from
from ..files import make_text_cv, store_upload
from ..notifications import notify_recruiter
from ..models import AIUsage, Analysis, AnalysisReview, Application, CV, CVEmbedding, JobEmbedding, RecruiterNotification, StatusNotification, User, now
from ..presenters import analysis_data, application_data, paginate, paginate_applications, timestamp
from ..rubric import RECOMMENDATION_LABELS, RECOMMENDATIONS, evaluate_screening
from ..schemas import AnalysisInput, ApplicationInput, RecruiterCVTextInput, StatusInput
from .jobs import owned_job, require_job

router = APIRouter(prefix="/api")
logger = logging.getLogger("uvicorn.error").getChild("recommendations")


@router.get("/me/ai-status")
def ai_status(request: Request, user=Depends(recruiter), db=Depends(get_db)):
    settings = request.app.state.settings
    day = datetime.now(timezone.utc).date().isoformat()
    usage = db.get(AIUsage, day)
    used = usage.requests if usage else 0
    return {"enabled": settings.ai_configured and settings.worker_enabled,
            "used": used, "limit": settings.ai_daily_limit, "remaining": max(0, settings.ai_daily_limit - used),
            "day": day, "timezone": "UTC"}


def enqueue(db, application, job, settings):
    if not application.ai_consent:
        return None
    cv = db.get(CV, application.cv_id)
    key = cache_key(cv, job, settings.analysis_model, settings.ai_temperature, settings.ai_consensus_runs)
    task = db.scalar(select(Analysis).where(Analysis.application_id == application.id, Analysis.cache_key == key))
    if task:
        if task.status == "failed":
            task.status, task.error, task.debug_output, task.attempts, task.updated_at = "pending", None, None, 0, now()
        return task
    task = Analysis(application_id=application.id, job_id=job.id, revision=job.revision, cache_key=key,
                    model=settings.analysis_model, prompt_version=PROMPT_VERSION, snapshot=job_snapshot(job))
    cached = db.scalar(select(Analysis).where(Analysis.cache_key == key, Analysis.status == "completed").limit(1))
    if cached:
        task.status, task.score, task.recommendation, task.result = "completed", cached.score, cached.recommendation, cached.result
        notify_recruiter(db, application, job, "analysis_completed")
    db.add(task)
    return task


@router.post("/jobs/{job_id}/applications", status_code=201)
def apply(job_id: str, body: ApplicationInput, request: Request, from_recommendations: bool = False,
          user=Depends(candidate), db=Depends(get_db)):
    job = require_job(db, job_id)
    if not job.is_open:
        raise HTTPException(409, "Tin tuyển dụng đã đóng.")
    if expired(job):
        raise HTTPException(409, "Tin tuyển dụng đã hết hạn.")
    if not body.agreed:
        raise HTTPException(422, "Bạn cần đồng ý gửi hồ sơ cho nhà tuyển dụng.")
    cv = db.get(CV, body.cvId)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(403, "CV không thuộc tài khoản của bạn.")
    application = Application(job_id=job.id, candidate_id=user.id, cv_id=cv.id, source="website",
                              candidate_name=user.name or user.email, cover=body.cover, ai_consent=body.aiConsent)
    db.add(application)
    db.flush()
    notify_recruiter(db, application, job, "application_received")
    enqueue(db, application, job, request.app.state.settings)
    db.commit()
    if from_recommendations:
        logger.info("recommendation_conversion action=application")
    return application_data(application, db, request.app.state.settings)


@router.get("/jobs/{job_id}/applications/{application_id}")
def get_recruiter_application(job_id: str, application_id: str, request: Request,
                              user=Depends(recruiter), db=Depends(get_db)):
    owned_job(db, job_id, user)
    application = db.get(Application, application_id)
    if not application or application.job_id != job_id:
        raise HTTPException(404, "Không tìm thấy hồ sơ.")
    return application_data(application, db, request.app.state.settings)


@router.get("/jobs/{job_id}/applications")
def list_applications(job_id: str, request: Request, applicationId: str | None = None,
                      page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                      user=Depends(recruiter), db=Depends(get_db)):
    owned_job(db, job_id, user)
    statement = select(Application).where(Application.job_id == job_id)
    if applicationId:
        statement = statement.where(Application.id == applicationId)
    return paginate_applications(db, statement.order_by(Application.created_at.desc(), Application.id),
                                 request.app.state.settings, page, pageSize)


@router.patch("/applications/{application_id}/status")
def change_status(application_id: str, body: StatusInput, request: Request, user=Depends(recruiter), db=Depends(get_db)):
    application = db.scalar(select(Application).where(Application.id == application_id).with_for_update())
    if not application:
        raise HTTPException(404, "Không tìm thấy hồ sơ.")
    job = owned_job(db, application.job_id, user)
    if application.status != body.status:
        previous = application.status
        changed = db.execute(update(Application).where(Application.id == application.id,
                             Application.status == previous).values(status=body.status))
        if not changed.rowcount:
            db.refresh(application)
            if application.status != body.status:
                raise HTTPException(409, "Hồ sơ vừa thay đổi trạng thái. Hãy tải lại và thử lại.")
        elif application.candidate_id:
            db.add(StatusNotification(application_id=application.id, candidate_id=application.candidate_id,
                                      previous_status=previous, status=body.status, job_title=job.title))
    db.commit()
    return application_data(application, db, request.app.state.settings)


@router.delete("/applications/{application_id}")
def withdraw_application(application_id: str, user=Depends(candidate), db=Depends(get_db)):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(404, "Không tìm thấy hồ sơ.")
    if application.candidate_id != user.id:
        raise HTTPException(403, "Bạn không có quyền rút hồ sơ này.")
    analysis_ids = list(db.scalars(select(Analysis.id).where(Analysis.application_id == application.id)))
    if analysis_ids:
        db.execute(delete(AnalysisReview).where(AnalysisReview.analysis_id.in_(analysis_ids)))
    db.execute(delete(Analysis).where(Analysis.application_id == application.id))
    db.execute(delete(StatusNotification).where(StatusNotification.application_id == application.id))
    db.execute(delete(RecruiterNotification).where(RecruiterNotification.application_id == application.id))
    db.delete(application)
    db.commit()
    return {"withdrawn": True, "id": application_id}


@router.post("/jobs/{job_id}/cv-imports", status_code=201)
def import_cvs(job_id: str, request: Request, files: list[UploadFile] = File(...), authorized: bool = Form(False),
               user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    if not job.is_open:
        raise HTTPException(409, "Tin tuyển dụng đã đóng; không nhận thêm CV. Hồ sơ hiện có vẫn được xem xét.")
    if not authorized:
        raise HTTPException(422, "Cần xác nhận quyền sử dụng CV và gửi nội dung sang AI.")
    if not 1 <= len(files) <= 10:
        raise HTTPException(422, "Mỗi đợt nhận từ 1 đến 10 CV.")
    items = []
    for upload in files:
        cv = None
        try:
            cv = store_upload(upload, user.id, request.app.state.storage)
            db.add(cv)
            db.flush()
            application = Application(job_id=job.id, cv_id=cv.id, source="recruiter_upload", candidate_name=cv.filename, ai_consent=True)
            db.add(application)
            db.flush()
            enqueue(db, application, job, request.app.state.settings)
            db.commit()
            items.append({"filename": upload.filename, "accepted": True, "application": application_data(application, db, request.app.state.settings)})
        except HTTPException as error:
            db.rollback()
            if cv:
                request.app.state.storage.delete(cv.storage_path)
            items.append({"filename": upload.filename, "accepted": False, "error": error.detail})
        except Exception:
            db.rollback()
            if cv:
                request.app.state.storage.delete(cv.storage_path)
            raise
    return {"items": items, "accepted": sum(item["accepted"] for item in items), "total": len(items)}


@router.post("/jobs/{job_id}/cv-imports/text", status_code=201)
def import_text_cv(job_id: str, body: RecruiterCVTextInput, request: Request, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    if not job.is_open:
        raise HTTPException(409, "Tin tuyển dụng đã đóng; không nhận thêm CV. Hồ sơ hiện có vẫn được xem xét.")
    if not body.authorized:
        raise HTTPException(422, "Cần xác nhận quyền sử dụng CV và gửi nội dung sang AI.")
    cv = make_text_cv(body.text, user.id)
    db.add(cv)
    db.flush()
    application = Application(job_id=job.id, cv_id=cv.id, source="recruiter_upload", candidate_name=body.name, ai_consent=True)
    db.add(application)
    db.flush()
    enqueue(db, application, job, request.app.state.settings)
    db.commit()
    return application_data(application, db, request.app.state.settings)


@router.post("/jobs/{job_id}/analyses", status_code=202)
def start_analyses(job_id: str, body: AnalysisInput, request: Request, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    statement = select(Application).where(Application.job_id == job_id)
    if body.applicationIds:
        statement = statement.where(Application.id.in_(body.applicationIds))
    applications = db.scalars(statement).all()
    if body.applicationIds and len(applications) != len(set(body.applicationIds)):
        raise HTTPException(404, "Có hồ sơ không thuộc tin tuyển dụng.")
    tasks = [task for item in applications if (task := enqueue(db, item, job, request.app.state.settings)) is not None]
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Đã có yêu cầu phân tích trùng. Vui lòng tải lại kết quả.") from None
    return {"items": [analysis_data(task, job.revision) for task in tasks], "skipped": len(applications) - len(tasks)}


@router.get("/jobs/{job_id}/candidate-search")
async def search_candidates(job_id: str, limit: int = Query(20, ge=1, le=100),
                            threshold: float = Query(0.0, ge=-1.0, le=1.0),
                            request: Request = None, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    settings = request.app.state.settings
    candidates = db.scalars(
        select(CV).join(User, CV.owner_id == User.id).where(
            User.role == "candidate", CV.discoverable.is_(True)
        )
    ).all()
    if not candidates:
        return {"items": [], "total": 0, "limit": limit, "threshold": threshold,
                "embeddingFailures": 0, "model": settings.embedding_model}
    embedding_failures = 0
    try:
        job_embedding = await ensure_job_embedding(db, job, settings)
        for cv in candidates:
            try:
                await ensure_cv_embedding(db, cv, settings)
            except EmbeddingFailure as error:
                embedding_failures += 1
                logger.warning("candidate_embedding_failed cv_id=%s reason=%s", cv.id, error)
                continue
        db.commit()
    except EmbeddingFailure as error:
        db.rollback()
        raise HTTPException(503, f"Không thể tìm kiếm bằng embedding: {error}") from None

    def result_item(cv_id, cv_name, filename, score, created_at):
        imported = db.scalar(select(Application.id).where(
            Application.job_id == job.id,
            Application.cv_id == cv_id,
        ))
        return {
            "cvId": cv_id,
            "candidateName": cv_name or "Ứng viên",
            "filename": filename,
            "score": round(score, 6),
            "createdAt": timestamp(created_at),
            "imported": imported is not None,
        }

    if db.get_bind().dialect.name == "postgresql":
        rows = db.execute(text(
            "SELECT cv.cv_id, COALESCE(NULLIF(u.name, ''), u.email) AS candidate_name, "
            "       c.filename, c.created_at, 1 - (cv.embedding <=> job.embedding) AS score "
            "FROM cv_embeddings AS cv "
            "JOIN job_embeddings AS job ON job.model = cv.model "
            "JOIN cvs AS c ON c.id = cv.cv_id "
            "JOIN users AS u ON u.id = c.owner_id "
            "WHERE job.job_id = :job_id AND job.revision = :revision "
            "  AND job.model = :model AND u.role = 'candidate' AND c.discoverable = true "
            "  AND 1 - (cv.embedding <=> job.embedding) >= :threshold "
            "ORDER BY cv.embedding <=> job.embedding ASC "
            "LIMIT :limit"
        ), {
            "job_id": job.id,
            "revision": job.revision,
            "model": settings.embedding_model,
            "threshold": threshold,
            "limit": limit,
        }).all()
        items = [result_item(row.cv_id, row.candidate_name, row.filename, float(row.score), row.created_at) for row in rows]
    else:
        ranked = []
        embeddings = db.scalars(
            select(CVEmbedding).join(CV, CVEmbedding.cv_id == CV.id).join(User, CV.owner_id == User.id)
            .where(CVEmbedding.model == settings.embedding_model,
                   CVEmbedding.dimensions == settings.embedding_dimensions,
                   User.role == "candidate", CV.discoverable.is_(True))
        ).all()
        job_vector = vector_from(job_embedding.embedding)
        for cv_embedding in embeddings:
            cv = db.get(CV, cv_embedding.cv_id)
            owner = db.get(User, cv.owner_id)
            score = cosine_similarity(vector_from(cv_embedding.embedding), job_vector)
            if score >= threshold:
                ranked.append((score, cv, owner))
        ranked.sort(key=lambda row: row[0], reverse=True)
        items = [
            result_item(cv.id, owner.name or owner.email, cv.filename, score, cv.created_at)
            for score, cv, owner in ranked[:limit]
        ]
    return {"items": items, "total": len(items), "limit": limit, "threshold": threshold,
            "embeddingFailures": embedding_failures,
            "model": settings.embedding_model}


@router.post("/jobs/{job_id}/candidate-search/{cv_id}/import", status_code=201)
def import_search_candidate(job_id: str, cv_id: str, request: Request, user=Depends(recruiter),
                            db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    if not job.is_open or expired(job):
        raise HTTPException(409, "Tin tuyển dụng đã đóng hoặc hết hạn; không thể thêm ứng viên.")
    cv = db.get(CV, cv_id)
    if not cv or not cv.discoverable:
        raise HTTPException(404, "Không tìm thấy CV.")
    owner = db.get(User, cv.owner_id)
    if not owner or owner.role != "candidate":
        raise HTTPException(404, "Không tìm thấy ứng viên.")
    existing = db.scalar(select(Application).where(
        Application.job_id == job.id,
        ((Application.cv_id == cv.id) | (Application.candidate_id == owner.id)),
    ))
    if existing:
        raise HTTPException(409, "Ứng viên này đã có trong tin tuyển dụng.")
    application = Application(
        job_id=job.id,
        candidate_id=owner.id,
        cv_id=cv.id,
        source="website",
        candidate_name=owner.name or owner.email,
        ai_consent=False,
    )
    db.add(application)
    try:
        db.flush()
        enqueue(db, application, job, request.app.state.settings)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ứng viên này đã có trong tin tuyển dụng.") from None
    return application_data(application, db)


def ranked_tasks(db, job, settings):
    rows = db.scalars(select(Analysis).where(Analysis.job_id == job.id, Analysis.revision == job.revision,
                                           Analysis.prompt_version == PROMPT_VERSION)).all()
    rows.sort(key=lambda row: (
        row.status != "completed", -(row.score or 0), -(row.semantic_score or -1), row.created_at
    ))
    return rows


def _analysis_matches_query(task, candidate_name: str | None, keyword: str) -> bool:
    result = task.result or {}
    haystack = "\n".join([
        candidate_name or "",
        str(result.get("summary") or ""),
        " ".join(str(skill) for skill in (result.get("extractedSkills") or [])),
        str(task.error or ""),
    ]).casefold()
    return keyword in haystack


@router.get("/jobs/{job_id}/analyses")
def get_analyses(job_id: str, request: Request, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                 bucket: Literal["all", "interview", "clarify", "hold", "processing"] = "all",
                 q: str = Query("", max_length=100), user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    current_model = request.app.state.settings.analysis_model
    filters = [Analysis.job_id == job.id, Analysis.revision == job.revision,
               Analysis.prompt_version == PROMPT_VERSION]
    grouped = dict(db.execute(select(Analysis.status, func.count()).where(*filters).group_by(Analysis.status)).all())
    counts = {status: grouped.get(status, 0) for status in ("pending", "running", "completed", "failed")}
    rec_grouped = dict(db.execute(select(Analysis.recommendation, func.count()).where(*filters, Analysis.status == "completed").group_by(Analysis.recommendation)).all())
    recommendation_counts = {rec: rec_grouped.get(rec, 0) for rec in RECOMMENDATIONS}
    filtered_filters = list(filters)
    if bucket in RECOMMENDATIONS:
        filtered_filters.extend([Analysis.status == "completed", Analysis.recommendation == bucket])
    elif bucket == "processing":
        filtered_filters.append(Analysis.status.in_(("pending", "running", "failed")))
    order = (case((Analysis.status == "completed", 0), else_=1), Analysis.score.desc().nullslast(), Analysis.created_at, Analysis.id)
    start = (page - 1) * pageSize
    keyword = q.strip().casefold()
    if keyword:
        rows = db.execute(
            select(Analysis, Application.candidate_name, Application.status, Application.cv_id)
            .join(Application, Application.id == Analysis.application_id)
            .where(*filtered_filters).order_by(*order)
        ).all()
        matched = [row for row in rows if _analysis_matches_query(row[0], row[1], keyword)]
        filtered_total = len(matched)
        items = [
            analysis_data(task, job.revision, candidate_name, include_debug=True, current_model=current_model,
                          application_status=app_status, cv_id=cv_id)
            for task, candidate_name, app_status, cv_id in matched[start:start + pageSize]
        ]
    else:
        filtered_total = sum(counts.values()) if bucket == "all" else (
            db.scalar(select(func.count()).select_from(Analysis).where(*filtered_filters)) or 0
        )
        tasks = db.scalars(select(Analysis).where(*filtered_filters).order_by(*order).offset(start).limit(pageSize)).all()
        app_rows = {
            row.id: row
            for row in db.execute(
                select(Application.id, Application.candidate_name, Application.status, Application.cv_id)
                .where(Application.id.in_([task.application_id for task in tasks]))
            )
        } if tasks else {}
        items = [
            analysis_data(
                task, job.revision,
                app_rows[task.application_id].candidate_name if task.application_id in app_rows else None,
                include_debug=True, current_model=current_model,
                application_status=app_rows[task.application_id].status if task.application_id in app_rows else None,
                cv_id=app_rows[task.application_id].cv_id if task.application_id in app_rows else None,
            )
            for task in tasks
        ]
    return {"items": items, "total": filtered_total, "unfilteredTotal": sum(counts.values()),
            "page": page, "pageSize": pageSize, "counts": counts,
            "recommendationCounts": recommendation_counts, "revision": job.revision}


def csv_safe(value):
    value = str(value if value is not None else "")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value


@router.get("/jobs/{job_id}/results.csv")
def export_results(job_id: str, request: Request, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Hồ sơ", "Nguồn", "Trạng thái AI", "Đề xuất sàng lọc", "Yêu cầu bắt buộc", "Yêu cầu ưu tiên", "Nhận xét HR", "Phiên bản yêu cầu", "Model"])
    for task in ranked_tasks(db, job, request.app.state.settings):
        application = db.get(Application, task.application_id)
        rec_label = RECOMMENDATION_LABELS.get(task.recommendation, "") if task.status == "completed" else ""
        req_ratio, pref_ratio = "", ""
        criteria = (task.snapshot or {}).get("criteria") or (task.snapshot or {}).get("rubric") or []
        if task.status == "completed" and task.result and criteria and task.result.get("requirementMatches"):
            try:
                summary = evaluate_screening(task.result["requirementMatches"], criteria)["summary"]
                req = summary["required"]
                pref = summary["preferred"]
                req_ratio = f"{req['met']}/{req['total']} đạt" if req["total"] else "—"
                pref_ratio = f"{pref['met']}/{pref['total']} đạt" if pref["total"] else "—"
            except ValueError:
                pass
        review_status = "Cần xem thủ công" if task.status == "failed" else task.status
        summary = "" if task.status == "failed" else (task.result or {}).get("summary", "")
        writer.writerow([csv_safe(value) for value in [application.candidate_name, application.source, review_status,
                         rec_label, req_ratio, pref_ratio, summary, task.revision, task.model]])
    return Response("\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="loccv-results.csv"'})

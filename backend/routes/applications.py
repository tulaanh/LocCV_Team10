import csv
import io

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from ..ai import PROMPT_VERSION, cache_key, job_snapshot
from ..auth import candidate, recruiter
from ..database import get_db
from ..embeddings import EmbeddingFailure, ensure_cv_embedding, ensure_job_embedding, cosine_similarity, vector_from
from ..files import store_text, store_upload
from ..models import Analysis, Application, CV, CVEmbedding, User, now
from ..presenters import analysis_data, application_data, paginate, timestamp
from ..schemas import AnalysisInput, ApplicationInput, RecruiterCVTextInput, StatusInput
from .jobs import owned_job, require_job

router = APIRouter(prefix="/api")


def enqueue(db, application, job, settings):
    if not application.ai_consent:
        return None
    cv = db.get(CV, application.cv_id)
    key = cache_key(cv, job, settings.analysis_model)
    task = db.scalar(select(Analysis).where(Analysis.application_id == application.id, Analysis.cache_key == key))
    if task:
        if task.status == "failed":
            task.status, task.error, task.attempts, task.updated_at = "pending", None, 0, now()
        return task
    task = Analysis(application_id=application.id, job_id=job.id, revision=job.revision, cache_key=key,
                    model=settings.analysis_model, prompt_version=PROMPT_VERSION, snapshot=job_snapshot(job))
    cached = db.scalar(select(Analysis).where(Analysis.cache_key == key, Analysis.status == "completed").limit(1))
    if cached:
        task.status, task.score, task.result = "completed", cached.score, cached.result
    db.add(task)
    return task


@router.post("/jobs/{job_id}/applications", status_code=201)
def apply(job_id: str, body: ApplicationInput, request: Request, user=Depends(candidate), db=Depends(get_db)):
    job = require_job(db, job_id)
    if not job.is_open:
        raise HTTPException(409, "Tin tuyển dụng đã đóng.")
    if not body.agreed:
        raise HTTPException(422, "Bạn cần đồng ý gửi hồ sơ cho nhà tuyển dụng.")
    cv = db.get(CV, body.cvId)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(403, "CV không thuộc tài khoản của bạn.")
    application = Application(job_id=job.id, candidate_id=user.id, cv_id=cv.id, source="website",
                              candidate_name=user.name or user.email, cover=body.cover, ai_consent=body.aiConsent)
    db.add(application)
    try:
        db.flush()
        enqueue(db, application, job, request.app.state.settings)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Bạn đã ứng tuyển vào tin này.") from None
    return application_data(application, db)


@router.get("/jobs/{job_id}/applications")
def list_applications(job_id: str, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(recruiter), db=Depends(get_db)):
    owned_job(db, job_id, user)
    return paginate(db, select(Application).where(Application.job_id == job_id).order_by(Application.created_at.desc()), lambda row: application_data(row, db), page, pageSize)


@router.patch("/applications/{application_id}/status")
def change_status(application_id: str, body: StatusInput, user=Depends(recruiter), db=Depends(get_db)):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(404, "Không tìm thấy hồ sơ.")
    owned_job(db, application.job_id, user)
    application.status = body.status
    db.commit()
    return application_data(application, db)


@router.post("/jobs/{job_id}/cv-imports", status_code=201)
def import_cvs(job_id: str, request: Request, files: list[UploadFile] = File(...), authorized: bool = Form(False),
               user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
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
            duplicate = db.scalar(select(Application.id).join(CV, Application.cv_id == CV.id).where(Application.job_id == job.id, CV.content_hash == cv.content_hash, Application.cv_id != cv.id))
            if duplicate:
                raise HTTPException(409, "CV này đã có trong tin tuyển dụng.")
            application = Application(job_id=job.id, cv_id=cv.id, source="recruiter_upload", candidate_name=cv.filename, ai_consent=True)
            db.add(application)
            db.flush()
            enqueue(db, application, job, request.app.state.settings)
            db.commit()
            items.append({"filename": upload.filename, "accepted": True, "application": application_data(application, db)})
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
    if not body.authorized:
        raise HTTPException(422, "Cần xác nhận quyền sử dụng CV và gửi nội dung sang AI.")
    cv = store_text(body.text, user.id, request.app.state.storage)
    try:
        db.add(cv)
        db.flush()
        duplicate = db.scalar(select(Application.id).join(CV, Application.cv_id == CV.id).where(Application.job_id == job.id, CV.content_hash == cv.content_hash, Application.cv_id != cv.id))
        if duplicate:
            raise HTTPException(409, "CV này đã có trong tin tuyển dụng.")
        application = Application(job_id=job.id, cv_id=cv.id, source="recruiter_upload", candidate_name=body.name, ai_consent=True)
        db.add(application)
        db.flush()
        enqueue(db, application, job, request.app.state.settings)
        db.commit()
    except Exception:
        db.rollback()
        request.app.state.storage.delete(cv.storage_path)
        raise
    return application_data(application, db)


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
    try:
        job_embedding = await ensure_job_embedding(db, job, settings)
        candidates = db.scalars(
            select(CV).join(User, CV.owner_id == User.id).where(User.role == "candidate")
        ).all()
        for cv in candidates:
            try:
                await ensure_cv_embedding(db, cv, settings)
            except EmbeddingFailure:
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
            "  AND job.model = :model AND u.role = 'candidate' "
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
                   User.role == "candidate")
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
            "model": settings.embedding_model}


@router.post("/jobs/{job_id}/candidate-search/{cv_id}/import", status_code=201)
def import_search_candidate(job_id: str, cv_id: str, request: Request, user=Depends(recruiter),
                            db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    cv = db.get(CV, cv_id)
    if not cv:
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
        ai_consent=True,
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
    rows.sort(key=lambda row: (row.status != "completed", -(row.score or 0), -(row.semantic_score or -1), row.created_at))
    return rows


@router.get("/jobs/{job_id}/analyses")
def get_analyses(job_id: str, request: Request, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                 user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    tasks = ranked_tasks(db, job, request.app.state.settings)
    counts = {status: sum(task.status == status for task in tasks) for status in ("pending", "running", "completed", "failed")}
    start = (page - 1) * pageSize
    return {"items": [analysis_data(task, job.revision, db.get(Application, task.application_id).candidate_name,
                                    request.app.state.settings.analysis_model) for task in tasks[start:start + pageSize]],
            "total": len(tasks), "page": page, "pageSize": pageSize, "counts": counts, "revision": job.revision}


def csv_safe(value):
    value = str(value if value is not None else "")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value


@router.get("/jobs/{job_id}/results.csv")
def export_results(job_id: str, request: Request, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Hồ sơ", "Nguồn", "Trạng thái", "Điểm", "Độ tương đồng ngữ nghĩa", "Nhận xét", "Phiên bản yêu cầu", "Model"])
    for task in ranked_tasks(db, job, request.app.state.settings):
        application = db.get(Application, task.application_id)
        writer.writerow([csv_safe(value) for value in [application.candidate_name, application.source, task.status,
                         task.score if task.score is not None else "",
                         task.semantic_score if task.semantic_score is not None else "",
                         (task.result or {}).get("summary", task.error or ""), task.revision, task.model]])
    return Response("\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="loccv-results.csv"'})

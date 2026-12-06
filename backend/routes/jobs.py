import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import load_only

from ..ai import AnalysisFailure, error_code, ground_job_requirements, job_snapshot, reserve_ai_request
from ..auth import recruiter
from ..criteria import CriteriaUnavailable, find_job_requirement_examples, retrieve_job_draft_context, suggest_criteria, suggest_skills, text_key
from ..database import get_db
from ..job_availability import eligible_jobs
from ..models import Company, CriterionSuggestionIndex, Job, JobRecommendationVector, uid
from ..recommendation_worker import embed_job_now
from ..recommendations import MODEL as RECOMMENDATION_EMBEDDING_MODEL, job_embedding_text
from ..presenters import company_data, job_card_data, job_data, paginate_jobs
from ..schemas import (
    CriterionSuggestionInput, CriterionSuggestionResult, JobDraftInput, JobDraftResult, JobDraftSource, JobInput,
    JobRequirementExamples, SkillSuggestionInput, SkillSuggestionResult,
)

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)


def require_job(db, job_id):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy việc làm.")
    return job


def owned_job(db, job_id, user):
    row = db.execute(
        select(Job, Company.owner_id).join(Company).where(Job.id == job_id)
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Không tìm thấy việc làm.")
    job, owner_id = row
    if owner_id != user.id:
        raise HTTPException(403, "Bạn không có quyền truy cập tin tuyển dụng này.")
    return job


@router.get("/jobs")
def list_jobs(q: str = Query("", max_length=100), location: str = "Tất cả địa điểm", category: str = "Tất cả",
              page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), db=Depends(get_db)):
    statement = select(Job).where(eligible_jobs())
    if q.strip():
        keyword = q.strip().casefold().replace('/', '//').replace('%', '/%').replace('_', '/_')
        pattern = f"%{keyword}%"
        statement = statement.where(or_(*[func.lower(column).like(pattern, escape="/") for column in [Job.title, Job.category, Company.name]]))
    if location != "Tất cả địa điểm":
        statement = statement.where(Job.location == location)
    if category != "Tất cả":
        statement = statement.where(Job.category == category)
    return paginate_jobs(db, statement.order_by(Job.created_at.desc(), Job.id), page, pageSize)


@router.get("/me/jobs")
def my_jobs(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(recruiter), db=Depends(get_db)):
    statement = select(Job).where(Company.owner_id == user.id).order_by(Job.created_at.desc())
    return paginate_jobs(db, statement, page, pageSize)


@router.get("/me/recruiter-overview")
def recruiter_overview(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(recruiter), db=Depends(get_db)):
    company = db.scalar(select(Company).where(Company.owner_id == user.id))
    statement = select(Job).where(Company.owner_id == user.id).order_by(Job.created_at.desc(), Job.id)
    return {"company": company_data(company) if company else None, "jobs": paginate_jobs(db, statement, page, pageSize)}


@router.get("/me/jobs/{job_id}")
def my_job(job_id: str, user=Depends(recruiter), db=Depends(get_db)):
    return job_data(owned_job(db, job_id, user), db)


@router.post("/me/criteria-suggestions", response_model=CriterionSuggestionResult, dependencies=[Depends(recruiter)])
def criteria_suggestions(body: CriterionSuggestionInput, request: Request, db=Depends(get_db)):
    index = db.get(CriterionSuggestionIndex, text_key(body.category))
    try:
        return suggest_criteria(index, body, request.app.state.criteria_embedder,
                                request.app.state.settings.criteria_min_similarity)
    except CriteriaUnavailable as error:
        raise HTTPException(503, str(error) or "Tạm thời chưa thể gợi ý tiêu chí. Vui lòng thử lại.") from None


@router.post("/me/skill-suggestions", response_model=SkillSuggestionResult, dependencies=[Depends(recruiter)])
def skill_suggestions(body: SkillSuggestionInput, request: Request, db=Depends(get_db)):
    indexes = db.scalars(select(CriterionSuggestionIndex)).all()
    try:
        return suggest_skills(indexes, body.description, request.app.state.criteria_embedder,
                              request.app.state.settings.criteria_topic_min_similarity)
    except CriteriaUnavailable as error:
        raise HTTPException(503, str(error) or "Tạm thời chưa thể gợi ý kỹ năng. Vui lòng thử lại.") from None


@router.get("/jobs/{job_id}")
def get_job(job_id: str, includeRelated: bool = False, db=Depends(get_db)):
    if not includeRelated:
        return job_data(require_job(db, job_id), db)

    target = select(Job.id, Job.company_id, Job.category).where(Job.id == job_id).subquery()
    is_target = Job.id == target.c.id
    same_company = Job.company_id == target.c.company_id
    nearby_open_job = and_(eligible_jobs(), or_(same_company, Job.category == target.c.category))
    rows = db.execute(
        select(Job, Company).join(Company).join(target, or_(is_target, nearby_open_job))
        .order_by(is_target.desc(), same_company.desc(), Job.created_at.desc(), Job.id)
        .limit(4)
    ).all()
    if not rows:
        raise HTTPException(404, "Không tìm thấy việc làm.")
    job, company = rows[0]
    return {
        **job_data(job, db, company),
        "relatedJobs": [job_card_data(related, employer) for related, employer in rows[1:]],
    }


def load_reference_indexes(request: Request):
    state = request.app.state
    with state.sessions() as db:
        return db.scalars(select(CriterionSuggestionIndex).options(load_only(
            CriterionSuggestionIndex.model_version, CriterionSuggestionIndex.items,
            CriterionSuggestionIndex.job_items, CriterionSuggestionIndex.job_vectors,
        ))).all()


@router.post("/me/job-requirement-examples", response_model=JobRequirementExamples, dependencies=[Depends(recruiter)])
def job_requirement_examples(body: JobDraftInput, request: Request):
    try:
        state = request.app.state
        return find_job_requirement_examples(load_reference_indexes(request), body, state.criteria_embedder,
                                             state.settings.criteria_topic_min_similarity)
    except CriteriaUnavailable as error:
        raise HTTPException(503, str(error) or "Chưa thể tìm mẫu TopCV. Vui lòng thử lại.") from None


def load_draft_context(body: JobDraftInput, request: Request):
    state = request.app.state
    return retrieve_job_draft_context(load_reference_indexes(request), body, state.criteria_embedder,
                                      state.settings.criteria_topic_min_similarity)


@router.post("/me/job-drafts", response_model=JobDraftResult, dependencies=[Depends(recruiter)])
async def draft_job(body: JobDraftInput, request: Request):
    settings = request.app.state.settings
    if not (settings.gemini_api_key and settings.gemini_job_draft_model):
        raise HTTPException(503, "Tính năng tạo JD bằng Gemini chưa được bật. Bạn có thể bấm Tiếp tục để điền thủ công.")
    try:
        reserve_ai_request(request.app.state.sessions, settings)
        try:
            references, examples = await run_in_threadpool(load_draft_context, body, request)
        except CriteriaUnavailable:
            logger.warning("TopCV references unavailable for a job draft.")
            references, examples = [], []
        draft = await request.app.state.job_drafter.draft_job(body, examples, references)
        sources = {reference.jobId: JobDraftSource(jobId=reference.jobId, jobTitle=reference.jobTitle)
                   for reference in references}
        for item in examples:
            if item.example and item.example.jobId not in sources:
                example = item.example
                sources[example.jobId] = JobDraftSource(jobId=example.jobId, jobTitle=example.jobTitle)
        return JobDraftResult(**ground_job_requirements(draft, body).model_dump(), sources=list(sources.values()))
    except AnalysisFailure as error:
        raise HTTPException(429, str(error)) from None
    except Exception as error:
        code = error_code(error)
        logger.warning("Job draft failed (%s, %s).", type(error).__name__, code)
        if code == 429:
            raise HTTPException(429, "Dịch vụ AI đang giới hạn lượt gọi. Vui lòng thử lại sau.") from None
        raise HTTPException(502, "Chưa thể tạo JD bằng AI. Bạn có thể thử lại hoặc điền thủ công.") from None


def assign_job(job, body):
    data = body.model_dump()
    for field, column in (("workMode", "work_mode"), ("salaryMin", "salary_min"),
                          ("salaryMax", "salary_max"), ("expiresOn", "expires_on")):
        if field in body.model_fields_set:
            data[column] = data[field]
        data.pop(field)
    data["working_hours"] = data.pop("workingHours")
    data["is_open"] = data.pop("isOpen")
    data["rubric_confirmed"] = data.pop("rubricConfirmed")
    for key, value in data.items():
        setattr(job, key, value)


@router.post("/jobs", status_code=201)
def create_job(body: JobInput, request: Request, background_tasks: BackgroundTasks, user=Depends(recruiter), db=Depends(get_db)):
    company = db.scalar(select(Company).where(Company.owner_id == user.id))
    if not company or not company.name:
        raise HTTPException(422, "Vui lòng cập nhật thông tin doanh nghiệp trước.")
    job = Job(company_id=company.id, revision=1)
    assign_job(job, body)
    db.add(job)
    db.commit()
    background_tasks.add_task(embed_job_now, request.app.state.sessions, request.app.state.criteria_embedder, job.id)
    return job_data(job, db)


@router.put("/jobs/{job_id}")
def update_job(job_id: str, body: JobInput, request: Request, background_tasks: BackgroundTasks, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    previous = job_snapshot(job)
    previous_embedding_text = job_embedding_text(job)
    assign_job(job, body)
    if previous_embedding_text != job_embedding_text(job):
        job.recommendation_key = uid()
    if previous != job_snapshot(job):
        job.revision += 1
    db.commit()
    background_tasks.add_task(embed_job_now, request.app.state.sessions, request.app.state.criteria_embedder, job.id)
    return job_data(job, db)


@router.get("/jobs/{job_id}/embedding")
def get_job_embedding(job_id: str, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    row = db.get(JobRecommendationVector, job.id)
    if row is None:
        return {"jobId": job.id, "status": "not_embedded", "dimension": 0}
    stale = row.version != RECOMMENDATION_EMBEDDING_MODEL or row.source_key != job.recommendation_key
    return {
        "jobId": row.job_id,
        "status": "stale" if stale else "ready",
        "model": row.version,
        "dimension": len(row.embedding) // 4,
        "contentHash": row.content_hash,
        "sourceKey": row.source_key,
    }


@router.post("/jobs/{job_id}/close")
def close_job(job_id: str, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    job.is_open = False
    db.commit()
    return job_data(job, db)

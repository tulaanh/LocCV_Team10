from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select

from ..ai import job_snapshot
from ..auth import recruiter
from ..criteria import CriteriaUnavailable, suggest_criteria, suggest_skills, text_key
from ..database import get_db
from ..models import Company, CriterionSuggestionIndex, Job
from ..presenters import job_data, paginate, paginate_jobs, company_data
from ..schemas import CriterionSuggestionInput, CriterionSuggestionResult, JobInput, SkillSuggestionInput, SkillSuggestionResult

router = APIRouter(prefix="/api")


def require_job(db, job_id):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy việc làm.")
    return job


def owned_job(db, job_id, user):
    job = require_job(db, job_id)
    if db.get(Company, job.company_id).owner_id != user.id:
        raise HTTPException(403, "Bạn không có quyền truy cập tin tuyển dụng này.")
    return job


@router.get("/jobs")
def list_jobs(q: str = Query("", max_length=100), location: str = "Tất cả địa điểm", category: str = "Tất cả",
              page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), db=Depends(get_db)):
    statement = select(Job).join(Company).where(Job.is_open.is_(True))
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
    statement = select(Job).join(Company).where(Company.owner_id == user.id).order_by(Job.created_at.desc())
    return paginate_jobs(db, statement, page, pageSize)


@router.get("/me/recruiter-overview")
def recruiter_overview(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(recruiter), db=Depends(get_db)):
    company = db.scalar(select(Company).where(Company.owner_id == user.id))
    statement = select(Job).join(Company).where(Company.owner_id == user.id).order_by(Job.created_at.desc(), Job.id)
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
    except CriteriaUnavailable:
        raise HTTPException(503, "Tạm thời chưa thể gợi ý tiêu chí. Vui lòng thử lại.") from None


@router.post("/me/skill-suggestions", response_model=SkillSuggestionResult, dependencies=[Depends(recruiter)])
def skill_suggestions(body: SkillSuggestionInput, request: Request, db=Depends(get_db)):
    indexes = db.scalars(select(CriterionSuggestionIndex)).all()
    try:
        return suggest_skills(indexes, body.description, request.app.state.criteria_embedder)
    except CriteriaUnavailable:
        raise HTTPException(503, "Tạm thời chưa thể gợi ý kỹ năng. Vui lòng thử lại.") from None


@router.get("/jobs/{job_id}")
def get_job(job_id: str, db=Depends(get_db)):
    return job_data(require_job(db, job_id), db)


def assign_job(job, body):
    data = body.model_dump()
    data["working_hours"] = data.pop("workingHours")
    data["is_open"] = data.pop("isOpen")
    data["rubric_confirmed"] = data.pop("rubricConfirmed")
    for key, value in data.items():
        setattr(job, key, value)


@router.post("/jobs", status_code=201)
def create_job(body: JobInput, user=Depends(recruiter), db=Depends(get_db)):
    company = db.scalar(select(Company).where(Company.owner_id == user.id))
    if not company or not company.name:
        raise HTTPException(422, "Vui lòng cập nhật thông tin doanh nghiệp trước.")
    job = Job(company_id=company.id, revision=1)
    assign_job(job, body)
    db.add(job)
    db.commit()
    return job_data(job, db)


@router.put("/jobs/{job_id}")
def update_job(job_id: str, body: JobInput, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    previous = job_snapshot(job)
    assign_job(job, body)
    if previous != job_snapshot(job):
        job.revision += 1
    db.commit()
    return job_data(job, db)


@router.post("/jobs/{job_id}/close")
def close_job(job_id: str, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    job.is_open = False
    db.commit()
    return job_data(job, db)

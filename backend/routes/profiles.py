from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select

from ..auth import candidate, current_user, recruiter
from ..database import get_db
from ..models import Application, Company, Job, SavedJob
from ..presenters import application_data, company_data, job_data, paginate, profile, paginate_jobs, paginate_applications
from ..schemas import CompanyInput, ProfileInput

router = APIRouter(prefix="/api")


@router.get("/me")
def me(user=Depends(current_user)):
    return profile(user)


@router.patch("/me")
def update_me(body: ProfileInput, user=Depends(current_user), db=Depends(get_db)):
    user.name = body.name
    if "phone" in body.model_fields_set:
        user.phone = body.phone
    user.details = {**(user.details or {}), **body.model_dump(exclude={"name", "phone"}, exclude_unset=True)}
    db.commit()
    return profile(user)


@router.get("/me/company")
def get_company(user=Depends(recruiter), db=Depends(get_db)):
    company = db.scalar(select(Company).where(Company.owner_id == user.id))
    return company_data(company) if company else None


@router.put("/me/company")
def update_company(body: CompanyInput, user=Depends(recruiter), db=Depends(get_db)):
    company = db.scalar(select(Company).where(Company.owner_id == user.id))
    if company is None:
        company = Company(owner_id=user.id)
        db.add(company)
    company.name, company.info, company.location = body.name, body.info, body.location
    company.details = {**(company.details or {}), **body.model_dump(exclude={"name", "info", "location"}, exclude_unset=True)}
    db.commit()
    return company_data(company)


@router.get("/me/applications")
def my_applications(request: Request, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(candidate), db=Depends(get_db)):
    statement = select(Application).where(Application.candidate_id == user.id).order_by(Application.created_at.desc(), Application.id.desc())
    return paginate_applications(db, statement, request.app.state.settings, page, pageSize)


@router.get("/me/saved-jobs")
def saved_jobs(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(candidate), db=Depends(get_db)):
    statement = select(Job).join(SavedJob, SavedJob.job_id == Job.id).where(SavedJob.user_id == user.id).order_by(Job.created_at.desc())
    return paginate_jobs(db, statement, page, pageSize)


@router.put("/me/saved-jobs/{job_id}")
def save_job(job_id: str, user=Depends(candidate), db=Depends(get_db)):
    if not db.get(Job, job_id):
        raise HTTPException(404, "Không tìm thấy việc làm.")
    if not db.get(SavedJob, (user.id, job_id)):
        db.add(SavedJob(user_id=user.id, job_id=job_id))
        db.commit()
    return {"saved": True}


@router.get("/me/saved-jobs/{job_id}")
def is_saved(job_id: str, user=Depends(candidate), db=Depends(get_db)):
    return {"saved": db.get(SavedJob, (user.id, job_id)) is not None}


@router.delete("/me/saved-jobs/{job_id}")
def unsave_job(job_id: str, user=Depends(candidate), db=Depends(get_db)):
    item = db.get(SavedJob, (user.id, job_id))
    if item:
        db.delete(item)
        db.commit()
    return {"saved": False}

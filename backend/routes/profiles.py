import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, update

from ..auth import candidate, current_user, recruiter
from ..database import get_db
from ..models import Application, Company, Job, SavedJob, StatusNotification, RecruiterNotification, now
from ..presenters import timestamp, company_data, job_data, paginate, profile, paginate_jobs, paginate_applications
from ..schemas import CompanyInput, ProfileInput

router = APIRouter(prefix="/api")
logger = logging.getLogger("uvicorn.error").getChild("recommendations")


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
def my_applications(request: Request, applicationId: str | None = None, jobId: str | None = None, page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(candidate), db=Depends(get_db)):
    statement = select(Application).where(Application.candidate_id == user.id).order_by(Application.created_at.desc(), Application.id.desc())
    if applicationId:
        statement = statement.where(Application.id == applicationId)
    if jobId:
        statement = statement.where(Application.job_id == jobId)
    result = paginate_applications(db, statement, request.app.state.settings, page, pageSize)
    reached = {item["id"]: {"received", item["status"]} for item in result["items"]}
    if reached:
        transitions = select(StatusNotification.application_id, StatusNotification.previous_status,
                             StatusNotification.status).where(StatusNotification.application_id.in_(reached)).distinct()
        for application_id, previous, status in db.execute(transitions):
            reached[application_id].update((previous, status))
        for item in result["items"]:
            item["reachedStatuses"] = sorted(reached[item["id"]])
    return result


@router.get("/me/notifications")
def notifications(page: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=100),
                  user=Depends(current_user), db=Depends(get_db)):
    model = StatusNotification if user.role == "candidate" else RecruiterNotification
    mine = model.candidate_id == user.id if user.role == "candidate" else model.recipient_id == user.id
    statement = select(model).where(mine).order_by(model.id.desc())

    def present(row):
        data = {"id": row.id, "applicationId": row.application_id, "jobTitle": row.job_title,
                "createdAt": timestamp(row.created_at),
                "readAt": timestamp(row.read_at) if row.read_at else None}
        if user.role == "candidate":
            data["status"] = row.status
        else:
            data.update(kind=row.kind, jobId=row.job_id, candidateName=row.candidate_name)
        return data

    result = paginate(db, statement, present, page, pageSize)
    result["unreadCount"] = db.scalar(select(func.count()).select_from(model)
                                     .where(mine, model.read_at.is_(None)))
    return result


@router.put("/me/notifications/{notification_id}/read")
def read_notification(notification_id: int, user=Depends(current_user), db=Depends(get_db)):
    model = StatusNotification if user.role == "candidate" else RecruiterNotification
    recipient = model.candidate_id if user.role == "candidate" else model.recipient_id
    mine = (model.id == notification_id, recipient == user.id)
    if db.scalar(select(model.id).where(*mine)) is None:
        raise HTTPException(404, "Không tìm thấy thông báo.")
    db.execute(update(model).where(*mine, model.read_at.is_(None)).values(read_at=now()))
    db.commit()
    return {"read": True}



@router.get("/me/saved-jobs")
def saved_jobs(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(candidate), db=Depends(get_db)):
    statement = select(Job).join(SavedJob, SavedJob.job_id == Job.id).where(SavedJob.user_id == user.id).order_by(Job.created_at.desc())
    return paginate_jobs(db, statement, page, pageSize)


@router.put("/me/saved-jobs/{job_id}")
def save_job(job_id: str, from_recommendations: bool = False, user=Depends(candidate), db=Depends(get_db)):
    if not db.get(Job, job_id):
        raise HTTPException(404, "Không tìm thấy việc làm.")
    if not db.get(SavedJob, (user.id, job_id)):
        db.add(SavedJob(user_id=user.id, job_id=job_id))
        db.commit()
        if from_recommendations:
            logger.info("recommendation_conversion action=save")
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

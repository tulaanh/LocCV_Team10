from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import load_only

from ..auth import current_user
from ..database import get_db
from ..files import store_text, store_upload
from ..models import Application, CV, Company, Job
from ..presenters import cv_data, paginate
from ..schemas import CVTextInput

router = APIRouter(prefix="/api/cvs")


@router.get("")
def my_cvs(page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100), user=Depends(current_user), db=Depends(get_db)):
    return paginate(db, select(CV).options(load_only(CV.id, CV.filename, CV.created_at)).where(CV.owner_id == user.id).order_by(CV.created_at.desc()), cv_data, page, pageSize)


@router.post("", status_code=201)
def upload_cv(request: Request, file: UploadFile = File(...), user=Depends(current_user), db=Depends(get_db)):
    cv = store_upload(file, user.id, request.app.state.storage)
    return save_cv(cv, request, db)


@router.post("/text", status_code=201)
def create_text_cv(payload: CVTextInput, request: Request, user=Depends(current_user), db=Depends(get_db)):
    if user.role != "candidate":
        raise HTTPException(403, "Chỉ ứng viên có thể nhập CV bằng văn bản.")
    cv = store_text(payload.text, user.id, request.app.state.storage)
    return save_cv(cv, request, db)


def save_cv(cv, request, db):
    db.add(cv)
    try:
        db.commit()
    except Exception:
        db.rollback()
        request.app.state.storage.delete(cv.storage_path)
        raise
    return cv_data(cv)


def accessible_cv(db, cv_id, user):
    cv = db.get(CV, cv_id)
    if not cv:
        raise HTTPException(404, "Không tìm thấy CV.")
    if cv.owner_id == user.id:
        return cv
    if user.role == "recruiter":
        permitted = db.scalar(select(Application.id).join(Job, Application.job_id == Job.id).join(Company).where(Application.cv_id == cv_id, Company.owner_id == user.id).limit(1))
        if permitted:
            return cv
    raise HTTPException(403, "Bạn không có quyền truy cập CV này.")


@router.get("/{cv_id}/download")
def download_cv(cv_id: str, request: Request, user=Depends(current_user), db=Depends(get_db)):
    cv = accessible_cv(db, cv_id, user)
    if cv.storage_path is None:
        return PlainTextResponse(cv.text, headers={"Content-Disposition": 'attachment; filename="CV-van-ban.txt"'})
    return {"url": request.app.state.storage.signed_url(cv.storage_path), "expiresIn": 60}


@router.delete("/{cv_id}")
def delete_cv(cv_id: str, request: Request, user=Depends(current_user), db=Depends(get_db)):
    cv = accessible_cv(db, cv_id, user)
    if cv.owner_id != user.id:
        raise HTTPException(403, "Chỉ người tải lên được xóa CV.")
    if db.scalar(select(Application.id).where(Application.cv_id == cv.id).limit(1)):
        raise HTTPException(409, "CV đang gắn với hồ sơ ứng tuyển; không thể xóa.")
    if cv.storage_path is not None:
        request.app.state.storage.delete(cv.storage_path)
    db.delete(cv)
    db.commit()
    return {"deleted": True}

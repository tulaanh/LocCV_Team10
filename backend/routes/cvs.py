from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select

from ..auth import candidate, current_user
from ..database import get_db
from ..files import store_text, store_upload
from ..models import Application, CV, CVEmbedding, Company, Job
from ..presenters import cv_data
from ..schemas import CVDiscoverabilityInput, CVTextInput

router = APIRouter(prefix="/api/cvs")


@router.get("")
def list_my_cvs(user=Depends(candidate), db=Depends(get_db)):
    cvs = db.scalars(select(CV).where(CV.owner_id == user.id).order_by(CV.created_at.desc(), CV.id)).all()
    return {"items": [cv_data(cv) for cv in cvs], "total": len(cvs)}


@router.post("", status_code=201)
async def upload_cv(request: Request, file: UploadFile = File(...), discoverable: bool = Form(False),
                    user=Depends(current_user), db=Depends(get_db)):
    cv = store_upload(file, user.id, request.app.state.storage)
    cv.discoverable = discoverable
    return await save_cv(cv, request, db)


@router.post("/text", status_code=201)
async def create_text_cv(payload: CVTextInput, request: Request, user=Depends(current_user), db=Depends(get_db)):
    if user.role != "candidate":
        raise HTTPException(403, "Chỉ ứng viên có thể nhập CV bằng văn bản.")
    cv = store_text(payload.text, user.id, request.app.state.storage)
    cv.discoverable = payload.discoverable
    return await save_cv(cv, request, db)


async def save_cv(cv, request, db):
    db.add(cv)
    try:
        db.commit()
    except Exception:
        db.rollback()
        request.app.state.storage.delete(cv.storage_path)
        raise
    return cv_data(cv)


@router.patch("/{cv_id}/discoverability")
def update_cv_discoverability(cv_id: str, body: CVDiscoverabilityInput,
                              user=Depends(candidate), db=Depends(get_db)):
    cv = db.get(CV, cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(404, "Không tìm thấy CV.")
    cv.discoverable = body.discoverable
    if not body.discoverable:
        embedding = db.scalar(select(CVEmbedding).where(CVEmbedding.cv_id == cv.id))
        if embedding:
            db.delete(embedding)
    db.commit()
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
    if request.app.state.settings.local_mode:
        return request.app.state.storage.download(cv.storage_path, cv.filename)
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

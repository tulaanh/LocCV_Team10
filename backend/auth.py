from dataclasses import dataclass

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError

from .database import get_db
from .models import User

bearer = HTTPBearer(auto_error=False)


@dataclass
class Identity:
    id: str
    email: str
    role: str
    name: str = ""


def get_identity(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        raise HTTPException(401, "Vui lòng đăng nhập.")
    settings = request.app.state.settings
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(503, "Chưa cấu hình Supabase Auth.")
    try:
        response = httpx.get(
            f"{settings.supabase_url}/auth/v1/user",
            headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {credentials.credentials}"},
            timeout=10,
        )
    except httpx.RequestError:
        raise HTTPException(503, "Dịch vụ đăng nhập tạm thời không khả dụng.") from None
    if response.status_code in (401, 403):
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
    if response.status_code != 200:
        raise HTTPException(503, "Không xác minh được phiên đăng nhập.")
    data = response.json()
    metadata = data.get("user_metadata") or {}
    # Only these two self-service roles exist. No admin role can be supplied.
    role = metadata.get("role", "candidate")
    if role not in ("candidate", "recruiter"):
        role = "candidate"
    return Identity(data["id"], data.get("email", ""), role, str(metadata.get("name", ""))[:120])


def current_user(identity: Identity = Depends(get_identity), db=Depends(get_db)):
    user = db.get(User, identity.id)
    if user is None:
        user = User(id=identity.id, email=identity.email, role=identity.role, name=identity.name)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            user = db.get(User, identity.id)
    # Once created, role is owned by our DB, not mutable user_metadata.
    return user


def recruiter(user=Depends(current_user)):
    if user.role != "recruiter":
        raise HTTPException(403, "Chức năng dành cho nhà tuyển dụng.")
    return user


def candidate(user=Depends(current_user)):
    if user.role != "candidate":
        raise HTTPException(403, "Chức năng dành cho ứng viên.")
    return user

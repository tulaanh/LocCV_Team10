"""Authentication and file storage for an explicitly enabled loopback development server."""
import hashlib
import hmac
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Literal

from .auth import Identity
from .config import ROOT

DATA = ROOT / "artifacts" / "local-data"
COOKIE = "loccv_local_session"
router = APIRouter(prefix="/api/local-auth")


def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "accounts.db", timeout=20)
    db.execute("CREATE TABLE IF NOT EXISTS accounts (id TEXT PRIMARY KEY, email TEXT UNIQUE, password TEXT, role TEXT, name TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id TEXT, expires INTEGER)")
    return db


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    result = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + result.hex()


def guard(request: Request):
    if not request.app.state.settings.local_mode:
        raise HTTPException(404, "Không tìm thấy chức năng.")
    if request.client and request.client.host not in ("127.0.0.1", "::1", "testclient"):
        raise HTTPException(403, "Chỉ hỗ trợ truy cập local.")
    host = urlsplit("//" + request.headers.get("host", "")).hostname
    if host not in ("localhost", "127.0.0.1", "::1", "testserver"):
        raise HTTPException(403, "Chỉ hỗ trợ tên máy local.")
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if origin and (urlsplit(origin).hostname not in ("localhost", "127.0.0.1", "::1")):
            raise HTTPException(403, "Nguồn yêu cầu không hợp lệ.")


def identity(request: Request):
    guard(request)
    token = request.cookies.get(COOKIE, "")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with connect() as db:
        row = db.execute(
            "SELECT accounts.id, accounts.email, accounts.role, accounts.name FROM sessions "
            "JOIN accounts ON accounts.id = sessions.user_id WHERE sessions.token = ? AND sessions.expires > ?",
            (digest, int(time.time())),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Vui lòng đăng nhập.")
    return Identity(*row)


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)


class Registration(Login):
    name: str = Field(min_length=1, max_length=120)
    role: Literal["candidate", "recruiter"]


def start_session(db, user_id, response):
    token = secrets.token_urlsafe(32)
    expires = int(time.time()) + 7 * 86400
    db.execute("DELETE FROM sessions WHERE expires <= ?", (int(time.time()),))
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (hashlib.sha256(token.encode()).hexdigest(), user_id, expires))
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=7 * 86400, path="/")


@router.post("/register", dependencies=[Depends(guard)])
def register(body: Registration, response: Response):
    email = body.email.strip().lower()
    if "@" not in email or not body.name.strip():
        raise HTTPException(422, "Vui lòng nhập email và họ tên hợp lệ.")
    with connect() as db:
        user_id = str(uuid4())
        try:
            db.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?)",
                       (user_id, email, password_hash(body.password), body.role, body.name.strip()))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Email này đã được đăng ký.") from None
        start_session(db, user_id, response)
    return {"ok": True}


@router.post("/login", dependencies=[Depends(guard)])
def login(body: Login, response: Response):
    with connect() as db:
        row = db.execute("SELECT id, password FROM accounts WHERE email = ?", (body.email.strip().lower(),)).fetchone()
        if not row or not hmac.compare_digest(password_hash(body.password, row[1].split(":")[0]), row[1]):
            raise HTTPException(401, "Email hoặc mật khẩu không đúng.")
        start_session(db, row[0], response)
    return {"ok": True}


@router.post("/logout", dependencies=[Depends(guard)])
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE, "")
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE token = ?", (hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


class LocalStorage:
    def __init__(self):
        self.root = (DATA / "cvs").resolve()

    def resolve(self, path):
        target = (self.root / path).resolve()
        if not target.is_relative_to(self.root):
            raise HTTPException(400, "Đường dẫn CV không hợp lệ.")
        return target

    def put(self, path, content, mime):
        target = self.resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(content)

    def delete(self, path):
        self.resolve(path).unlink(missing_ok=True)

    def download(self, path, filename):
        target = self.resolve(path)
        if not target.is_file():
            raise HTTPException(404, "Không tìm thấy tệp CV local.")
        return FileResponse(target, filename=filename)

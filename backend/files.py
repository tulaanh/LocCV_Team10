"""Bounded file extraction and Supabase private object storage."""
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from docx import Document
from fastapi import HTTPException, UploadFile

from .models import CV, uid
from .config import ROOT
from .text_clean import clean_extracted_text

MAX_BYTES = 5 * 1024 * 1024
MAX_TEXT = 30_000
MIME = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def extract_pdf(content):
    try:
        process = subprocess.run(
            [sys.executable, "-m", "backend.pdf_text"], input=content, capture_output=True,
            timeout=45, cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        if process.returncode != 0:
            raise ValueError("PDF parser failed")
        result = json.loads(process.stdout)
    except subprocess.TimeoutExpired:
        raise HTTPException(422, "Đọc PDF/OCR vượt 45 giây. Hãy gửi bản ngắn, rõ hơn hoặc chọn Nhập nội dung CV.") from None
    except (OSError, ValueError):
        raise HTTPException(422, "Không đọc được PDF. Hãy xuất lại file hoặc chọn Nhập nội dung CV.") from None
    if result.get("error"):
        raise HTTPException(422, result["error"])
    return result["text"]


def extract_text(content: bytes, filename: str) -> str:
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix not in MIME:
        raise HTTPException(422, "Chỉ hỗ trợ PDF hoặc DOCX; chưa hỗ trợ DOC.")
    if not content or len(content) > MAX_BYTES:
        raise HTTPException(413, "CV phải có dung lượng từ 1 byte đến 5 MB.")
    try:
        if suffix == ".pdf":
            if b"%PDF-" not in content[:1024]:
                raise ValueError("invalid PDF signature")
            text = extract_pdf(content)
        else:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 20 * 1024 * 1024:
                    raise HTTPException(422, "DOCX có nội dung giải nén quá lớn.")
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("invalid DOCX")
            document = Document(io.BytesIO(content))
            text = "\n".join([p.text for p in document.paragraphs] + [cell.text for table in document.tables for row in table.rows for cell in row.cells])
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Không đọc được CV. Kiểm tra file PDF/DOCX có hợp lệ hay không.") from None
    text = clean_extracted_text(text)
    if len(text) < 30:
        raise HTTPException(422, "CV đọc được ít hơn 30 ký tự. Hãy gửi bản rõ hơn, dùng DOCX hoặc chọn Nhập nội dung CV.")
    if len(text) > MAX_TEXT:
        raise HTTPException(422, "CV vượt 30.000 ký tự; vui lòng rút gọn.")
    return text


class SupabaseStorage:
    def __init__(self, settings, client=None):
        self.settings = settings
        self.client = client
        self._private_verified = False

    def ensure_private(self):
        if not self._private_verified:
            bucket = self._request("GET", f"bucket/{quote(self.settings.cv_bucket)}").json()
            if bucket.get("public") is not False:
                raise HTTPException(503, "Kho CV phải là private trước khi lưu hoặc tải hồ sơ.")
            self._private_verified = True

    def _request(self, method, path, **kwargs):
        settings = self.settings
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise HTTPException(503, "Chưa cấu hình kho lưu CV.")
        headers = {"apikey": settings.supabase_service_role_key, "Authorization": f"Bearer {settings.supabase_service_role_key}"}
        headers.update(kwargs.pop("headers", {}))
        try:
            response = (self.client.request if self.client else httpx.request)(method, f"{settings.supabase_url}/storage/v1/{path}", headers=headers, timeout=30, **kwargs)
        except httpx.RequestError:
            raise HTTPException(503, "Kho CV tạm thời không khả dụng.") from None
        if not response.is_success:
            raise HTTPException(503, "Không thực hiện được thao tác lưu trữ CV.")
        return response

    def put(self, path: str, content: bytes, mime: str):
        self.ensure_private()
        self._request("POST", f"object/{quote(self.settings.cv_bucket)}/{quote(path, safe='/')}", content=content, headers={"Content-Type": mime, "x-upsert": "false"})

    def delete(self, path: str):
        self._request("DELETE", f"object/{quote(self.settings.cv_bucket)}", json={"prefixes": [path]})

    def signed_url(self, path: str):
        self.ensure_private()
        data = self._request("POST", f"object/sign/{quote(self.settings.cv_bucket)}/{quote(path, safe='/')}", json={"expiresIn": 60}).json()
        signed = data.get("signedURL") or data.get("signedUrl")
        if not signed:
            raise HTTPException(503, "Không tạo được liên kết tải CV.")
        return signed if signed.startswith("https://") else f"{self.settings.supabase_url}/storage/v1{signed}"


def read_cv_upload(upload: UploadFile) -> tuple[str, bytes, str]:
    filename = (upload.filename or "cv").replace("\\", "/").split("/")[-1][:255]
    content = upload.file.read(MAX_BYTES + 1)
    return filename, content, extract_text(content, filename)


def store_upload(upload: UploadFile, user_id: str, storage) -> CV:
    filename, content, text = read_cv_upload(upload)
    cv_id = uid()
    path = f"{user_id}/{cv_id}{PurePosixPath(filename).suffix.lower()}"
    storage.put(path, content, MIME[PurePosixPath(filename).suffix.lower()])
    # Hash extracted content: ZIP timestamps/metadata must not invalidate DOCX caches.
    return CV(id=cv_id, owner_id=user_id, filename=filename, storage_path=path, content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(), text=text)


def make_text_cv(text: str, user_id: str) -> CV:
    text = clean_extracted_text(text)
    if len(text) < 30 or len(text) > MAX_TEXT:
        raise HTTPException(422, "Nội dung CV phải có từ 30 đến 30.000 ký tự.")
    content = text.encode("utf-8")
    return CV(id=uid(), owner_id=user_id, filename="CV-van-ban.txt", content_hash=hashlib.sha256(content).hexdigest(), text=text)


def store_text(text: str, user_id: str, storage) -> CV:
    cv = make_text_cv(text, user_id)
    cv.storage_path = f"{user_id}/{cv.id}.txt"
    storage.put(cv.storage_path, cv.text.encode("utf-8"), "text/plain; charset=utf-8")
    return cv

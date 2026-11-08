"""Test doubles only. Never imported by production code."""
import io

from docx import Document
from fastapi import HTTPException, Request

from backend.auth import Identity
from backend.schemas import AIResult

IDENTITIES = {
    "candidate": Identity("candidate-1", "candidate@example.invalid", "candidate", "Ứng viên thử"),
    "other": Identity("candidate-2", "other@example.invalid", "candidate", "Ứng viên khác"),
    "recruiter": Identity("recruiter-1", "recruiter@example.invalid", "recruiter", "Nhà tuyển dụng thử"),
    "other-recruiter": Identity("recruiter-2", "recruiter2@example.invalid", "recruiter", "Nhà tuyển dụng khác"),
}


def fake_identity(request: Request):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    if token not in IDENTITIES:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ.")
    return IDENTITIES[token]


class MemoryStorage:
    def __init__(self):
        self.objects = {}

    def put(self, path, content, mime):
        self.objects[path] = (content, mime)

    def delete(self, path):
        self.objects.pop(path, None)

    def signed_url(self, path):
        return "https://storage.example.invalid/signed/" + path


class FakeAnalyzer:
    def __init__(self):
        self.calls = 0

    async def analyze(self, text, snapshot, model):
        self.calls += 1
        evidence = text.splitlines()[0]
        criterion = {"score": 85, "evidence": [evidence], "missing": ["Cần phỏng vấn xác minh"], "explanation": "Kết quả giả lập dành riêng cho kiểm thử."}
        return AIResult(skills=criterion, experience=criterion, projects=criterion, extractedSkills=["React"], summary="Kết quả giả lập kiểm thử, không phải đánh giá Gemini.")


def docx_bytes(text="Synthetic candidate: React TypeScript developer with three years of experience and a tested frontend project."):
    document = Document()
    document.add_paragraph(text)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()

"""Test doubles only. Never imported by production code."""
import io

from docx import Document
from fastapi import HTTPException, Request

from backend.auth import Identity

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


def docx_bytes(text="Synthetic candidate: React TypeScript developer with three years of experience and a tested frontend project."):
    document = Document()
    document.add_paragraph(text)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def scanned_pdf_bytes():
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=30)
    for index, value in enumerate([
        "SYNTHETIC CANDIDATE", "Frontend developer with 3 years of experience.",
        "Skills: React, TypeScript, CSS, SQL and testing.",
        "Built accessible dashboards and component tests.",
    ]):
        draw.text((75, 130 + index * 90), value, font=font, fill="black")
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=(620, 877))
    pdf.drawImage(ImageReader(image), 0, 0, width=620, height=877)
    pdf.save()
    image.close()
    return output.getvalue()


def result_data():
    from backend.schemas import AIResult, InterviewQuestion, RequirementMatch
    return AIResult(
        extractedSkills=[],
        requirementMatches=[
            RequirementMatch(
                requirementId="REQ-1",
                evidence=[],
                missing=["Chưa đủ thông tin"],
                explanation="Cần xác minh.",
                status="not_evidenced",
            )
        ],
        strengths=[],
        concerns=["Chưa đủ thông tin"],
        interviewQuestions=[
            InterviewQuestion(
                requirementId="REQ-1",
                question="Bạn có thể chia sẻ thêm kinh nghiệm liên quan?",
                purpose="Xác minh tiêu chí còn thiếu.",
            )
        ],
        summary="Dữ liệu giả lập.",
    )

import io
import subprocess

import httpx
import pytest
from fastapi import HTTPException
from reportlab.pdfgen import canvas

from backend.check_services import check_ai_access
from backend.files import extract_text
from .conftest import headers
from .test_nine_router import router_settings
from .fakes import scanned_pdf_bytes as scanned_cv


def test_real_ocr_reads_image_pdf_and_upload_accepts_it(client):
    content = scanned_cv()
    from pypdf import PdfReader
    assert not PdfReader(io.BytesIO(content)).pages[0].extract_text().strip()
    text = extract_text(content, "scanned.pdf")
    assert "React" in text and "TypeScript" in text and "experience" in text
    response = client.post("/api/cvs", headers=headers(), files={"file": ("scan.pdf", content)})
    assert response.status_code == 201, response.text


def test_pdf_timeout_is_clear_and_does_not_accept_empty_text(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("pdf", 45)
    monkeypatch.setattr("backend.files.subprocess.run", timeout)
    with pytest.raises(HTTPException) as error:
        extract_text(b"%PDF-1.7\n", "slow.pdf")
    assert error.value.status_code == 422 and "45" in error.value.detail


def test_mixed_pdf_recovers_scan_page_without_losing_native_page():
    from pypdf import PdfReader, PdfWriter
    native = io.BytesIO()
    pdf = canvas.Canvas(native)
    pdf.drawString(30, 700, "Native page: education and professional qualifications are listed here.")
    pdf.save()
    writer = PdfWriter()
    for source in (native.getvalue(), scanned_cv()):
        writer.add_page(PdfReader(io.BytesIO(source)).pages[0])
    result = io.BytesIO()
    writer.write(result)
    text = extract_text(result.getvalue(), "mixed.pdf")
    assert "professional qualifications" in text and "TypeScript" in text


def test_ocr_page_budget_is_enforced(monkeypatch):
    from pypdf import PdfReader, PdfWriter
    from backend.pdf_text import PDFTextError, read_pdf
    # Exercise real PDF parsing/rendering, but avoid six neural-network invocations.
    monkeypatch.setattr("rapidocr_onnxruntime.RapidOCR", lambda **kwargs: lambda image: (
        [[None, "Synthetic OCR content with React and TypeScript experience.", .99]], None))
    page = PdfReader(io.BytesIO(scanned_cv())).pages[0]
    writer = PdfWriter()
    for _ in range(6):
        writer.add_page(page)
    output = io.BytesIO()
    writer.write(output)
    with pytest.raises(PDFTextError, match="5 trang"):
        read_pdf(output.getvalue())


def test_ai_access_diagnostic_sends_header_and_does_not_generate(monkeypatch):
    def request(url, headers, timeout, follow_redirects):
        assert url.endswith("/v1/models")
        assert headers["Authorization"] == "Bearer test-server-secret"
        assert follow_redirects is False
        return httpx.Response(200, json={"data": [{"id": "HR-TECH"}]}, request=httpx.Request("GET", url))
    monkeypatch.setattr("backend.check_services.httpx.get", request)
    assert check_ai_access(router_settings())["modelListed"] is True


def test_ai_access_diagnostic_reports_401_without_leaking_key(monkeypatch):
    def request(url, **kwargs):
        return httpx.Response(401, json={"error": "private service details"}, request=httpx.Request("GET", url))
    monkeypatch.setattr("backend.check_services.httpx.get", request)
    with pytest.raises(SystemExit) as error:
        check_ai_access(router_settings())
    assert "401" in str(error.value) and "test-server-secret" not in str(error.value)

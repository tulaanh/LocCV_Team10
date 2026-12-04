import io
import subprocess
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from reportlab.pdfgen import canvas

from backend.ai import GeminiAnalyzer
from backend.files import extract_text
from backend.schemas import CitationRepair, EvidenceRepair, VerificationRepair
from .conftest import headers
from .fakes import fake_analysis, scanned_pdf_bytes as scanned_cv
from .test_workflows import apply, process


@pytest.mark.parametrize("scenario", ["rewritten_quote", "unknown_line", "missing_details"])
def test_candidate_pdf_analysis_uses_column_order_and_verifies_evidence_after_retry(
    client, app, job, monkeypatch, scenario,
):
    output = io.BytesIO()
    pdf = canvas.Canvas(output)
    rows = [
        ("PROFESSIONAL EXPERIENCE", "TECHNICAL SKILLS"),
        ("Developed accessible web applications", "React and CSS"),
        ("with TypeScrlpt and automated tests.", "Python and SQL"),
        ("Reviewed changes with the engineering team.", "Docker and Git"),
    ]
    for index, (left, right) in enumerate(rows):
        pdf.drawString(40, 720 - 16 * index, left)
        pdf.drawString(380, 720 - 16 * index, right)
    pdf.save()

    source_quote = "Developed accessible web applications with TypeScrlpt and automated tests."
    corrected_quote = source_quote.replace("TypeScrlpt", "TypeScript")

    async def generate(model, instruction, data, result_type):
        cv = data["cv"]
        if isinstance(cv, dict):
            assert "mã dòng" in instruction
            source_id = next(line_id for line_id, line in cv.items() if line == source_quote)
            evidence = "L9999" if scenario == "unknown_line" else source_id
            assert result_type is EvidenceRepair
            return EvidenceRepair(
                citations=[CitationRepair(requirementId=criterion_id, evidence=[evidence])
                           for criterion_id, fields in data["repairs"].items() if fields["repairEvidence"]],
                verificationDetails=[VerificationRepair(requirementId=criterion_id, missing=["Xác minh số năm thực hành."])
                                     for criterion_id, fields in data["repairs"].items() if fields["repairMissing"]],
            )
        assert source_quote in cv
        evidence = source_quote if scenario == "missing_details" else corrected_quote
        result = await fake_analysis(source_quote, data["job"], model)
        for match in result.requirementMatches:
            match.evidence = [evidence]
        if scenario == "missing_details":
            result.requirementMatches[0].status = "partial"
        return result

    analyzer = GeminiAnalyzer(app.state.settings)
    provider = AsyncMock(side_effect=generate)
    monkeypatch.setattr(analyzer, "_generate_json", provider)
    app.state.analyzer = analyzer
    app.state.settings = replace(app.state.settings, ai_interval=0)
    response = client.post("/api/cvs", headers=headers(), files={"file": ("two-columns.pdf", output.getvalue())})
    assert response.status_code == 201, response.text
    apply(client, job, response.json())
    assert process(app)
    assert provider.await_count == 2
    payload = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    if scenario != "unknown_line":
        assert payload["status"] == "completed"
        match = payload["result"]["requirementMatches"][0]
        assert match["evidence"] == [source_quote]
        if scenario == "missing_details":
            assert match["status"] == "partial"
            assert match["missing"] == ["Xác minh số năm thực hành."]
    else:
        assert payload["status"] == "failed"
        assert payload["result"] is None and payload["recommendation"] is None
        assert "Trích dẫn AI không khớp" in payload["error"]


def test_real_ocr_reads_image_pdf_and_upload_accepts_it(client):
    content = scanned_cv()
    from pypdf import PdfReader
    assert not PdfReader(io.BytesIO(content)).pages[0].extract_text().strip()
    text = extract_text(content, "scanned.pdf")
    assert "React" in text and "TypeScript" in text and "experience" in text
    response = client.post("/api/cvs", headers=headers(), files={"file": ("scan.pdf", content)})
    assert response.status_code == 201, response.text


def test_pdf_keeps_dates_next_to_their_work_entries():
    from backend.pdf_text import read_pdf

    output = io.BytesIO()
    pdf = canvas.Canvas(output)
    rows = [("Software Developer", "2022 - 2024"), ("Business Analyst", "2020 - 2022"),
            ("Developer Intern", "2019 - 2020")]
    for index, (role, period) in enumerate(rows):
        pdf.drawString(40, 720 - 16 * index, role)
        pdf.drawString(380, 720 - 16 * index, period)
    pdf.save()

    assert read_pdf(output.getvalue()).splitlines() == [f"{role} {period}" for role, period in rows]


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


def test_pdf_with_garbled_native_text_tries_ocr_even_if_text_is_long(monkeypatch):
    from backend.pdf_text import read_pdf

    garbled = "\ufffd\ufffd\ufffd Experienced developer working on web applications."
    recovered = "Experienced developer working on React and TypeScript web applications."
    monkeypatch.setattr("pypdfium2.PdfTextPage.get_text_range", lambda self: garbled)
    monkeypatch.setattr("rapidocr_onnxruntime.RapidOCR", lambda: lambda image: (
        [[None, recovered, .99]], None,
    ))
    assert read_pdf(scanned_cv()) == recovered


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

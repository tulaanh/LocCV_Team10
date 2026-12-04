import io
from contextlib import contextmanager

import pytest
from reportlab.pdfgen import canvas

from backend.ai import redact_contacts, validate_evidence
from backend.pdf_text import read_pdf
from backend.schemas import AIResult
from backend.text_clean import clean_extracted_text, text_quality_issues


def test_clean_extracted_text_normalizes_pua_bullets_and_spaces():
    raw = (
        "KINH NGHIỆM\u00a0LÀM VIỆC\u200b\r\n"
        "\uf0b7 Dẫn dắt & Phát triển Đội ngũ (Team Lead):\r\n"
        "o Quản lý trực tiếp nhóm gồm 3 Data Engineers (2 Mid-level, 1\r\n"
        "Fresher); phân chia công việc theo sprint 2 tuần, thiết lập quy chuẩn\r\n"
        "git-flow, testing và code review.\r\n"
        "• Triển khai hệ thống\u2002on-premise và output pipeline.\r\n"
        "o output logs được lưu trữ trên MinIO.\r\n"
    )
    cleaned = clean_extracted_text(raw)
    assert "\uf0b7" not in cleaned
    assert "\u200b" not in cleaned
    assert "\u00a0" not in cleaned
    assert "- Dẫn dắt & Phát triển Đội ngũ (Team Lead):" in cleaned
    assert "- Quản lý trực tiếp nhóm gồm 3 Data Engineers (2 Mid-level, 1 Fresher); phân chia công việc theo sprint 2 tuần, thiết lập quy chuẩn git-flow, testing và code review." in cleaned
    assert "- Triển khai hệ thống on-premise và output pipeline." in cleaned
    # Normal lowercase words starting with "o " must NOT be turned into bullets.
    assert "o output logs được lưu trữ trên MinIO." in cleaned


def test_clean_extracted_text_strips_decorative_icons_and_splits_inline_bullets():
    raw = (
        "\uf0c0 Kinh nghiệm làm việc\n"
        "📅 24/08/1997\n"
        "👤 Nam\n"
        "⭐ Hoạt động\n"
        "· Tốt nghiệp loại Giỏi\n"
        "● Du lịch • Tham gia vào dự án phát triển trang web chơi game trực tuyến lớn.\n"
    )
    cleaned = clean_extracted_text(raw)
    assert cleaned.splitlines() == [
        "Kinh nghiệm làm việc",
        "24/08/1997",
        "Nam",
        "Hoạt động",
        "- Tốt nghiệp loại Giỏi",
        "- Du lịch",
        "- Tham gia vào dự án phát triển trang web chơi game trực tuyến lớn.",
    ]


def test_order_ocr_results_separates_two_columns_and_handles_missing_boxes():
    from backend.pdf_text import order_ocr_results

    assert order_ocr_results([[None, "Simple mock OCR line.", 0.99]], 1000) == ["Simple mock OCR line."]

    def box(x1, y1, x2, y2):
        return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]

    # Interleaved Y coordinates from a 1000px-wide 2-column CV image.
    results = [
        [box(40, 100, 300, 130), "Mục tiêu nghề nghiệp", 0.95],
        [box(400, 110, 900, 140), "Học vấn", 0.95],
        [box(40, 200, 300, 230), "Kỹ năng giao tiếp", 0.95],
        [box(400, 210, 900, 240), "Kinh nghiệm làm việc", 0.95],
        [box(40, 300, 300, 330), "Đọc sách", 0.95],
        [box(400, 310, 900, 340), "Front End Developer", 0.95],
    ]
    ordered = order_ocr_results(results, 1000)
    assert ordered == [
        "Mục tiêu nghề nghiệp",
        "Kỹ năng giao tiếp",
        "Đọc sách",
        "Học vấn",
        "Kinh nghiệm làm việc",
        "Front End Developer",
    ]


def test_clean_extracted_text_preserves_short_headings_and_lists():
    raw = (
        "NGUYỄN VĂN A\n"
        "Senior Data Engineer\n"
        "Hà Nội\n"
        "- Python, PySpark, SQL\n"
        "- Docker, Kubernetes\n"
    )
    cleaned = clean_extracted_text(raw)
    assert cleaned.splitlines() == [
        "NGUYỄN VĂN A",
        "Senior Data Engineer",
        "Hà Nội",
        "- Python, PySpark, SQL",
        "- Docker, Kubernetes",
    ]


def _make_result(evidence: list[str]) -> AIResult:
    return AIResult(
        extractedSkills=["Python"],
        requirementMatches=[
            {
                "requirementId": "SKL-7",
                "evidence": evidence,
                "missing": [],
                "explanation": "Ứng viên có kinh nghiệm Team Lead và Code Review.",
                "status": "met",
            }
        ],
        strengths=["Kinh nghiệm Team Lead."],
        concerns=[],
        interviewQuestions=[],
        summary="Ứng viên có kinh nghiệm Team Lead.",
    )


def test_validate_evidence_handles_real_skl7_bullet_and_punctuation_variants():
    raw_cv = (
        "Team Lead | 06/2024 – Hiện tại\n"
        "\uf0b7 Dẫn dắt & Phát triển Đội ngũ (Team Lead):\n"
        "o Quản lý trực tiếp nhóm gồm 3 Data Engineers (2 Mid-level, 1\n"
        "Fresher); phân chia công việc theo sprint 2 tuần, thiết lập quy chuẩn\n"
        "git-flow, testing và code review.\n"
    )
    cleaned_cv = redact_contacts(raw_cv)
    snapshot = {"criteria": [{"id": "SKL-7", "importance": "preferred"}]}

    # Exact case that previously failed due to "o " sub-bullet and line break.
    ai_quote = (
        "Dẫn dắt & Phát triển Đội ngũ (Team Lead): Quản lý trực tiếp nhóm gồm 3 "
        "Data Engineers (2 Mid-level, 1 Fresher); phân chia công việc theo sprint "
        "2 tuần, thiết lập quy chuẩn git-flow, testing và code review."
    )
    validated = validate_evidence(_make_result([ai_quote]), cleaned_cv, snapshot)
    assert validated.requirementMatches[0].status == "met"

    # Typographic dash and trailing punctuation differences also pass.
    dash_quote = "Team Lead | 06/2024 - Hiện tại."
    validated = validate_evidence(_make_result([dash_quote]), cleaned_cv, snapshot)
    assert validated.requirementMatches[0].status == "met"


def test_validate_evidence_handles_pdf_ligatures_soft_hyphens_and_inline_bullets():
    text = "Built ofﬁce software in Type\u00ad\nScript.\n- 2022 – 2024\n- Worked on code reviews."
    snapshot = {"criteria": [{"id": "SKL-7", "importance": "preferred"}]}
    quote = "Built office software in TypeScript. • 2022–2024 • Worked on code reviews."
    assert "office software in TypeScript" in clean_extracted_text(text)
    validate_evidence(_make_result([quote]), text, snapshot)
    with pytest.raises(ValueError, match="Unsupported requirement evidence"):
        validate_evidence(_make_result([quote.replace("2024", "2025")]), text, snapshot)


def test_validate_evidence_still_rejects_fabricated_or_altered_quotes():
    cleaned_cv = redact_contacts(
        "- Quản lý trực tiếp nhóm gồm 3 Data Engineers trong 2 năm.\n"
    )
    snapshot = {"criteria": [{"id": "SKL-7", "importance": "preferred"}]}

    with pytest.raises(ValueError, match="Unsupported requirement evidence"):
        validate_evidence(
            _make_result(["Quản lý trực tiếp nhóm gồm 5 Data Engineers trong 2 năm."]),
            cleaned_cv,
            snapshot,
        )

    with pytest.raises(ValueError, match="Unsupported requirement evidence"):
        validate_evidence(
            _make_result(["Thiết kế hệ thống React và TypeScript."]),
            cleaned_cv,
            snapshot,
        )


@pytest.mark.parametrize("quote", ["...", "---", "/", "\u200b"])
def test_validate_evidence_rejects_quotes_without_content(quote):
    snapshot = {"criteria": [{"id": "SKL-7", "importance": "preferred"}]}
    with pytest.raises(ValueError, match="Unsupported requirement evidence"):
        validate_evidence(_make_result([quote]), "Kinh nghiệm React / TypeScript.", snapshot)


def test_read_pdf_falls_back_to_pypdf_when_pypdfium2_has_garbled_characters(monkeypatch):
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    pdf.drawString(30, 700, "Placeholder PDF page with enough characters to parse cleanly.")
    pdf.save()
    pdf_bytes = buf.getvalue()

    garbled_page = "\ufffd\ufffd\ufffd Kinh nghiệm làm việc với Python và SQL tại công ty ABC."
    clean_page = "Kinh nghiệm làm việc với Python và SQL tại công ty ABC."
    assert text_quality_issues(garbled_page) >= 3
    assert text_quality_issues(clean_page) == 0

    class FakePage:
        def extract_text(self):
            return clean_page

    class FakeReader:
        is_encrypted = False
        pages = [FakePage()]

    class FakeTextPage:
        def count_chars(self):
            return len(garbled_page)

        def get_text_range(self):
            return garbled_page

        def close(self):
            pass

    class FakePdfiumPage:
        def get_textpage(self):
            return FakeTextPage()

        def close(self):
            pass

    @contextmanager
    def fake_pdf_document(_content):
        yield [FakePdfiumPage()]

    monkeypatch.setattr("pypdf.PdfReader", lambda _stream: FakeReader())
    monkeypatch.setattr("pypdfium2.PdfDocument", fake_pdf_document)

    assert read_pdf(pdf_bytes) == clean_page


def test_extract_text_accepts_pdf_with_leading_newline_and_rejects_non_pdf():
    from fastapi import HTTPException
    from backend.files import extract_text

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    pdf.drawString(30, 700, "Candidate with 5 years of React and TypeScript web development experience.")
    pdf.save()
    prefixed_pdf = b"\n" + buf.getvalue()

    extracted = extract_text(prefixed_pdf, "topcv-leading-newline.pdf")
    assert "React and TypeScript" in extracted

    with pytest.raises(HTTPException) as err:
        extract_text(b"not a pdf file at all", "fake.pdf")
    assert err.value.status_code == 422

"""Build submission PDFs and editable DOCX files from the Vietnamese Markdown reports."""
from pathlib import Path
import re
from html import escape

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
FONT = Path("C:/Windows/Fonts")
pdfmetrics.registerFont(TTFont("DocFont", str(FONT / "arial.ttf")))
pdfmetrics.registerFont(TTFont("DocBold", str(FONT / "arialbd.ttf")))
pdfmetrics.registerFont(TTFont("DocItalic", str(FONT / "ariali.ttf")))
pdfmetrics.registerFont(TTFont("DocBoldItalic", str(FONT / "arialbi.ttf")))
pdfmetrics.registerFontFamily(
    "DocFont",
    normal="DocFont",
    bold="DocBold",
    italic="DocItalic",
    boldItalic="DocBoldItalic",
)

styles = {
    "title": ParagraphStyle(
        "title", fontName="DocBold", fontSize=20, leading=27, spaceAfter=12, textColor=HexColor("#0f3d2e")
    ),
    "h2": ParagraphStyle(
        "h2", fontName="DocBold", fontSize=14.5, leading=20, spaceBefore=16, spaceAfter=8,
        textColor=HexColor("#14532d"), keepWithNext=True
    ),
    "h3": ParagraphStyle(
        "h3", fontName="DocBold", fontSize=11.5, leading=16.5, spaceBefore=10, spaceAfter=6,
        textColor=HexColor("#1f2937"), keepWithNext=True
    ),
    "body": ParagraphStyle(
        "body", fontName="DocFont", fontSize=10, leading=15.2, spaceAfter=7,
        textColor=HexColor("#1f2937"), splitLongWords=True
    ),
    "bullet": ParagraphStyle(
        "bullet", fontName="DocFont", fontSize=10, leading=15, spaceAfter=5,
        leftIndent=14, firstLineIndent=-10, textColor=HexColor("#1f2937")
    ),
    "meta": ParagraphStyle(
        "meta", fontName="DocFont", fontSize=9, leading=13.5, spaceAfter=6, textColor=HexColor("#4b5563")
    ),
    "th": ParagraphStyle(
        "th", fontName="DocBold", fontSize=8.8, leading=12.5, textColor=HexColor("#0f3d2e")
    ),
    "td": ParagraphStyle(
        "td", fontName="DocFont", fontSize=8.5, leading=12.2, textColor=HexColor("#1f2937"), splitLongWords=True
    ),
}


def format_pdf_inline(text: str) -> str:
    s = escape(text)
    s = re.sub(r"`([^`]+)`", r"<b>\1</b>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", s)
    return s


def strip_md(text: str) -> str:
    s = re.sub(r"`([^`]+)`", r"\1", text)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    return s


def footer(canvas, doc):
    canvas.setFont("DocFont", 8)
    canvas.setFillColor(HexColor("#4b5563"))
    canvas.drawString(44, 26, "LOCCV  /  Nhóm 10  /  Học phần Trí tuệ nhân tạo (Application Track)  /  06/12/2026")
    canvas.drawRightString(A4[0] - 44, 26, f"Trang {doc.page}")


def architecture_drawing():
    d = Drawing(507, 190)

    def box(x, y, w, title, subtitle):
        d.add(Rect(x, y, w, 46, rx=6, ry=6, fillColor=HexColor("#ecfdf5"), strokeColor=HexColor("#059669")))
        d.add(String(x + w / 2, y + 27, title, fontName="DocBold", fontSize=8.8, textAnchor="middle"))
        d.add(String(x + w / 2, y + 12, subtitle, fontName="DocFont", fontSize=7.3, textAnchor="middle"))

    def arrow(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=HexColor("#047857")))
        if y1 == y2:
            points = [x2, y2, x2 - 5, y2 + 3, x2 - 5, y2 - 3]
        else:
            points = [x2, y2, x2 - 3, y2 + 5, x2 + 3, y2 + 5]
        d.add(Polygon(points, fillColor=HexColor("#047857"), strokeColor=None))

    box(0, 125, 132, "React 19 / TypeScript", "SPA, Career Lab, Dashboard")
    box(182, 125, 138, "FastAPI Backend", "AuthZ, RBAC, OCR, API")
    box(368, 125, 139, "Supabase Cloud", "Auth / 15 bảng RLS / Storage")
    arrow(132, 148, 182, 148)
    arrow(320, 148, 368, 148)
    box(182, 39, 138, "Worker nền (DB Queue)", "AnalysisWorker & Embeddings")
    box(368, 39, 139, "Dịch vụ AI", "Gemini API & Jina v3")
    arrow(251, 125, 251, 85)
    arrow(320, 62, 368, 62)
    d.add(String(0, 66, "AI chỉ chạy khi có đồng ý.", fontName="DocFont", fontSize=7.8))
    d.add(String(0, 52, "Phân loại tất định ở backend.", fontName="DocFont", fontSize=7.8))
    d.add(
        String(
            0, 16,
            "Sơ đồ kiến trúc LOCCV 2.0: Backend xác minh token qua Supabase Auth, kiểm tra trích dẫn nguyên văn và quản lý hạn mức AI.",
            fontName="DocFont", fontSize=7.6,
        )
    )
    return d


def parse_blocks(markdown_text: str):
    """Parse Markdown into structured blocks: h1, h2, h3, hr, bullet, numbered, table, para."""
    lines = markdown_text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped == "---":
            blocks.append(("hr", ""))
            i += 1
            continue
        if stripped.startswith("# "):
            blocks.append(("h1", stripped[2:].strip()))
            i += 1
            continue
        if stripped.startswith("## "):
            blocks.append(("h2", stripped[3:].strip()))
            i += 1
            continue
        if stripped.startswith("### "):
            blocks.append(("h3", stripped[4:].strip()))
            i += 1
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            # Remove separator row (index 1)
            if len(rows) >= 2:
                blocks.append(("table", [rows[0]] + rows[2:]))
            continue
        if stripped.startswith("- "):
            blocks.append(("bullet", stripped[2:].strip()))
            i += 1
            continue
        m_num = re.match(r"^(\d+\.)\s+(.*)$", stripped)
        if m_num:
            blocks.append(("numbered", (m_num.group(1), m_num.group(2).strip())))
            i += 1
            continue
        para_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith(("# ", "## ", "### ", "- ", "|"))
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        blocks.append(("para", " ".join(para_lines)))
    return blocks


def build_pdf(source: str, pdf_name: str, include_screenshots: bool = False):
    raw = (ROOT / source).read_text(encoding="utf-8")
    blocks = parse_blocks(raw)
    story = []
    title_text = "LOCCV"
    usable_width = A4[0] - 88  # ~507pt

    for kind, content in blocks:
        if kind == "h1":
            title_text = strip_md(content)
            story.append(Paragraph(format_pdf_inline(content), styles["title"]))
        elif kind == "h2":
            story.append(Paragraph(format_pdf_inline(content), styles["h2"]))
        elif kind == "h3":
            story.append(Paragraph(format_pdf_inline(content), styles["h3"]))
            if content.startswith("2.1 "):
                story.append(architecture_drawing())
                story.append(Spacer(1, 6))
        elif kind == "hr":
            story.append(Spacer(1, 4))
        elif kind == "bullet":
            story.append(Paragraph("• " + format_pdf_inline(content), styles["bullet"]))
        elif kind == "numbered":
            num, body = content
            story.append(Paragraph(f"<b>{escape(num)}</b> " + format_pdf_inline(body), styles["bullet"]))
        elif kind == "para":
            story.append(Paragraph(format_pdf_inline(content), styles["body"]))
        elif kind == "table":
            ncols = len(content[0])
            col_widths = [usable_width / ncols] * ncols
            if ncols == 4:
                col_widths = [usable_width * 0.19, usable_width * 0.25, usable_width * 0.28, usable_width * 0.28]
            elif ncols == 5:
                col_widths = [usable_width * 0.16, usable_width * 0.21, usable_width * 0.21, usable_width * 0.20, usable_width * 0.22]
            elif ncols == 3:
                col_widths = [usable_width * 0.22, usable_width * 0.36, usable_width * 0.42]
            table_data = []
            for r_idx, row in enumerate(content):
                st = styles["th"] if r_idx == 0 else styles["td"]
                padded = (row + [""] * ncols)[:ncols]
                table_data.append([Paragraph(format_pdf_inline(c), st) for c in padded])
            tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#ecfdf5")),
                        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#cbd5e1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(Spacer(1, 3))
            story.append(tbl)
            story.append(Spacer(1, 8))

    if include_screenshots:
        shots = [
            ("artifacts/frontend-desktop.png", "Hình 1: Trang khám phá việc làm & tìm kiếm trên desktop (dữ liệu kiểm thử)."),
            ("artifacts/career-lab-desktop.png", "Hình 2: Career Lab đối chiếu kỹ năng và chọn so sánh việc làm."),
            ("artifacts/recruiter-results.png", "Hình 3: Bảng quản lý tuyển dụng và kết quả sàng lọc AI của nhà tuyển dụng."),
            ("artifacts/rubric-matching.png", "Hình 4: Phiếu sàng lọc đối chiếu từng tiêu chí Bắt buộc/Ưu tiên kèm bằng chứng."),
        ]
        existing = [(ROOT / p, cap) for p, cap in shots if (ROOT / p).exists()]
        if existing:
            story.append(Paragraph("Phụ lục — Minh họa giao diện hệ thống", styles["h2"]))
            story.append(
                Paragraph(
                    "Ảnh chụp từ bộ kiểm thử trình duyệt Chromium tự động với dữ liệu minh họa (dịch vụ ngoài giả lập trong test).",
                    styles["meta"],
                )
            )
            for img_path, caption in existing:
                story.append(Paragraph(format_pdf_inline(caption), styles["meta"]))
                img = Image(str(img_path))
                aspect = img.imageHeight / float(img.imageWidth or 1)
                width = min(usable_width, 470)
                height = width * aspect
                if height > 280:
                    height = 280
                    width = height / aspect
                img.drawWidth = width
                img.drawHeight = height
                story.append(img)
                story.append(Spacer(1, 8))

    output_dir = ROOT / "output" / "pdf"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / pdf_name
    SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=44,
        leftMargin=44,
        topMargin=42,
        bottomMargin=44,
        title=title_text,
        author="Nhóm 10",
        allowSplitting=True,
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"PDF: {output_path}")


def _add_formatted_runs(paragraph, text: str):
    tokens = re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            run = paragraph.add_run(tok[2:-2])
            run.bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            run = paragraph.add_run(tok[1:-1])
            run.bold = True
        elif tok.startswith("*") and tok.endswith("*"):
            run = paragraph.add_run(tok[1:-1])
            run.italic = True
        else:
            paragraph.add_run(tok)


def build_docx(source: str, docx_name: str):
    raw = (ROOT / source).read_text(encoding="utf-8")
    blocks = parse_blocks(raw)
    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.8)
    section.left_margin = section.right_margin = Inches(0.85)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.25

    for kind, content in blocks:
        if kind == "h1":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(strip_md(content))
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(16)
            r.font.color.rgb = RGBColor(15, 61, 46)
        elif kind == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(strip_md(content))
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(13.5)
            r.font.color.rgb = RGBColor(20, 83, 45)
        elif kind == "h3":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(strip_md(content))
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(12)
        elif kind == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            _add_formatted_runs(p, content)
        elif kind == "numbered":
            num, body = content
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            r = p.add_run(num + " ")
            r.bold = True
            _add_formatted_runs(p, body)
        elif kind == "para":
            p = doc.add_paragraph()
            _add_formatted_runs(p, content)
        elif kind == "table":
            ncols = len(content[0])
            tbl = doc.add_table(rows=len(content), cols=ncols)
            tbl.style = "Table Grid"
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            for r_idx, row in enumerate(content):
                padded = (row + [""] * ncols)[:ncols]
                for c_idx, cell_text in enumerate(padded):
                    cell = tbl.rows[r_idx].cells[c_idx]
                    cell.text = ""
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_after = Pt(2)
                    _add_formatted_runs(p, cell_text)
                    for run in p.runs:
                        run.font.name = "Times New Roman"
                        run.font.size = Pt(10.5)
                        if r_idx == 0:
                            run.bold = True
                    if r_idx == 0:
                        shd = OxmlElement("w:shd")
                        shd.set(qn("w:fill"), "E6F4EA")
                        cell._tc.get_or_add_tcPr().append(shd)
            doc.add_paragraph("")

    output_path = ROOT / "output" / docx_name
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    print(f"DOCX: {output_path}")


if __name__ == "__main__":
    build_pdf("docs/NEEDS_ANALYSIS.md", "San_pham_1_Phan_tich_su_can_thiet_LOCCV.pdf")
    build_docx("docs/NEEDS_ANALYSIS.md", "San_pham_1_Phan_tich_su_can_thiet_LOCCV.docx")
    build_pdf("docs/PRODUCT_REPORT.md", "San_pham_2_Bao_cao_san_pham_LOCCV.pdf", include_screenshots=True)
    build_pdf("docs/PRODUCT_REPORT.md", "LOCCV_Bao_cao_san_pham.pdf", include_screenshots=True)
    build_docx("docs/PRODUCT_REPORT.md", "San_pham_2_Bao_cao_san_pham_LOCCV.docx")
    build_pdf("docs/ARCHITECTURE_BRIEF.md", "LOCCV_Doc_truoc_kien_truc.pdf")

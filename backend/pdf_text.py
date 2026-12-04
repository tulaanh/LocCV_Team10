"""Bounded PDF extraction in a child process; OCR stays on this server."""
import io
import json
import math
import sys
from collections import Counter
from contextlib import closing

from backend.text_clean import clean_extracted_text, text_quality_issues

MAX_BYTES = 5 * 1024 * 1024
MAX_TEXT = 30_000
MAX_OCR_PAGES = 5


class PDFTextError(Exception):
    pass


def meaningful_length(text):
    return sum(character.isalnum() for character in text)


def _read_native_columns(textpage, text: str, page_bounds) -> str:
    """Recover column order when a native text layer interleaves rows across a gutter."""
    page_left, _, page_right, _ = page_bounds
    width = page_right - page_left
    count = textpage.count_rects()
    if not 6 <= count <= 500 or width <= 0:
        return text

    def read_region(group):
        x_min, y_min, x_max, y_max = zip(*group)
        return textpage.get_text_bounded(min(x_min), min(y_min), max(x_max), max(y_max)).strip()

    rects = [textpage.get_rect(index) for index in range(count)]
    gutter = width * 0.015
    for percent in range(25, 76, 2):
        split = page_left + width * percent / 100
        left = [rect for rect in rects if rect[2] <= split - gutter]
        right = [rect for rect in rects if rect[0] >= split + gutter]
        if len(left) < 3 or len(right) < 3:
            continue
        column_top = min(max(rect[3] for rect in left), max(rect[3] for rect in right))
        column_bottom = max(min(rect[1] for rect in left), min(rect[1] for rect in right))
        if column_bottom >= column_top or any(
            sum(rect[1] < column_top and rect[3] > column_bottom for rect in group) < 3
            for group in (left, right)
        ):
            continue
        spanning = [rect for rect in rects if rect[2] > split - gutter and rect[0] < split + gutter]
        top = max(rect[3] for rect in left + right)
        bottom = min(rect[1] for rect in left + right)
        above = [rect for rect in spanning if rect[1] >= top]
        below = [rect for rect in spanning if rect[3] <= bottom]
        if len(above) + len(below) != len(spanning):
            continue

        # Date-only sidebars often belong to individual rows, rather than a second column.
        left_text, right_text = read_region(left), read_region(right)
        if min(sum(char.isalpha() for char in column) for column in (left_text, right_text)) < 20:
            continue
        reordered = "\n\n".join(chunk for chunk in (
            read_region(above) if above else "", left_text, right_text, read_region(below) if below else "",
        ) if chunk)
        if Counter("".join(reordered.split())) == Counter("".join(text.split())):
            return reordered
    return text


def order_ocr_results(results, image_width: int) -> list[str]:
    """Order RapidOCR detections, preserving left-then-right order for 2-column layouts."""
    valid = [row for row in (results or []) if len(row) >= 3 and float(row[2]) >= 0.6 and str(row[1]).strip()]
    if not valid:
        return []
    if image_width <= 0 or any(not row[0] or len(row[0]) < 4 for row in valid):
        return [str(row[1]).strip() for row in valid]

    items = []
    for box, text, _ in valid:
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        items.append((min(xs), max(xs), min(ys), str(text).strip()))

    margin = 0.03 * image_width
    best_split = None
    best_score = None
    for pct in range(25, 56, 2):
        x_split = image_width * (pct / 100.0)
        left = [item for item in items if item[1] <= x_split + margin]
        right = [item for item in items if item[0] >= x_split - margin and item not in left]
        spanning = [item for item in items if item not in left and item not in right]
        if len(left) >= 3 and len(right) >= 3 and len(spanning) <= max(2, len(items) // 8):
            score = (len(spanning), abs(len(left) - len(right)))
            if best_score is None or score < best_score:
                best_score = score
                best_split = (x_split, left, right, spanning)

    if best_split is None:
        return [item[3] for item in sorted(items, key=lambda item: (item[2], item[0]))]

    _, left, right, spanning = best_split
    top_y = min(item[2] for item in left + right)
    top_span = sorted([item for item in spanning if item[2] <= top_y], key=lambda item: (item[2], item[0]))
    bot_span = sorted([item for item in spanning if item[2] > top_y], key=lambda item: (item[2], item[0]))
    ordered = (
        top_span
        + sorted(left, key=lambda item: (item[2], item[0]))
        + sorted(right, key=lambda item: (item[2], item[0]))
        + bot_span
    )
    return [item[3] for item in ordered]


def _pick_better_text(primary: str, fallback: str) -> str:
    p_len, f_len = meaningful_length(primary), meaningful_length(fallback)
    p_issues, f_issues = text_quality_issues(primary), text_quality_issues(fallback)
    if p_len < 30:
        return fallback if f_len > p_len else primary
    if p_issues >= 3 and f_len >= max(30, p_len * 0.7) and f_issues < p_issues:
        return fallback
    return primary


def read_pdf(content):
    import pypdfium2 as pdfium
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        raise PDFTextError("Không hỗ trợ PDF mã hóa. Hãy xuất lại PDF không đặt mật khẩu.")
    if len(reader.pages) > 50:
        raise PDFTextError("CV tối đa 50 trang.")

    chunks = []
    engine = None
    ocr_pages = 0
    with pdfium.PdfDocument(content) as document:
        for index in range(len(document)):
            with closing(document[index]) as page:
                with closing(page.get_textpage()) as textpage:
                    if textpage.count_chars() > MAX_TEXT:
                        raise PDFTextError("CV vượt 30.000 ký tự; vui lòng rút gọn.")
                    text = textpage.get_text_range() or ""
                    if meaningful_length(text) >= 30 and text_quality_issues(text) < 3:
                        try:
                            text = _read_native_columns(textpage, text, page.get_bbox())
                        except pdfium.PdfiumError:
                            pass

                if meaningful_length(text) < 30 or text_quality_issues(text) >= 3:
                    try:
                        alt = reader.pages[index].extract_text() or ""
                    except Exception:
                        alt = ""
                    text = _pick_better_text(text, alt)

                if meaningful_length(text) < 30 or text_quality_issues(text) >= 3:
                    width, height = page.get_size()
                    if (not all(math.isfinite(value) and 0 < value <= 20_000 for value in (width, height))
                            or max(width, height) / min(width, height) > 20):
                        raise PDFTextError("Kích thước trang PDF không hợp lệ. Hãy xuất lại CV.")
                    scale = min(2.2, 2000 / max(width, height))
                    bitmap = page.render(scale=scale)
                    try:
                        with bitmap.to_pil().convert("RGB") as image:
                            # Blank pages do not need an OCR model or count against its budget.
                            with image.convert("L") as grayscale:
                                if grayscale.getextrema()[0] > 245:
                                    chunks.append(text)
                                    continue
                            ocr_pages += 1
                            if ocr_pages > MAX_OCR_PAGES:
                                raise PDFTextError("PDF ảnh cần OCR tối đa 5 trang. Hãy rút gọn CV hoặc nhập nội dung CV bằng văn bản.")
                            if engine is None:
                                from rapidocr_onnxruntime import RapidOCR
                                engine = RapidOCR()
                            import numpy as np
                            results, _ = engine(np.array(image))
                            recovered = "\n".join(order_ocr_results(results, image.width))
                            text = _pick_better_text(text, recovered)
                    finally:
                        bitmap.close()

            chunks.append(text)
            if sum(map(len, chunks)) > MAX_TEXT:
                raise PDFTextError("CV vượt 30.000 ký tự; vui lòng rút gọn.")

    text = clean_extracted_text("\n".join(chunks))
    if len(text) < 30:
        raise PDFTextError(f"Chỉ đọc được {len(text)} ký tự từ PDF, kể cả khi thử OCR. Hãy gửi bản rõ hơn, xuất PDF có thể bôi đen/copy chữ, dùng DOCX hoặc chọn Nhập nội dung CV.")
    return text


def main():
    content = sys.stdin.buffer.read(MAX_BYTES + 1)
    try:
        header_index = content[:1024].find(b"%PDF-")
        if header_index < 0 or len(content) > MAX_BYTES:
            raise PDFTextError("File PDF không hợp lệ hoặc vượt 5 MB.")
        if header_index > 0:
            content = content[header_index:]
        text = read_pdf(content)
        result = {"text": text}
    except PDFTextError as error:
        result = {"error": str(error)}
    except ImportError:
        result = {"error": "Máy chủ chưa cài đủ thư viện đọc PDF/OCR. Cài lại backend/requirements.txt hoặc chọn Nhập nội dung CV."}
    except Exception:
        result = {"error": "Không đọc được nội dung PDF. Hãy xuất lại file hoặc chọn Nhập nội dung CV."}
    # Never include provider settings or exception bodies in this protocol.
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()

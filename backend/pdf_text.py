"""Bounded PDF extraction in a child process; OCR stays on this server."""
import io
import json
import math
import sys
from contextlib import closing

from backend.text_clean import clean_extracted_text, text_quality_issues

MAX_BYTES = 5 * 1024 * 1024
MAX_TEXT = 30_000
MAX_OCR_PAGES = 5


class PDFTextError(Exception):
    pass


def meaningful_length(text):
    return sum(character.isalnum() for character in text)


def read_pdf(content):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        raise PDFTextError("Không hỗ trợ PDF mã hóa. Hãy xuất lại PDF không đặt mật khẩu.")
    if len(reader.pages) > 50:
        raise PDFTextError("CV tối đa 50 trang.")
    chunks, low_text = [], []
    for index, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        chunks.append(text)
        if sum(map(len, chunks)) > MAX_TEXT:
            raise PDFTextError("CV vượt 30.000 ký tự; vui lòng rút gọn.")
        if meaningful_length(text) < 30 or text_quality_issues(text) >= 3:
            low_text.append(index)
    if not low_text:
        return "\n".join(chunks)

    import pypdfium2 as pdfium

    engine = None
    ocr_pages = 0
    with pdfium.PdfDocument(content) as document:
        for index in low_text:
            with closing(document[index]) as page:
                # A second parser can recover text from some unusual PDF encodings.
                with closing(page.get_textpage()) as textpage:
                    if textpage.count_chars() > MAX_TEXT:
                        raise PDFTextError("CV vượt 30.000 ký tự; vui lòng rút gọn.")
                    alternative = textpage.get_text_range()
                if (
                    (meaningful_length(alternative) >= 30 and text_quality_issues(alternative) < text_quality_issues(chunks[index]))
                    or (meaningful_length(chunks[index]) < 30 and meaningful_length(alternative) > meaningful_length(chunks[index]))
                ):
                    chunks[index] = alternative
                if meaningful_length(chunks[index]) >= 30 and text_quality_issues(chunks[index]) < 3:
                    continue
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
                                continue
                        ocr_pages += 1
                        if ocr_pages > MAX_OCR_PAGES:
                            raise PDFTextError("PDF ảnh cần OCR tối đa 5 trang. Hãy rút gọn CV hoặc nhập nội dung CV bằng văn bản.")
                        if engine is None:
                            from rapidocr_onnxruntime import RapidOCR
                            engine = RapidOCR()
                        import numpy as np
                        results, _ = engine(np.array(image))
                        recovered = "\n".join(row[1] for row in (results or []) if float(row[2]) >= 0.6)
                        if meaningful_length(recovered) > meaningful_length(chunks[index]):
                            chunks[index] = recovered
                finally:
                    bitmap.close()
            if sum(map(len, chunks)) > MAX_TEXT:
                raise PDFTextError("CV vượt 30.000 ký tự; vui lòng rút gọn.")
    text = clean_extracted_text("\n".join(chunks))
    if len(text) < 30:
        raise PDFTextError(f"Chỉ đọc được {len(text)} ký tự từ PDF, kể cả khi thử OCR. Hãy gửi bản rõ hơn, xuất PDF có thể bôi đen/copy chữ, dùng DOCX hoặc chọn Nhập nội dung CV.")
    return text


def main():
    content = sys.stdin.buffer.read(MAX_BYTES + 1)
    try:
        if not content.startswith(b"%PDF-") or len(content) > MAX_BYTES:
            raise PDFTextError("File PDF không hợp lệ hoặc vượt 5 MB.")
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

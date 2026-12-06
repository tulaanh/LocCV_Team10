import json
import re
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

doc = Document()
section = doc.sections[0]
section.top_margin = section.bottom_margin = Inches(.75)
section.left_margin = section.right_margin = Inches(.8)
styles = doc.styles
styles['Normal'].font.name = 'Times New Roman'
styles['Normal'].font.size = Pt(11)
styles['Normal'].paragraph_format.space_after = Pt(3)
styles['Title'].font.name = 'Times New Roman'
styles['Title'].font.size = Pt(16)
styles['Title'].font.bold = True
styles['Title'].font.color.rgb = RGBColor(0, 0, 0)
title_style_pr = styles['Title']._element.get_or_add_pPr()
title_border = OxmlElement('w:pBdr')
for edge in ('top', 'left', 'bottom', 'right', 'between'):
    element = OxmlElement('w:' + edge); element.set(qn('w:val'), 'nil'); title_border.append(element)
title_style_pr.append(title_border)
title = doc.add_paragraph('SẢN PHẨM 3 — NHẬT KÝ SỬ DỤNG AI (AI USAGE LOG)', style='Title')
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph('Học phần: Trí tuệ nhân tạo (Application Track) — Đề tài: LOCCV (Hệ thống tuyển dụng và sàng lọc CV bằng AI)')
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_paragraph('Nhóm: 10    Thành viên thực hiện: ................................................    Lớp: ........................')
doc.add_paragraph('Báo cáo ghi nhận trung thực cuộc trao đổi thực tế về thiết kế và đánh giá tính năng AI trong hệ thống LOCCV (mốc 12/11/2026), tuân thủ đủ 11 trường thông tin theo Mục II.2 Đề bài tập lớn. Nhóm có thể bổ sung thêm các bảng AI-002, AI-003... từ lịch sử hội thoại thật của các phiên tiếp theo (tuyệt đối không tạo nhật ký giả).')
rows = [
 ('Mã tương tác', 'AI-001 (LOCCV-GPT-001)'),
 ('Thời gian', 'Ngày 12/11/2026, bắt đầu khoảng 21:05 và kết thúc trước 21:56 (theo lịch sử hội thoại gốc).'),
 ('Công cụ AI', 'Codex – GPT'),
 ('Mục đích', 'Xem xét phương pháp dùng AI qua API để đối chiếu CV với JD; làm rõ rubric, cách kiểm tra kết quả và định hướng sử dụng embedding.'),
 ('Prompt đầy đủ', 'Hội thoại nhiều lượt (6 lượt, nguyên văn ở Phụ lục bên dưới):\n1. Hỏi ý kiến về phương pháp gửi CV và JD tới model AI qua API để đối chiếu và đánh giá.\n2. Hỏi có nên làm rõ rubric, xây dựng bộ đánh giá có nhãn và kiểm tra độ chính xác trước không.\n3. Hỏi các bước cần thực hiện và yêu cầu triển khai.\n4. Yêu cầu một JD mẫu để thử nghiệm hệ thống.\n5. Hỏi cách kiểm tra đã hoàn hảo chưa và khi nào nên bổ sung embedding.'),
 ('Phản hồi đầy đủ', 'Xem Phụ lục: bản chép đầy đủ nguyên văn các lượt hỏi và phản hồi của AI ngay sau bảng này.'),
 ('Nhận xét, đánh giá', 'Phản hồi phân tích có cơ sở kỹ thuật: chỉ đúng điểm yếu của việc chấm điểm tổng hộp đen từ LLM, đề xuất tách tiêu chí rõ ràng kèm trích dẫn nguyên văn và cảnh báo không dùng kiểm thử giả lập để kết luận độ chính xác model. Tuy nhiên một số khuyến nghị cần điều chỉnh lại cho gọn phạm vi đồ án và kiểm chứng thực tế bằng test.'),
 ('Nội dung được sử dụng', 'Định hướng đối chiếu từng yêu cầu theo rubric kèm bằng chứng nguyên văn; tách logic tổng hợp về backend; chuẩn bị bộ dữ liệu giả lập, công cụ hỗ trợ chấm nhãn độc lập (backend.benchmark) và JD Frontend React mẫu; đo baseline trước khi thử embedding.'),
 ('Nội dung chỉnh sửa hoặc loại bỏ', 'Điều chỉnh từ chấm điểm tổng quát sang đối chiếu theo từng tiêu chí với quy tắc rõ ràng (sau đó tiếp tục tinh gọn ở phiên bản hiện hành sang phân loại tất định Bắt buộc/Ưu tiên thay vì chia trọng số %). Embedding được giữ lại để triển khai có kiểm soát sau (dùng Jina v3 cho gợi ý kỹ năng và việc làm). Loại bỏ phần giải thích khái niệm chung ngoài phạm vi quyết định thiết kế.'),
 ('Cách kiểm chứng', 'Đọc trực tiếp mã nguồn và chạy bộ kiểm thử tự động cho rubric, kiểm tra trích dẫn, tính điểm/phân loại và giao diện. Lưu ý rõ dịch vụ AI trong kiểm thử phần mềm được giả lập nên không thay thế đánh giá trên model AI thật có nhãn độc lập.'),
 ('Kết quả áp dụng', 'Hoàn thiện cấu trúc rubric theo yêu cầu JD, tầng kiểm định schema & trích dẫn nguyên văn và bộ công cụ benchmark/chấm nhãn độc lập. Tại thời điểm ghi nhận 12/11, bộ nhãn độc lập chưa hoàn thành và chưa có đánh giá AI thật đủ mẫu; ở các đợt cập nhật sau đến 06/12/2026, hệ thống đã nâng cấp lên Gemini API (hr-screening-v2) và chuẩn bị bộ artifacts/benchmark-v2.'),
]
table = doc.add_table(rows=1, cols=2)
table.style = 'Table Grid'
table.alignment = WD_TABLE_ALIGNMENT.CENTER
table.autofit = False
table.columns[0].width = Inches(2.0)
table.columns[1].width = Inches(4.85)
for cell, value in zip(table.rows[0].cells, ('Trường thông tin', 'Nội dung')):
    cell.text = value
    for run in cell.paragraphs[0].runs: run.bold = True
    shd = OxmlElement('w:shd'); shd.set(qn('w:fill'), 'E9EDF0'); cell._tc.get_or_add_tcPr().append(shd)
table.rows[0].cells[0].width = Inches(2.0)
table.rows[0].cells[1].width = Inches(4.85)
table.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
for label, value in rows:
    cells = table.add_row().cells
    cells[0].width = Inches(2.0); cells[1].width = Inches(4.85)
    cells[0].text = label; cells[1].text = value
    for cell in cells:
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for p in cell.paragraphs:
            p.paragraph_format.space_before = Pt(3); p.paragraph_format.space_after = Pt(3)
    cells[0].paragraphs[0].runs[0].bold = True
    table.rows[-1]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
doc.add_paragraph('Lưu ý: Kiểm thử chức năng không đồng nghĩa với việc đã xác nhận độ chính xác của AI. Cần hoàn thành đánh giá trên dữ liệu có nhãn trước khi công bố chỉ số chất lượng.')
doc.add_page_break()
doc.add_heading('Phụ lục Nội dung hội thoại', level=1)
doc.add_paragraph('Bản chép các câu hỏi và phản hồi cuối cùng trong phạm vi đã chọn. Nội dung phản hồi giữ nguyên lời; định dạng Markdown được chuyển thành văn bản. Các lệnh và liên kết là thông tin tại thời điểm trao đổi.')
for index, entry in enumerate(json.loads(Path('artifacts/ai_usage_transcript.json').read_text(encoding='utf-8')), 1):
    doc.add_heading(f'Lượt {index}', level=2)
    doc.add_paragraph('Người dùng: ' + entry['user'])
    doc.add_paragraph('Phản hồi của AI:', style='Heading 3')
    response = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', entry['answer'])
    response = response.replace('**', '').replace('```powershell', '').replace('```text', '').replace('```', '').replace('`', '')
    for block in response.split('\n\n'):
        if block.strip(): doc.add_paragraph(block.strip())
doc.save('output/Bao_cao_AI_Usage_Log_LOCCV.docx')
doc.save('output/San_pham_3_Nhat_ky_su_dung_AI_LOCCV.docx')
print('Saved AI Usage Log DOCX files.')

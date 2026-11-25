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
title = doc.add_paragraph('BÁO CÁO SỬ DỤNG CÔNG CỤ AI', style='Title')
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph('Đề tài: Hệ thống hỗ trợ tuyển dụng và đối chiếu CV với JD')
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_paragraph('Nhóm: ............................    Thành viên thực hiện: ................................................')
doc.add_paragraph('Báo cáo ghi nhận cuộc trao đổi về thiết kế và đánh giá tính năng AI trong hệ thống LOCCV, từ câu hỏi về semantic matching đến trước câu hỏi ở mốc 21:56 ngày 12/11/2026.')
rows = [
 ('Mã tương tác', 'LOCCV-GPT-001 (mã đề xuất; điều chỉnh theo quy ước của nhóm)'),
 ('Thời gian', 'Ngày 12/11/2026, bắt đầu khoảng 21:05 và kết thúc trước 21:56, theo ảnh hội thoại.'),
 ('Công cụ AI', 'Codex – GPT'),
 ('Mục đích', 'Xem xét phương pháp dùng AI qua API để đối chiếu CV với JD; làm rõ rubric, cách kiểm tra kết quả và định hướng sử dụng embedding.'),
 ('Trình tự hội thoại', '1. Hỏi ý kiến về phương pháp gửi CV và JD tới model AI qua API để đối chiếu và đánh giá.\n2. Hỏi có nên làm rõ rubric, xây dựng bộ đánh giá có nhãn và kiểm tra độ chính xác trước không.\n3. Hỏi các bước cần thực hiện và yêu cầu triển khai.\n4. Yêu cầu một JD mẫu để thử nghiệm hệ thống.\n5. Hỏi cách kiểm tra đã hoàn hảo chưa và khi nào nên bổ sung embedding.'),
 ('Phản hồi đầy đủ', 'Xem Phụ lục: bản chép đầy đủ sáu lượt hỏi và phản hồi cuối cùng của AI trong phạm vi đã chọn, ngay sau bảng này.'),
 ('Nội dung được sử dụng', 'Định hướng đối chiếu từng yêu cầu theo rubric, kèm bằng chứng; backend tính điểm theo trọng số. Chuẩn bị dữ liệu giả lập, công cụ hỗ trợ đánh giá và JD Frontend React mẫu. Đề xuất đo kết quả hiện tại trước khi thử embedding.'),
 ('Nội dung chỉnh sửa hoặc loại bỏ', 'Điều chỉnh từ đánh giá tổng quát sang từng tiêu chí với quy tắc tính điểm rõ ràng. Embedding được giữ là hướng phát triển sau. Không đưa câu hỏi “bộ nhãn là gì” và câu trả lời tương ứng vào phạm vi báo cáo.'),
 ('Cách kiểm chứng', 'Kiểm tra mã nguồn và chạy kiểm thử đối với rubric, tính điểm và giao diện. Dịch vụ AI trong kiểm thử được giả lập; kết quả kiểm thử phần mềm không chứng minh độ chính xác của model AI thật.'),
 ('Kết quả áp dụng', 'Bổ sung rubric theo yêu cầu JD, kiểm tra cấu trúc và bằng chứng, tính điểm có trọng số và chuẩn bị dữ liệu giả lập để đánh giá. Tại thời điểm ghi nhận, bộ nhãn độc lập chưa hoàn thành và chưa có đánh giá AI thật đủ mẫu cho rubric mới.'),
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

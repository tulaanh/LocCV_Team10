"""Build submission PDFs from the checked-in Vietnamese source documents."""
from pathlib import Path
import re
from html import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether, Image
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon

ROOT = Path(__file__).resolve().parents[1]
FONT = Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('DocFont', str(FONT/'arial.ttf')))
pdfmetrics.registerFont(TTFont('DocBold', str(FONT/'arialbd.ttf')))
pdfmetrics.registerFontFamily('DocFont',normal='DocFont',bold='DocBold',italic='DocFont',boldItalic='DocBold')
styles = {
 'title': ParagraphStyle('title',fontName='DocBold',fontSize=25,leading=32,spaceAfter=18,textColor=HexColor('#142d24')),
 'h2': ParagraphStyle('h2',fontName='DocBold',fontSize=17,leading=23,spaceBefore=20,spaceAfter=12,keepWithNext=True),
 'h3': ParagraphStyle('h3',fontName='DocBold',fontSize=12,leading=18,spaceBefore=12,spaceAfter=8,keepWithNext=True),
 'body': ParagraphStyle('body',fontName='DocFont',fontSize=10.5,leading=16.2,spaceAfter=10,textColor=HexColor('#26342d'),splitLongWords=True),
 'bullet': ParagraphStyle('bullet',fontName='DocFont',fontSize=10.5,leading=16.2,spaceAfter=9,leftIndent=12,firstLineIndent=-10),
 'meta': ParagraphStyle('meta',fontName='DocFont',fontSize=10,leading=15,spaceAfter=9,textColor=HexColor('#62736a')),
}
def format_text(s):
    return re.sub(r'`([^`]+)`',r'<b>\1</b>',escape(s))
def footer(canvas, doc):
    canvas.setFont('DocFont',8)
    canvas.setFillColor(HexColor('#62736a'))
    canvas.drawString(46,28,'LOCCV  /  Nhóm 10  /  11 tháng 11 năm 2026')
    canvas.drawRightString(A4[0]-46,28,str(doc.page))
def architecture():
    d=Drawing(503,190)
    def box(x,y,w,title,subtitle):
        d.add(Rect(x,y,w,46,rx=6,ry=6,fillColor=HexColor('#f0f5ef'),strokeColor=HexColor('#adc4b3')))
        d.add(String(x+w/2,y+27,title,fontName='DocBold',fontSize=9,textAnchor='middle'))
        d.add(String(x+w/2,y+12,subtitle,fontName='DocFont',fontSize=7.5,textAnchor='middle'))
    def arrow(x1,y1,x2,y2):
        d.add(Line(x1,y1,x2,y2,strokeColor=HexColor('#5e7c66')))
        if y1==y2: points=[x2,y2,x2-5,y2+3,x2-5,y2-3]
        else: points=[x2,y2,x2-3,y2+5,x2+3,y2+5]
        d.add(Polygon(points,fillColor=HexColor('#5e7c66'),strokeColor=None))
    box(0,125,130,'React / TypeScript','Trình duyệt người dùng')
    box(180,125,135,'FastAPI','Quyền truy cập và nghiệp vụ')
    box(365,125,137,'Supabase','Auth / PostgreSQL / Storage')
    arrow(130,148,180,148);arrow(315,148,365,148)
    box(180,39,135,'Worker tuần tự','Hàng đợi trong database')
    box(365,39,137,'Dịch vụ AI','NineRouter hoặc Gemini')
    arrow(247,125,247,85);arrow(315,62,365,62)
    d.add(String(0,62,'AI chỉ xử lý khi được đồng ý.',fontName='DocFont',fontSize=8))
    d.add(String(0,20,'Sơ đồ thành phần rút gọn. Backend xác minh token với Auth và lưu kết quả vào PostgreSQL.',fontName='DocFont',fontSize=8))
    return d
def build(source, name):
    lines=(ROOT/source).read_text(encoding='utf-8').splitlines()
    story=[]; para=[]; first_h2=True
    def flush():
        if para:
            story.append(Paragraph(format_text(' '.join(para)),styles['body']));para.clear()
    for line in lines:
        if not line.strip(): flush();continue
        if line.startswith('# '):
            flush();story.append(Paragraph(format_text(line[2:]),styles['title']))
        elif line.startswith('## '):
            flush()
            # Preserve a flowing report; headings remain with their opening paragraph.
            story.append(Paragraph(format_text(line[3:]),styles['h2']))
        elif line.startswith('### '):
            flush();story.append(Paragraph(format_text(line[4:]),styles['h3']))
            if line.startswith('### 2.1 '): story.append(architecture())
        elif line.startswith('- '):
            flush();story.append(Paragraph('• '+format_text(line[2:]),styles['bullet']))
        else: para.append(line)
    flush()
    screenshot=ROOT/'artifacts/frontend-desktop.png'
    if source=='docs/PRODUCT_REPORT.md' and screenshot.exists():
        story.append(Paragraph('Phụ lục minh họa giao diện',styles['h2']))
        story.append(Paragraph('Trang khám phá việc làm trong kiểm thử trình duyệt. Dữ liệu minh họa; các dịch vụ ngoài được giả lập trong test.',styles['meta']))
        story.append(Image(str(screenshot),width=503,height=503*1000/1440))
    output=ROOT/'output/pdf'/name
    SimpleDocTemplate(str(output),pagesize=A4,rightMargin=46,leftMargin=46,topMargin=44,bottomMargin=48,
        title=lines[0][2:],author='Nhóm 10',allowSplitting=True).build(story,onFirstPage=footer,onLaterPages=footer)
    print(output)
if __name__=='__main__':
    build('docs/PRODUCT_REPORT.md','LOCCV_Bao_cao_san_pham.pdf')
    build('docs/ARCHITECTURE_BRIEF.md','LOCCV_Doc_truoc_kien_truc.pdf')

"""Create a print-ready Cyrillic PDF report from repository sources."""
import html
import json
import re
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image, KeepTogether
ROOT=Path(__file__).resolve().parents[1]
FONT=Path('C:/Windows/Fonts')
for name,file in [('Arial','arial.ttf'),('Arial-Bold','arialbd.ttf'),('Consolas','consola.ttf')]:
    pdfmetrics.registerFont(TTFont(name,str(FONT/file)))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='Arial-Bold',italic='Arial',boldItalic='Arial-Bold')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='BodyRU',fontName='Arial',fontSize=10,leading=14,spaceAfter=7))
styles.add(ParagraphStyle(name='HeadingRU',fontName='Arial-Bold',fontSize=14,leading=18,spaceBefore=13,spaceAfter=8,keepWithNext=True,textColor=colors.HexColor('#17447c')))
styles.add(ParagraphStyle(name='CellRU',fontName='Arial',fontSize=8,leading=11))
styles.add(ParagraphStyle(name='CoverRU',fontName='Arial-Bold',fontSize=29,leading=36,textColor=colors.HexColor('#17447c'),spaceAfter=18))
def inline(text):
    text=html.escape(text).replace('—','-').replace('–','-')
    return re.sub(r'`([^`]+)`',r'<font name="Consolas">\1</font>',text)
story=[Spacer(1,38*mm),Paragraph('КлубОК',styles['CoverRU']),
       Paragraph('Отчёт о проекте «Агент-сотрудник»',styles['HeadingRU']),
       Paragraph('Основы бизнес-информатики',styles['BodyRU']),Spacer(1,18*mm),
       Paragraph('Владислав Балтаханов<br/>Михаил Звонарь',styles['HeadingRU']),
       Paragraph('Группа ИБМ6-12Б',styles['BodyRU']),Spacer(1,10*mm),
       Paragraph('Состояние проекта: 28 ноября 2026<br/>Дата защиты: не сообщена',styles['BodyRU']),
       Spacer(1,12*mm),Paragraph('Учебный студклуб. Демонстрационные сведения о мероприятиях.<br/>Использование ИИ и оставшиеся условия раскрыты в отчёте.',styles['BodyRU']),PageBreak()]
paragraph=[];table=[]
def flush():
    if paragraph:
        story.append(Paragraph(inline(' '.join(paragraph)),styles['BodyRU']));paragraph.clear()
def flush_table():
    if not table:return
    rows=[]
    for i,line in enumerate(table):
        if i==1 and not line.replace('|','').replace('-','').replace(':','').strip():continue
        rows.append([Paragraph(inline(cell.strip()),styles['CellRU']) for cell in line.strip('|').split('|')])
    widths=[14*mm,100*mm,64*mm] if table[0].startswith('| Пункт') else [56*mm,40*mm,82*mm]
    t=Table(rows,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eff6ff')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#cbd5e1')),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story.append(t);story.append(Spacer(1,8));table.clear()
for line in (ROOT/'docs/REPORT.md').read_text(encoding='utf-8').splitlines()+['']:
    if line.startswith('# '):continue
    if line.startswith('|'):
        flush();table.append(line);continue
    flush_table()
    if not line.strip():flush();continue
    if line.startswith('## '):
        flush();story.append(Paragraph(inline(line[3:]),styles['HeadingRU']))
    elif line.startswith('- '):
        flush();story.append(Paragraph('• '+inline(line[2:]),styles['BodyRU']))
    else:paragraph.append(line.strip())
story.extend([PageBreak(),Paragraph('Приложение А. Схема работы',styles['HeadingRU']),Image(str(ROOT/'docs/flow.png'),width=165*mm,height=220*mm),PageBreak(),Paragraph('Приложение Б. Карта процесса PM4Py',styles['HeadingRU'])])
for label,path in [('Технический прогон 26 обращений, не реальные пользователи','process_acceptance_v3'),('Снимок Telegram-журнала: техническая проверка разработчика','process_live_v2')]:
    story.append(Paragraph(label,styles['BodyRU']))
    story.append(Image(str(ROOT/f'submission/{path}/process.png'),width=178*mm,height=104*mm))
story.extend([PageBreak(),Paragraph('Приложение В. Процесс с настоящей моделью',styles['HeadingRU']),Paragraph('8 технических интеграционных обращений; не реальный пользовательский поток.',styles['BodyRU']),Image(str(ROOT/'submission/process_model_v2/process.png'),width=178*mm,height=104*mm)])
def footer(canvas,doc):
    canvas.saveState();canvas.setFont('Arial',8);canvas.setFillColor(colors.HexColor('#64748b'))
    canvas.drawString(16*mm,10*mm,'КлубОК | ИБМ6-12Б | 28.11.2026');canvas.drawRightString(194*mm,10*mm,str(doc.page));canvas.restoreState()
out=ROOT/'output/pdf/KlubOK_report.pdf';out.parent.mkdir(parents=True,exist_ok=True)
SimpleDocTemplate(str(out),pagesize=A4,leftMargin=16*mm,rightMargin=16*mm,topMargin=16*mm,bottomMargin=18*mm,title='КлубОК - отчёт о проекте',author='Владислав Балтаханов; Михаил Звонарь').build(story,onFirstPage=footer,onLaterPages=footer)
print(out)

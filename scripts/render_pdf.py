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
styles.add(ParagraphStyle(name='SourceRU',fontName='Arial',fontSize=8.5,leading=11,spaceAfter=3))
def inline(text):
    text=html.escape(text).replace('—','-').replace('–','-')
    text=re.sub(r'https?://[^\s<>()`]+',lambda m:'<a href="%s" color="#17447c"><u>%s</u></a>'%(m.group(),m.group()),text)
    return re.sub(r'`([^`]+)`',r'<font name="Consolas">\1</font>',text)
story=[Spacer(1,38*mm),Paragraph('КлубОК',styles['CoverRU']),
       Paragraph('Отчёт о проекте «Агент-сотрудник»',styles['HeadingRU']),
       Paragraph('Основы бизнес-информатики',styles['BodyRU']),Spacer(1,18*mm),
       Paragraph('Владислав Балтаханов<br/>Михаил Звонарь',styles['HeadingRU']),
       Paragraph('Группа ИБМ6-12Б',styles['BodyRU']),Spacer(1,10*mm),
       Paragraph('Отчёт подготовлен 6 декабря 2026, обновлён 17 декабря 2026',styles['BodyRU']),
       Spacer(1,12*mm),Paragraph('Учебный студенческий клуб<br/>Telegram-бот с локальной нейросетью (Ollama, Qwen 2.5 3B)',styles['BodyRU']),PageBreak()]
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
        flush();story.append(Paragraph('• '+inline(line[2:]),styles['SourceRU']))
    else:paragraph.append(line.strip())
story.extend([PageBreak(),Paragraph('Приложение А. Рукописная схема работы',styles['HeadingRU']),Paragraph('Предоставленная фотография схемы. На рисунке показана локальная модель; в действующей облачной версии выбор темы выполняется Workers AI, журнал хранится в SQLite Durable Object.',styles['BodyRU']),Image(str(ROOT/'docs/flow_handwritten.jpg'),width=160*mm,height=224*mm),PageBreak(),Paragraph('Приложение Б. Карта процесса PM4Py',styles['HeadingRU'])])
for label,path in [('Технический прогон 26 обращений, не реальные пользователи','process_acceptance_v3'),('Снимок Telegram-журнала: техническая проверка разработчика','process_live_v2')]:
    story.append(Paragraph(label,styles['BodyRU']))
    story.append(Image(str(ROOT/f'submission/{path}/process.png'),width=178*mm,height=104*mm))
story.extend([PageBreak(),Paragraph('Приложение В. Процесс с настоящей моделью',styles['HeadingRU']),Paragraph('8 технических интеграционных обращений; не реальный пользовательский поток.',styles['BodyRU']),Image(str(ROOT/'submission/process_model_v2/process.png'),width=178*mm,height=104*mm)])
def footer(canvas,doc):
    canvas.saveState();canvas.setFont('Arial',8);canvas.setFillColor(colors.HexColor('#64748b'))
    canvas.drawString(16*mm,10*mm,'КлубОК | ИБМ6-12Б | обновлено 17.12.2026');canvas.drawRightString(194*mm,10*mm,str(doc.page));canvas.restoreState()
out=ROOT/'output/pdf/KlubOK_report.pdf';out.parent.mkdir(parents=True,exist_ok=True)
SimpleDocTemplate(str(out),pagesize=A4,leftMargin=16*mm,rightMargin=16*mm,topMargin=16*mm,bottomMargin=18*mm,title='КлубОК - отчёт о проекте',author='Владислав Балтаханов; Михаил Звонарь').build(story,onFirstPage=footer,onLaterPages=footer)
print(out)

# The technical specification is also delivered as a separate one-page PDF.
spec=[]; lines=[]
spec_style=ParagraphStyle(name='SpecBody',fontName='Arial',fontSize=9.5,leading=12.5,spaceAfter=7)
def spec_flush():
    if lines:
        spec.append(Paragraph(inline(' '.join(lines)),spec_style));lines.clear()
for line in (ROOT/'docs/SPEC.md').read_text(encoding='utf-8').splitlines()+['']:
    if not line.strip():spec_flush()
    elif line.startswith('# '):
        spec_flush();spec.append(Paragraph(inline(line[2:]),styles['HeadingRU']))
    else:lines.append(line.strip())
spec_out=ROOT/'output/pdf/KlubOK_spec.pdf'
SimpleDocTemplate(str(spec_out),pagesize=A4,leftMargin=17*mm,rightMargin=17*mm,topMargin=14*mm,bottomMargin=16*mm,title='КлубОК - техническое задание',author='Владислав Балтаханов; Михаил Звонарь').build(spec,onFirstPage=footer,onLaterPages=footer)
print(spec_out)

"""Render docs/ПОДГОТОВКА_К_ЗАЩИТЕ.md to output/pdf/ПОДГОТОВКА_К_ЗАЩИТЕ.pdf (Cyrillic, tables, clickable links).

Needs reportlab (requirements-pdf.txt) and Windows fonts Arial/Consolas.
"""
import html
import re
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'docs/ПОДГОТОВКА_К_ЗАЩИТЕ.md'
OUT = ROOT / 'output/pdf/ПОДГОТОВКА_К_ЗАЩИТЕ.pdf'
FONTS = Path('C:/Windows/Fonts')
for name, file in [('Arial', 'arial.ttf'), ('Arial-Bold', 'arialbd.ttf'), ('Consolas', 'consola.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))
pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='Arial-Bold', italic='Arial', boldItalic='Arial-Bold')
BLUE = colors.HexColor('#17447c')
S = dict(
    title=ParagraphStyle('t', fontName='Arial-Bold', fontSize=22, leading=27, textColor=BLUE, spaceAfter=10),
    h2=ParagraphStyle('h2', fontName='Arial-Bold', fontSize=14, leading=18, textColor=BLUE, spaceBefore=12, spaceAfter=6, keepWithNext=True),
    h3=ParagraphStyle('h3', fontName='Arial-Bold', fontSize=11.5, leading=15, textColor=BLUE, spaceBefore=8, spaceAfter=4, keepWithNext=True),
    body=ParagraphStyle('b', fontName='Arial', fontSize=9.5, leading=13, spaceAfter=5),
    bullet=ParagraphStyle('bl', fontName='Arial', fontSize=9.5, leading=13, leftIndent=12, bulletIndent=2, spaceAfter=2),
    cell=ParagraphStyle('c', fontName='Arial', fontSize=8.3, leading=10.8),
    head=ParagraphStyle('ch', fontName='Arial-Bold', fontSize=8.3, leading=10.8),
    code=ParagraphStyle('code', fontName='Consolas', fontSize=8.5, leading=11, backColor=colors.HexColor('#f1f5f9'), leftIndent=4, spaceAfter=5),
)


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r'https?://[^\s<>()`]+', lambda m: f'<a href="{m.group()}" color="#17447c"><u>{m.group()}</u></a>', text)
    text = re.sub(r'`([^`]+)`', r'<font name="Consolas" size="8.6">\1</font>', text)
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)


def table_widths(rows, total=178 * mm):
    cols = len(rows[0])
    weights = []
    for c in range(cols):
        longest = max(len(r[c]) if c < len(r) else 0 for r in rows)
        weights.append(min(max(longest, 8), 70) ** 0.8)
    scale = total / sum(weights)
    return [w * scale for w in weights]


def make_table(lines):
    rows = []
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if i == 1 and all(set(c) <= set('-: ') for c in cells):
            continue
        rows.append(cells)
    width = len(rows[0])
    rows = [r + [''] * (width - len(r)) for r in rows]
    data = [[Paragraph(inline(c), S['head'] if i == 0 else S['cell']) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=table_widths(rows), repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eff6ff')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                           ('GRID', (0, 0), (-1, -1), .4, colors.HexColor('#cbd5e1')), ('TOPPADDING', (0, 0), (-1, -1), 3),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    return t


story, para, table, code = [], [], [], []
in_code = False


def flush_para():
    if para:
        story.append(Paragraph(inline(' '.join(para)), S['body']))
        para.clear()


def flush_table():
    if table:
        story.append(make_table(table))
        story.append(Spacer(1, 6))
        table.clear()


for raw in SRC.read_text(encoding='utf-8').splitlines() + ['']:
    line = raw.rstrip()
    if line.startswith('```'):
        flush_para(); flush_table()
        if in_code:
            story.append(Paragraph('<br/>'.join(html.escape(c) for c in code), S['code'])); code.clear()
        in_code = not in_code
        continue
    if in_code:
        code.append(line); continue
    if line.startswith('|'):
        flush_para(); table.append(line); continue
    flush_table()
    if not line.strip():
        flush_para()
    elif line.startswith('# '):
        flush_para(); story.append(Paragraph(inline(line[2:]), S['title']))
    elif line.startswith('## '):
        flush_para(); story.append(Paragraph(inline(line[3:]), S['h2']))
    elif line.startswith('### '):
        flush_para(); story.append(Paragraph(inline(line[4:]), S['h3']))
    elif line.startswith('- '):
        flush_para(); story.append(Paragraph(inline(line[2:]), S['bullet'], bulletText='•'))
    elif re.match(r'\d+\. ', line):
        flush_para()
        number, rest = line.split('. ', 1)
        story.append(Paragraph(inline(rest), S['bullet'], bulletText=number + '.'))
    else:
        para.append(line.strip())


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('Arial', 8)
    canvas.setFillColor(colors.HexColor('#64748b'))
    canvas.drawString(16 * mm, 9 * mm, 'КлубОК | подготовка к защите 18.12.2026 | подготовлено с помощью ИИ')
    canvas.drawRightString(194 * mm, 9 * mm, str(doc.page))
    canvas.restoreState()


OUT.parent.mkdir(parents=True, exist_ok=True)
SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm,
                  title='КлубОК - подготовка к защите', author='Владислав Балтаханов, Михаил Звонарь (текст подготовлен с помощью ИИ)').build(story, onLaterPages=footer, onFirstPage=footer)
print(OUT)

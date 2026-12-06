"""Render repository Markdown report into a portable, printable HTML document."""
import html
import re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=root/'docs/REPORT.md'
def inline(text):
    return re.sub(r'`([^`]+)`', r'<code>\1</code>', html.escape(text))
blocks=[]; paragraph=[]; table=[]
def flush():
    if paragraph:
        blocks.append('<p>'+inline(' '.join(paragraph))+'</p>');paragraph.clear()
def flush_table():
    if table:
        rows=[]
        for i,row in enumerate(table):
            if i==1 and set(row.replace('|','').replace('-','').replace(':','').strip())==set(): continue
            tag='th' if i==0 else 'td'
            cells=row.strip().strip('|').split('|')
            rows.append('<tr>'+''.join(f'<{tag}>'+inline(c.strip())+f'</{tag}>' for c in cells)+'</tr>')
        blocks.append('<table>'+''.join(rows)+'</table>');table.clear()
for line in source.read_text(encoding='utf-8').splitlines()+['']:
    if line.startswith('|'):
        flush();table.append(line);continue
    flush_table()
    if not line.strip(): flush();continue
    if line.startswith('#'):
        flush();level=len(line)-len(line.lstrip('#'));blocks.append(f'<h{level}>'+inline(line[level:].strip())+f'</h{level}>')
    elif line.startswith('- '):
        flush();blocks.append('<p class="item">• '+inline(line[2:])+'</p>')
    else: paragraph.append(line.strip())
body='\n'.join(blocks)
style='body{font:16px/1.55 Segoe UI,Arial,sans-serif;color:#172033;max-width:960px;margin:40px auto;padding:0 24px}h1{font-size:30px}h2{font-size:22px;margin-top:32px;color:#17447c}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #cbd5e1;padding:9px;text-align:left;vertical-align:top}th{background:#eff6ff}code{background:#eef2f7;padding:2px 4px;overflow-wrap:anywhere}img{max-width:100%;height:auto}figure{margin:24px 0}.item{margin:5px 0}@media print{body{margin:0;font-size:11pt}h2{break-after:avoid}tr,figure{break-inside:avoid}@page{size:A4;margin:17mm}}'
body+='<h2>Рукописная схема работы</h2><figure><img src="flow_handwritten.jpg" alt="Фотография рукописной схемы работы бота"></figure>'
body+='<h2>Карта технического прогона PM4Py</h2><figure><img src="../submission/process_acceptance_v3/process.png" alt="26 технических обращений"></figure>'
output='<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Отчёт КлубОК</title><style>'+style+'</style><body>'+body+'</body></html>'
(root/'docs/REPORT.html').write_text(output,encoding='utf-8')
print('docs/REPORT.html rendered with relative local images')

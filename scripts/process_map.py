"""Discover a PM4Py DFG and render with matplotlib (no Graphviz binary needed)."""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.config import ROOT
from bot.journal import Journal

parser = argparse.ArgumentParser()
parser.add_argument('--folder', type=Path, default=ROOT / 'runtime')
parser.add_argument('--output', type=Path, default=ROOT / 'submission/process_live')
parser.add_argument('--label', default='Live metadata (includes developer smoke tests)')
args = parser.parse_args()
import pandas as pd
import pm4py
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import networkx as nx

log = Journal(args.folder)
rows = log.read()
if not rows: raise SystemExit('No events to analyze')
args.output.mkdir(parents=True, exist_ok=True)
frame = pd.DataFrame(rows)
frame = pm4py.format_dataframe(frame, case_id='case_id', activity_key='activity', timestamp_key='timestamp')
dfg, starts, ends = pm4py.discover_dfg(frame)
transitions = defaultdict(list)
cases = defaultdict(list)
for row in rows:
    cases[row['case_id']].append(row)
for events in cases.values():
    for before, after in zip(events, events[1:]):
        elapsed = (datetime.fromisoformat(after['timestamp'])-datetime.fromisoformat(before['timestamp'])).total_seconds()
        transitions[(before['activity'], after['activity'])].append(elapsed)
summary = [dict(source=a,target=b,count=len(v),mean_seconds=sum(v)/len(v)) for (a,b),v in sorted(transitions.items())]
slowest = max(summary, key=lambda x:x['mean_seconds']) if summary else None
result = dict(label=args.label, cases=len(cases), events=len(rows), transitions=summary, slowest=slowest,
              pm4py_version=pm4py.__version__,
              dfg=[dict(source=a,target=b,count=int(c)) for (a,b),c in dfg.items()],
              note='Intervals follow recorded events: received includes classification; sent means Telegram API accepted a response (not read receipt); human_notified to resolved measures manual closure when present. Developer tests are not production benchmarks.')
(args.output / 'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
graph=nx.DiGraph()
for (a,b),count in dfg.items(): graph.add_edge(a,b,weight=int(count))
fig, ax=plt.subplots(figsize=(12,7),layout='constrained')
positions={'received':(-4,0),'classified':(-2,0),'answered':(1,0),
           'queued':(0,-1.8),'refused':(-2,-3.2),'model_unavailable':(0,3),
           'model_selected':(0,1.6),'sent':(3,0),'human_notified':(5,0),
           'send_failed':(3,-1.8),'notify_failed':(5,-1.8),'resolved':(5,-3.2)}
pos={node:positions.get(node,(0,3.5)) for node in graph}
nx.draw_networkx(graph,pos,ax=ax,node_color='#dbeafe',node_size=4400,font_size=10,arrowsize=25,width=1.7)
nx.draw_networkx_edge_labels(graph,pos,edge_labels={(a,b):str(c) for (a,b),c in dfg.items()},ax=ax,font_size=9)
ax.set_title('PM4Py directly-follows graph\n'+args.label,fontsize=14,pad=20)
ax.axis('off')
fig.savefig(args.output/'process.png',dpi=160)
plt.close(fig)
print(json.dumps(result,ensure_ascii=False))

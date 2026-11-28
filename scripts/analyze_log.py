import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.config import ROOT
from bot.journal import Journal

cases = defaultdict(list)
for event in Journal(ROOT / 'runtime').read():
    cases[event['case_id']].append(event)
durations = defaultdict(list)
for events in cases.values():
    for before, after in zip(events, events[1:]):
        delta = (datetime.fromisoformat(after['timestamp']) - datetime.fromisoformat(before['timestamp'])).total_seconds()
        durations[(before['activity'], after['activity'])].append(delta)
for (before, after), values in sorted(durations.items()):
    print(f'{before} -> {after}: {sum(values)/len(values):.6f} сек., n={len(values)}')
if not durations:
    print('Пока нет достаточных данных. Сначала обработайте реальные обращения.')

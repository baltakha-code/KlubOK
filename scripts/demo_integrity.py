"""Create labelled test logs; never alter production logs."""
import json
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.config import ROOT
from bot.journal import Journal, verify, IntegrityError

folder = ROOT / 'submission' / 'integrity_demo'
if folder.exists():
    raise SystemExit('Demo already exists. Preserve evidence; choose a new output folder to rerun.')
clean = Journal(folder / 'original')
for i in range(3):
    clean.append('demo_'+str(i), 'knowledge', 'received', provenance='synthetic_integrity_test')
    clean.append('demo_'+str(i), 'knowledge', 'answered', provenance='synthetic_integrity_test')
changed = folder / 'tampered'
shutil.copytree(clean.folder, changed)
rows = clean.read()
rows[1]['category'] = 'CHANGED_FOR_DEMO'
(changed / 'events.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows), encoding='utf-8')
output = [f'Original: OK ({len(verify(clean.path, clean.checkpoint))} records)']
try:
    verify(changed / 'events.jsonl', changed / 'checkpoint.json')
except IntegrityError as error:
    output.append('Tampered: DETECTED: '+str(error))
else:
    raise SystemExit('ERROR: tampering was not detected')
(folder / 'result.txt').write_text('\n'.join(output), encoding='utf-8')
print('\n'.join(output))

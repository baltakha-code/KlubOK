"""Enable, pause, or inspect the local background watchdog."""
import argparse
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('action',choices=['start','stop','status'])
args=parser.parse_args()
if args.action == 'start':
    from cloud_guard import require_local_mode
    require_local_mode()
folder=ROOT/'runtime';folder.mkdir(exist_ok=True)
if args.action in ('start','stop'):
    (folder/'service_control.json').write_text(json.dumps({'enabled':args.action=='start'}),encoding='utf-8')
    print('Enabled' if args.action=='start' else 'Paused; supervisor applies this within 5 seconds')
else:
    path=folder/'service_status.json'
    print(path.read_text(encoding='utf-8') if path.exists() else 'Supervisor has not started yet')

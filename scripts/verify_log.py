import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.config import ROOT
from bot.journal import verify, IntegrityError

parser = argparse.ArgumentParser(description='Verify SHA-256 event chain and checkpoint')
parser.add_argument('path', nargs='?', type=Path, default=ROOT / 'runtime/events.jsonl')
args = parser.parse_args()
try:
    rows = verify(args.path, args.path.parent / 'checkpoint.json')
    print(f'OK: {len(rows)} records; chain and checkpoint match.')
except (IntegrityError, OSError) as error:
    print(f'FAIL: {error}')
    sys.exit(1)

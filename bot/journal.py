"""Metadata only: never store message text, Telegram IDs or usernames here."""
import hashlib
import threading
import time
import csv
import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


GENESIS = '0' * 64


class IntegrityError(ValueError):
    pass


def event_hash(event):
    payload = {key: value for key, value in event.items() if key != 'hash'}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def verify(path, checkpoint=None):
    path = Path(path)
    previous, count = GENESIS, 0
    rows = []
    if path.exists():
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            try:
                row = json.loads(line)
                if not isinstance(row, dict) or row.get('prev_hash') != previous or row.get('hash') != event_hash(row):
                    raise IntegrityError(f'Invalid chain at line {number}')
            except (ValueError, TypeError) as error:
                raise IntegrityError(f'Invalid record at line {number}') from error
            rows.append(row)
            previous, count = row['hash'], count + 1
    if checkpoint is not None:
        checkpoint = Path(checkpoint)
        if checkpoint.exists():
            try:
                expected = json.loads(checkpoint.read_text(encoding='utf-8'))
            except ValueError as error:
                raise IntegrityError('Invalid checkpoint') from error
            if expected != {'count': count, 'hash': previous}:
                raise IntegrityError('Checkpoint mismatch: deletion or modification detected')
        elif count:
            raise IntegrityError('Missing checkpoint')
    return rows


class Journal:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / 'events.jsonl'
        self.checkpoint = self.folder / 'checkpoint.json'
        self.lock = threading.RLock()
        self.read()

    def append(self, case_id, category, activity, *, occurred_at=None, **metadata):
        event = dict(event_id=uuid.uuid4().hex, case_id=case_id,
                     timestamp=occurred_at or datetime.now(timezone.utc).isoformat(),
                     category=category, activity=activity, **metadata)
        with self.lock:
            rows = self.read()
            event['prev_hash'] = rows[-1]['hash'] if rows else GENESIS
            event['hash'] = event_hash(event)
            with self.path.open('a', encoding='utf-8', newline='\n') as stream:
                stream.write(json.dumps(event, ensure_ascii=False) + '\n')
                stream.flush()
            temporary = self.checkpoint.with_suffix('.tmp')
            temporary.write_text(json.dumps({'count': len(rows) + 1, 'hash': event['hash']}), encoding='utf-8')
            # Antivirus/indexer may briefly hold the destination on Windows.
            for attempt in range(8):
                try:
                    temporary.replace(self.checkpoint)
                    break
                except PermissionError:
                    if attempt == 7:
                        raise
                    time.sleep(min(.01 * 2**attempt, .2))

    def read(self):
        return verify(self.path, self.checkpoint)

    def pending(self):
        events = self.read()
        resolved = {e['case_id'] for e in events if e['activity'] == 'resolved'}
        return [e for e in events if e['activity'] == 'queued' and e['case_id'] not in resolved]

    def resolve(self, case_id):
        event = next((e for e in self.pending() if e['case_id'] == case_id), None)
        if not event:
            return False
        self.append(case_id, event['category'], 'resolved')
        return True

    def report(self):
        events = self.read()
        categories = Counter(e['category'] for e in events if e['activity'] == 'received')
        actions = Counter(e['activity'] for e in events)
        return ('Обращений: ' + str(actions['received']) + '\n' +
                '\n'.join(f'{k}: {v}' for k, v in sorted(categories.items())) +
                f"\nВ очереди у человека (всего создано): {actions['queued']}\n" +
                f"Сбоев модели: {actions['model_unavailable']}\nОтветов через нейросеть: {actions['model_selected']}\n" +
                f"Открытых обращений: {len(self.pending())}\nЗакрыто: {actions['resolved']}")

    def export(self):
        path = self.folder / 'events.csv'
        fields = ['event_id', 'case_id', 'timestamp', 'category', 'activity', 'reason', 'prev_hash', 'hash']
        with path.open('w', newline='', encoding='utf-8-sig') as stream:
            writer = csv.DictWriter(stream, fields, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(self.read())
        return path

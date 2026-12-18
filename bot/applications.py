"""Event applications and demo tickets. Delivery data (chat_id) lives only in runtime/applications.json (git-ignored),
never in the hash-chained journal."""
import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Same fixed demo schedule as data/knowledge.json (30 Nov - 6 Dec 2026, MSK).
EVENTS = {
    'movie': {'name': 'Киновечер', 'date': '2 декабря 2026', 'time': '18:00–20:00', 'place': 'зал А'},
    'games': {'name': 'Настольные игры', 'date': '4 декабря 2026', 'time': '17:00–20:00', 'place': 'комната Б'},
    'mic': {'name': 'Открытый микрофон', 'date': '6 декабря 2026', 'time': '18:00–20:00', 'place': 'зал А'},
}
STATUS = {'pending': 'Ожидает рассмотрения', 'issued': 'Билет выдан', 'rejected': 'Отклонена', 'closed': 'Закрыта'}


class Applications:
    def __init__(self, folder):
        self.path = Path(folder) / 'applications.json'
        self.lock = threading.RLock()

    def _load(self):
        return json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else {}

    def _save(self, data):
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
        temp.replace(self.path)

    def create(self, chat_id, event):
        if event not in EVENTS:
            raise KeyError(event)
        with self.lock:
            data = self._load()
            if any(a['chat_id'] == chat_id and a['event'] == event and a['status'] in ('pending', 'issued') for a in data.values()):
                return None  # duplicate
            case_id = uuid.uuid4().hex[:12]
            data[case_id] = {'chat_id': chat_id, 'event': event, 'status': 'pending', 'ticket': None,
                             'created': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}
            self._save(data)
            return case_id

    def get(self, case_id):
        return self._load().get(case_id)

    def open_items(self):
        return {k: v for k, v in self._load().items() if v['status'] in ('pending', 'issued')}

    def transition(self, case_id, action):
        """action: issue | reject | close. Returns (application, error). Issue is possible once, from 'pending' only."""
        with self.lock:
            data = self._load()
            app = data.get(case_id)
            if not app:
                return None, 'Заявка не найдена.'
            status = app['status']
            if action == 'issue' and status == 'pending':
                app['status'], app['ticket'] = 'issued', 'KO-' + uuid.uuid4().hex[:8].upper()
            elif action == 'reject' and status == 'pending':
                app['status'] = 'rejected'
            elif action == 'close' and status in ('pending', 'issued'):
                app['status'] = 'closed'
            else:
                return app, f'Действие недоступно: статус заявки — «{STATUS[status]}».'
            self._save(data)
            return app, None


def ticket_text(app):
    e = EVENTS[app['event']]
    return (f"🎫 Учебный билет № {app['ticket']}\nМероприятие: {e['name']}\nДата: {e['date']}\n"
            f"Время: {e['time']} (МСК)\nМесто: {e['place']}\nДемонстрационный билет, не является реальным.")

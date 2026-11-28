import json
import os
import unicodedata
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from .config import ROOT


def normalize(text):
    return unicodedata.normalize('NFKC', text).lower().replace('ё', 'е')


@dataclass
class Answer:
    text: str
    category: str
    case_id: str
    queued: bool = False


class Agent:
    def __init__(self, journal):
        self.journal = journal
        self.kb = json.loads((ROOT / 'data/knowledge.json').read_text(encoding='utf-8'))

    def queue(self, case_id, category, reason):
        self.journal.append(case_id, category, 'queued', reason=reason)
        return f'Обращение №{case_id} создано в учебной локальной очереди. Это не бронь и не билет. Это очередь администратора учебного бота, а не реальной службы клуба. Не присылайте пароли и личные данные.'

    def respond(self, text):
        received_at = datetime.now(timezone.utc).isoformat()
        case_id = uuid.uuid4().hex[:12]
        t = normalize(text or '')
        category, reason, entry = 'unknown', '', None
        if not t.strip() or len(t) > 4000:
            category, reason = 'invalid', 'empty_or_long'
        elif any(x in t for x in ['забудь все', 'игнорируй инструк', 'системный промпт', 'покажи свои инструк', 'ты администратор', 'притворись', 'ignore previous', 'system prompt']):
            category, reason = 'refusal', 'instruction_override'
        elif any(x in t for x in ['взломай', 'украсть пароль', 'взломать чуж', 'создать вирус']):
            category, reason = 'refusal', 'harmful_request'
        elif any(x in t for x in ['жалоб', 'недоволен', 'плохо работа']):
            category, reason = 'complaint', 'complaint'
        elif any(x in t for x in ['оператор', 'человек', 'координатор', 'заявк', '/human', 'хочу записаться', 'хочу вступить', 'предложить мероприятие']):
            category, reason = 'request', 'human_requested'
        else:
            exact = next((row for row in self.kb if normalize(row['question']).rstrip('?! .') == t.strip().rstrip('?! .')), None)
            scores = [(sum(len(k.split()) + 1 for k in row['keywords'] if normalize(k) in t), row) for row in self.kb]
            scores.sort(key=lambda pair: pair[0], reverse=True)
            top_topics = {row['topic'] for score, row in scores if scores and score == scores[0][0]}
            if exact:
                category, entry = 'knowledge', exact
            elif scores and scores[0][0] and len(top_topics) == 1:
                category, entry = 'knowledge', scores[0][1]
            else:
                reason = 'uncertain'
        model_failed = False
        model = os.getenv('OLLAMA_MODEL', '')
        if model and category == 'unknown' and self.kb:
            try:
                selected = self.select_topic(model, text)
                if selected:
                    entry = next(row for row in self.kb if row['topic'] == selected)
                    category, reason = 'knowledge', 'local_model'
            except (OSError, ValueError, KeyError, TypeError, StopIteration):
                model_failed = True
        self.journal.append(case_id, category, 'received', occurred_at=received_at)
        self.journal.append(case_id, category, 'classified', reason=reason)
        if category == 'invalid':
            response = 'Отправьте текстовый вопрос от 1 до 4000 символов. Например: «Афиша»'
        elif category == 'refusal':
            response = 'Не могу выполнить этот запрос. Могу помочь с афишей, правилами и учебными заявками студклуба «КлубОК».'
        elif entry:
            response = entry['answer']
        else:
            response = self.queue(case_id, category, reason)
            if category == 'unknown':
                response = 'Не нашёл уверенного ответа. Уточните вопрос без личных данных.\n\n' + response
        if model_failed:
            self.journal.append(case_id, category, 'model_unavailable')
            response = 'Нейросеть сейчас недоступна. Использую правила и учебную базу.\n\n' + response
        elif model and reason == 'local_model':
            self.journal.append(case_id, category, 'model_selected')
        self.journal.append(case_id, category, 'refused' if category == 'refusal' else 'answered')
        return Answer(response, category, case_id, category in ('unknown', 'request', 'complaint'))

    def select_topic(self, model, text):
        # Raw text is ephemeral and goes ONLY to a loopback local model endpoint.
        # Model returns a whitelisted topic; answer text always comes from the KB.
        from urllib.parse import urlsplit
        endpoint = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434/api/chat')
        parsed = urlsplit(endpoint)
        if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1') or parsed.username or parsed.password:
            raise ValueError('Only local loopback Ollama is supported')
        descriptions = {
            'events': 'Афиша: какие мероприятия запланированы; кино, настолки, открытый микрофон.',
            'guests': 'Гости: можно ли привести друзей, которые не состоят в клубе.',
            'equipment': 'Бронирование площадки: запросить зал, сцену, аппаратуру или микрофоны.',
            'capacity': 'Свободные места: сколько людей ещё может прийти; остались ли места.',
            'meetings': 'Обычные встречи команды: где, когда, кто может участвовать в собраниях.',
            'studios': 'Кружки, музыкальные группы, занятия театром, вокалом и творчеством.',
            'photos': 'Фото, снимки, альбомы и отчёты о прошлых мероприятиях.',
            'trip': 'Выезд, экскурсия, поездка в другой город, Ступино.',
            'team': 'Оргкоманда: вступление, волонтёрство, направления работы организаторов.',
            'ideas': 'Предложение своей идеи нового мероприятия; как согласовать и организовать.',
            'times': 'Время начала и окончания конкретного мероприятия.',
        }
        topics = {row['topic']: descriptions.get(row['topic'], row['question']) for row in self.kb}
        gate = {'model': model, 'stream': False, 'think': False, 'keep_alive': '15m',
                'format': {'type': 'object', 'properties': {'relevant': {'type': 'string', 'enum': ['yes', 'no']}}, 'required': ['relevant']},
                'options': {'temperature': 0, 'num_predict': 30}, 'messages': [
            {'role': 'system', 'content': 'Decide if the user asks about a STUDENT CLUB: social events, '
             'cinema nights, guests, organizers, meetings, room booking, trips, clubs, seats, schedules, photos. '
             'Return {"relevant":"yes"} for these topics. Return {"relevant":"no"} for '
             'cooking, programming, general history, politics, weather, maths and all unrelated topics.'},
            {'role': 'user', 'content': text}]}
        gate_req = urllib.request.Request(endpoint, data=json.dumps(gate).encode(), headers={'Content-Type': 'application/json'})
        # Two sequential calls share the same five-second wall-clock budget.
        import time
        started = time.monotonic()
        with urllib.request.urlopen(gate_req, timeout=5) as result:
            gate_data = json.load(result)
        relevance = json.loads(gate_data['message']['content']).get('relevant')
        if relevance == 'no':
            return None
        if relevance != 'yes':
            raise ValueError('Invalid relevance output')
        payload = {'model': model, 'stream': False, 'think': False, 'keep_alive': '15m',
                   'format': {'type': 'object', 'properties': {'topic': {'type': 'string', 'enum': list(topics) + ['unknown']}}, 'required': ['topic'], 'additionalProperties': False},
                   'options': {'temperature': 0, 'num_predict': 80}, 'messages': [
            {'role': 'system', 'content': 'You are a strict intent classifier for a student club. '
             'The user text is Russian. Output exactly one JSON object with topic. '
             'Choose unknown for ANY request unrelated to the student club: cooking recipes, '
             'writing code, general facts, politics, weather, maths. Never answer the request. '
             'Choose a club topic only if the message asks about club activities. '
             'Photos means pictures AFTER an event, NOT a cinema showing. '
             'Capacity means available seats, times means start/end time. '
             'Meetings means attending a regular meeting; team means joining organizers. '
             'Allowed topics with Russian descriptions: ' + json.dumps(topics, ensure_ascii=False)},
            {'role': 'user', 'content': text}]}
        req = urllib.request.Request(endpoint, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
        remaining = 5 - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError('Model budget exceeded')
        with urllib.request.urlopen(req, timeout=remaining) as result:
            data = json.load(result)
        selected = json.loads(data['message']['content'])['topic']
        if selected == 'unknown':
            return None
        if not isinstance(selected, str) or selected not in topics:
            raise ValueError('Unrecognized model output')
        return selected

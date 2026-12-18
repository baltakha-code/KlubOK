import json
import os
import time
from .agent import Agent
from .applications import EVENTS, STATUS, ticket_text
from .config import ROOT, load_env
from .journal import Journal, IntegrityError
from .process_lock import ProcessLock, AlreadyRunning
from .telegram import Telegram, TelegramError

HELP = ('Привет! Я КлубОК — бот студенческого клуба. Учебные данные: мероприятия и правила вымышлены, заявки не бронируют места.\n'
        'Спрашивайте про афишу, встречи, кружки и правила участия — как удобно, своими словами.\n'
        '/human — очередь к человеку\n/report — отчёт администратора\n'
        '/queue — очередь администратора\n/resolve НОМЕР — закрыть обращение (администратор)\n/verify — проверка целостности журнала (администратор)\n'
        'Не отправляйте личные данные, ссылки с токенами, пароли и коды. '
        'Текст сообщений не сохраняется. Администратор получает только номер и категорию обращения.')


def event_line(key):
    e = EVENTS[key]
    return f"{e['name']} — {e['date']}, {e['time']}, {e['place']}"


def admin_buttons(case_id):
    return [[{'text': 'Выдать билет', 'callback_data': f'a:issue:{case_id}'}],
            [{'text': 'Отклонить заявку', 'callback_data': f'a:reject:{case_id}'}],
            [{'text': 'Закрыть обращение', 'callback_data': f'a:close:{case_id}'}]]


def handle_callback(cb, api, agent, admin):
    chat_id = cb['message']['chat']['id']
    parts = cb.get('data', '').split(':')
    note = ''
    if parts[0] == 'ev' and len(parts) == 2 and parts[1] in EVENTS:
        api.send(chat_id, f'Подать заявку на мероприятие?\n{event_line(parts[1])}',
                 inline=[[{'text': 'Подтвердить', 'callback_data': f'ok:{parts[1]}'}, {'text': 'Отмена', 'callback_data': 'no'}]])
    elif parts[0] == 'ok' and len(parts) == 2 and parts[1] in EVENTS:
        case_id = agent.apps.create(chat_id, parts[1])
        if not case_id:
            api.send(chat_id, 'У вас уже есть активная заявка на это мероприятие.')
        else:
            agent.journal.append(case_id, 'application', 'queued', reason='event:' + parts[1])
            api.send(chat_id, f'Заявка №{case_id} принята.\n{event_line(parts[1])}\nСтатус: {STATUS["pending"]}. '
                              'Когда администратор рассмотрит её, я пришлю уведомление.')
            if admin:
                try:
                    api.send(admin, f'Новая заявка №{case_id}\n{event_line(parts[1])}\nСтатус: {STATUS["pending"]}', inline=admin_buttons(case_id))
                    agent.journal.append(case_id, 'application', 'human_notified')
                except TelegramError as error:
                    agent.journal.append(case_id, 'application', 'notify_failed', reason=str(error.code))
    elif parts[0] == 'no':
        api.send(chat_id, 'Хорошо, заявку не подаю.')
    elif parts[0] == 'a' and len(parts) == 3:
        if not admin or str(cb.get('from', {}).get('id')) != admin or str(chat_id) != admin:
            note = 'Только для администратора.'
        else:
            action, case_id = parts[1], parts[2]
            app, error = agent.apps.transition(case_id, action)
            if error:
                note = error
            else:
                event = event_line(app['event'])
                agent.journal.append(case_id, 'application', {'issue': 'ticket_issued', 'reject': 'rejected', 'close': 'closed'}[action])
                if action in ('reject', 'close'):
                    agent.journal.resolve(case_id)
                if action == 'issue':
                    user_text = f'Заявка №{case_id} одобрена!\n\n' + ticket_text(app)
                elif action == 'reject':
                    user_text = f'Заявка №{case_id} ({event}) отклонена.'
                else:
                    user_text = f'Обращение №{case_id} ({event}) закрыто.'
                try:
                    api.send(app['chat_id'], user_text)
                    note = 'Готово, пользователь уведомлён.'
                except TelegramError:
                    agent.journal.append(case_id, 'application', 'send_failed')
                    note = 'Статус изменён, но уведомить пользователя не удалось.'
    if cb.get('id'):
        try:
            api.call('answerCallbackQuery', callback_query_id=cb['id'], text=note[:190])
        except TelegramError:
            pass
    if note and parts[0] == 'a':
        api.send(chat_id, note)


def handle(message, api, agent, admin):
    if message.get('chat', {}).get('type') != 'private':
        return
    chat_id = message['chat']['id']
    text = message.get('text', '')
    parts = text.split(maxsplit=1)
    command = parts[0].split('@')[0] if parts else ''
    if command in ('/start', '/help'):
        reply = HELP
    elif command in ('/report', '/queue', '/resolve', '/verify'):
        if str(chat_id) != admin or not admin:
            reply = 'Эта команда доступна только администратору.'
        elif command == '/report':
            reply = agent.journal.report()
        elif command == '/verify':
            try:
                events = agent.journal.read()  # raises IntegrityError if chain/checkpoint is broken
                reply = f"Цепочка хэшей цела: событий {len(events)}, последний хэш {events[-1]['hash'][:16] if events else '-'}…"
            except IntegrityError as error:
                reply = f'ЦЕПОЧКА НАРУШЕНА: {error}. Сохраните events.jsonl и checkpoint.json для разбора, не удаляйте их.'
        elif command == '/resolve':
            case_id = parts[1].strip() if len(parts) > 1 else ''
            if not case_id:
                reply = 'Укажите номер: /resolve НОМЕР'
            else:
                reply = 'Обращение закрыто.' if agent.journal.resolve(case_id) else 'Открытое обращение с таким номером не найдено.'
        else:
            apps = agent.apps.open_items()
            others = [e for e in agent.journal.pending() if e['case_id'] not in apps][-20:]
            for case_id, a in list(apps.items())[-20:]:
                api.send(chat_id, f"Заявка №{case_id}\n{event_line(a['event'])}\nПодана: {a['created']}\nСтатус: {STATUS[a['status']]}"
                         + (f"\nБилет: {a['ticket']}" if a['ticket'] else ''), inline=admin_buttons(case_id))
            reply = '\n'.join(f"№{e['case_id']} · {e['category']} · {e['reason']}" for e in others) or ('' if apps else 'Очередь пуста.')
            if not reply:
                return
    elif text.strip().lower().rstrip('!. ') == 'подать заявку':
        api.send(chat_id, 'На какое мероприятие подаём заявку? Выберите из афиши:',
                 inline=[[{'text': event_line(k), 'callback_data': 'ev:' + k}] for k in EVENTS])
        return
    else:
        answer = agent.respond(text)
        try:
            api.send(chat_id, answer.text)
        except TelegramError as error:
            agent.journal.append(answer.case_id, answer.category, 'send_failed', reason=str(error.code))
            raise
        agent.journal.append(answer.case_id, answer.category, 'sent')
        if answer.queued and admin:
            try:
                if str(chat_id) != admin:
                    api.send(admin, f'Учебное обращение №{answer.case_id} · {answer.category}. Текст и контакты не передаются. /queue — очередь; /resolve {answer.case_id} — закрыть.')
                agent.journal.append(answer.case_id, answer.category, 'human_notified')
            except TelegramError as error:
                agent.journal.append(answer.case_id, answer.category, 'notify_failed', reason=str(error.code))
        return
    api.send(chat_id, reply)


def run():
    load_env()
    token = os.getenv('TELEGRAM_BOT_TOKEN', '')
    if not token:
        raise SystemExit('Заполните TELEGRAM_BOT_TOKEN в локальном файле .env. См. README.md.')
    api = Telegram(token)
    journal = Journal(ROOT / 'runtime')
    agent = Agent(journal)
    admin = os.getenv('ADMIN_CHAT_ID', '')
    offset_path = ROOT / 'runtime/offset.txt'
    offset = int(offset_path.read_text()) if offset_path.exists() else 0
    print('КлубОК запущен. Остановка: Ctrl+C.', flush=True)
    while True:
        try:
            updates = api.call('getUpdates', offset=offset, timeout=25, allowed_updates=['message', 'callback_query'])
            for update in updates:
                try:
                    if 'message' in update:
                        handle(update['message'], api, agent, admin)
                    elif 'callback_query' in update and 'message' in update['callback_query']:
                        handle_callback(update['callback_query'], api, agent, admin)
                except TelegramError as error:
                    if error.code not in (400, 403):
                        raise
                offset = update['update_id'] + 1
                temp = offset_path.with_suffix('.tmp')
                temp.write_text(str(offset))
                temp.replace(offset_path)
        except TelegramError as error:
            if error.code in (401, 404, 409):
                raise SystemExit(f'Остановка: ошибка API {error.code}. Проверьте токен и отсутствие второго экземпляра.') from None
            print(f'Связь с Telegram недоступна ({error.code}); повтор.', flush=True)
            time.sleep(max(3, min(error.retry_after, 60)))
        except KeyboardInterrupt:
            print('Бот остановлен.')
            break


def main():
    try:
        with ProcessLock(ROOT / 'runtime/bot.lock'):
            run()
    except AlreadyRunning:
        raise SystemExit('Бот уже запущен. Второй экземпляр остановлен.') from None
    except IntegrityError:
        raise SystemExit('Проверка целостности журнала не пройдена. Сохраните журнал и checkpoint для разбора; см. README.md.') from None


if __name__ == '__main__':
    main()

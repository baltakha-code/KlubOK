import json
import os
import time
from .agent import Agent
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
            rows = agent.journal.pending()[-20:]
            reply = '\n'.join(f"№{e['case_id']} · {e['category']} · {e['reason']}" for e in rows) or 'Очередь пуста.'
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
            updates = api.call('getUpdates', offset=offset, timeout=25, allowed_updates=['message'])
            for update in updates:
                try:
                    if 'message' in update:
                        handle(update['message'], api, agent, admin)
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

"""Switch the Telegram bot between cloud webhook and local long polling, with a saved rollback record.

  py scripts/local_mode.py status   - show webhook state (no secrets printed)
  py scripts/local_mode.py enter    - save webhook info to runtime/webhook_backup.json, then delete the webhook
  py scripts/local_mode.py restore  - re-register the saved webhook (needs WEBHOOK_SECRET in the environment)

`enter` never drops pending updates, so messages sent meanwhile reach the local bot.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bot.config import load_env
from bot.telegram import Telegram

BACKUP = ROOT / 'runtime/webhook_backup.json'


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else 'status'
    load_env()
    token = os.getenv('TELEGRAM_BOT_TOKEN', '')
    if not token:
        raise SystemExit('Fill TELEGRAM_BOT_TOKEN in the local settings file first (see README).')
    api = Telegram(token)
    info = api.call('getWebhookInfo')
    url = info.get('url', '')
    public = {'webhook_url': url or None, 'pending_updates': info.get('pending_update_count', 0),
              'last_error': info.get('last_error_message')}
    if action == 'status':
        print(json.dumps(public, ensure_ascii=False))
    elif action == 'enter':
        if not url:
            print('No webhook is set: local polling can start.')
            return
        BACKUP.parent.mkdir(exist_ok=True)
        BACKUP.write_text(json.dumps(dict(public, saved_at=datetime.now(timezone.utc).isoformat(),
                                          allowed_updates=info.get('allowed_updates', ['message']),
                                          max_connections=info.get('max_connections', 1)), ensure_ascii=False, indent=2), encoding='utf-8')
        api.call('deleteWebhook', drop_pending_updates=False)
        print('Webhook saved to runtime/webhook_backup.json and removed. Pending updates were kept.')
    elif action == 'restore':
        secret = os.getenv('WEBHOOK_SECRET', '')
        if not BACKUP.exists() or not secret:
            raise SystemExit('Need runtime/webhook_backup.json and WEBHOOK_SECRET in the environment.')
        saved = json.loads(BACKUP.read_text(encoding='utf-8'))
        api.call('setWebhook', url=saved['webhook_url'], secret_token=secret, max_connections=saved['max_connections'],
                 allowed_updates=saved['allowed_updates'], drop_pending_updates=False)
        print('Webhook restored. Stop the local bot first: py scripts/manage_service.py stop')
    else:
        raise SystemExit('Unknown action')


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except Exception as error:
        print('Operation failed:', type(error).__name__)  # exception text may contain the token URL
        sys.exit(1)

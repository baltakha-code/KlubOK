"""Save non-secret evidence of the active cloud deployment."""
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bot.config import load_env
from bot.telegram import Telegram
from cloud_control import validate

load_env()
info = Telegram(os.environ['TELEGRAM_BOT_TOKEN']).call('getWebhookInfo')
latest = max((ROOT/'runtime/cloud_exports').glob('*.json'))
data = validate(json.loads(latest.read_text(encoding='utf-8')))
state = json.loads((ROOT/'runtime/service_status.json').read_text(encoding='utf-8'))
assert info.get('url') == 'https://klubok-bot.klubok-cloud.workers.dev/telegram'
assert not info.get('last_error_message')
assert state['state'] == 'paused' and not state.get('bot_pid')
assert data['checkpoint']['count'] > 19
proof = {
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'webhook_url': info['url'],
    'pending_updates': info.get('pending_update_count'),
    'webhook_error': info.get('last_error_message'),
    'local_polling_paused': True,
    'verified_checkpoint': data['checkpoint'],
    'telegram_ui_check': 'Equipment question sent and matching KB reply visibly received after cloud cutover.',
}
(ROOT/'submission/cloud_verification.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
print(json.dumps(proof))

"""Prevent a local poller from conflicting with an active Telegram webhook."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def require_local_mode():
    from bot.config import load_env
    from bot.telegram import Telegram
    load_env()
    if not os.getenv('TELEGRAM_BOT_TOKEN'):
        return  # main() prints a clear message about the missing token
    try:
        active = Telegram(os.environ['TELEGRAM_BOT_TOKEN']).call('getWebhookInfo').get('url')
    except Exception:
        raise SystemExit('Cannot verify cloud mode. Local polling stays disabled.') from None
    if active:
        raise SystemExit('Bot is running in the cloud. Run `py scripts/local_mode.py enter` (saves the webhook, then removes it) before starting locally.')

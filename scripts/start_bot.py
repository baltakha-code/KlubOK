"""Start project-local model when configured, then run the bot in foreground."""
import json
import os
import runpy
import sys
import time
import urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bot.config import load_env
load_env()
from cloud_guard import require_local_mode
require_local_mode()
if os.getenv('OLLAMA_MODEL'):
    try:
        runpy.run_path(str(ROOT/'scripts/start_model.py'),run_name='__main__')
    except SystemExit:
        print('Local model runtime is not installed; bot will use safe fallback.',flush=True)
    for attempt in range(10):
        try:
            with urllib.request.urlopen('http://127.0.0.1:11434/api/version',timeout=1):pass
            break
        except OSError:time.sleep(1)
    # A cold model/grammar can take longer than a normal warm request.
    from bot.agent import Agent
    from bot.journal import Journal
    for attempt in range(2):
        try:
            Agent(Journal(ROOT/'runtime')).select_topic(os.environ['OLLAMA_MODEL'],'Какие события запланированы в студклубе?')
            print('Local model warmed.',flush=True)
            break
        except (OSError, ValueError, KeyError, TypeError):
            print('Model warm-up unavailable; safe fallback remains active.',flush=True)
from bot.__main__ import main
main()

"""User-session watchdog: no console, one bot, crash recovery, temporary sleep inhibition."""
import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bot.process_lock import ProcessLock, AlreadyRunning
RUNTIME=ROOT/'runtime'
CONTROL=RUNTIME/'service_control.json'
STATUS=RUNTIME/'service_status.json'
INTERVAL=5


def enabled():
    if not CONTROL.exists():return True
    try:return json.loads(CONTROL.read_text(encoding='utf-8')).get('enabled') is True
    except (OSError,ValueError):return False


def status(**values):
    values.update(supervisor_pid=os.getpid(),updated_at=time.time())
    temp=STATUS.with_suffix('.tmp')
    try:
        temp.write_text(json.dumps(values),encoding='utf-8')
        temp.replace(STATUS)
    except OSError:
        logging.warning('Cannot refresh service status file')


def sleep_inhibition(active):
    # Per-thread request, automatically cleared on process exit; display may turn off.
    if os.name=='nt':
        value=0x80000000 | (0x00000001 if active else 0)
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(value))
    return False


def model_alive():
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/version',timeout=2) as r:
            return r.status==200
    except (OSError,ValueError):return False


def start_child():
    env=dict(os.environ,PYTHONUTF8='1',PYTHONUNBUFFERED='1')
    process=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/start_bot.py')],cwd=ROOT,
        env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',
        creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    def drain():
        try:
            for line in process.stdout:
                safe=re.sub(r'\b\d{8,}:[A-Za-z0-9_-]{20,}\b','[TOKEN REDACTED]',line.rstrip())
                logging.info('bot: %s',safe)
        finally:process.stdout.close()
    threading.Thread(target=drain,daemon=True).start()
    (RUNTIME/'bot.pid').write_text(str(process.pid),encoding='utf-8')
    logging.info('Started bot pid=%s',process.pid)
    return process


def bot_lock_busy():
    try:
        with ProcessLock(RUNTIME/'bot.lock'):return False
    except AlreadyRunning:return True


def stop_child(child):
    # Terminate only the Popen child owned by this watchdog, never a PID read from disk.
    if child is not None and child.poll() is None:
        child.terminate()
        try:child.wait(timeout=10)
        except subprocess.TimeoutExpired:child.kill();child.wait(timeout=5)


def supervise():
    RUNTIME.mkdir(exist_ok=True)
    handler=RotatingFileHandler(RUNTIME/'service.log',maxBytes=2*1024*1024,backupCount=3,encoding='utf-8')
    logging.basicConfig(level=logging.INFO,handlers=[handler],format='%(asctime)s %(levelname)s %(message)s')
    child=None;restarts=0;last_model_check=0;model_ok=False
    with ProcessLock(RUNTIME/'supervisor.lock'):
        (RUNTIME/'supervisor.pid').write_text(str(os.getpid()),encoding='utf-8')
        logging.info('Supervisor started')
        try:
            while True:
                if not enabled():
                    stop_child(child);child=None;sleep_inhibition(False)
                    status(state='paused',bot_pid=None,restarts=restarts,keep_awake=False)
                    time.sleep(INTERVAL);continue
                awake=sleep_inhibition(True)
                if time.monotonic()-last_model_check>=30:
                    model_ok=model_alive()
                    if not model_ok and (ROOT/'.tools/ollama/ollama.exe').exists():
                        try:
                            subprocess.run([sys.executable,str(ROOT/'scripts/start_model.py')],cwd=ROOT,
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                        except (OSError,subprocess.TimeoutExpired):logging.warning('Model restart not ready')
                        model_ok=model_alive()
                    last_model_check=time.monotonic()
                if child is not None and child.poll() is not None:
                    logging.warning('Bot exited code=%s; restarting',child.returncode)
                    restarts+=1;child=None
                external=False
                if child is None:
                    external=bot_lock_busy()
                    if not external:child=start_child()
                status(state='external_bot' if external else 'running',bot_pid=child.pid if child else None,
                       restarts=restarts,model_available=model_ok,keep_awake=awake)
                time.sleep(INTERVAL)
        finally:
            stop_child(child);sleep_inhibition(False)
            status(state='stopped',bot_pid=None,restarts=restarts,keep_awake=False)


if __name__=='__main__':
    try:supervise()
    except AlreadyRunning:pass

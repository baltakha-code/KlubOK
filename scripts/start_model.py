"""Start the project-local Ollama server on loopback only, without a visible window."""
import json
import os
import subprocess
import urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
try:
    with urllib.request.urlopen('http://127.0.0.1:11434/api/version',timeout=2) as r:
        print('Ollama already available:',json.load(r).get('version'))
except OSError:
    exe=ROOT/'.tools/ollama/ollama.exe'
    if not exe.exists():raise SystemExit('Run python scripts/setup_ollama.py first.')
    (ROOT/'runtime').mkdir(exist_ok=True)
    env=dict(os.environ, OLLAMA_HOST='127.0.0.1:11434', OLLAMA_MODELS=str(ROOT/'.tools/models'),
             OLLAMA_VULKAN='1', OLLAMA_NO_CLOUD='1', OLLAMA_NOHISTORY='1')
    with (ROOT/'runtime/model.stdout.log').open('ab') as out, (ROOT/'runtime/model.stderr.log').open('ab') as err:
        process=subprocess.Popen([str(exe),'serve'],cwd=exe.parent,env=env,stdout=out,stderr=err,
                                 creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    (ROOT/'runtime/model.pid').write_text(str(process.pid))
    print('Started project-local Ollama PID:',process.pid)

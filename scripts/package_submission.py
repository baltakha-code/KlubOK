"""Build a secret-free submission archive from tracked repository files."""
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'delivery';out.mkdir(exist_ok=True)
if subprocess.check_output(['git','status','--porcelain'],cwd=root).strip():
    raise SystemExit('Commit project changes before packaging so source and Git bundle match.')
files=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode('utf-8').split('\0')
files=[name for name in files if name]
for name in files:
    parts=Path(name).parts
    if name in ('.env','.cloudflare.env') or any(part in ('node_modules','.wrangler') for part in parts) or parts[0] in ('.git','.venv','.tools','runtime','delivery'):
        raise SystemExit('Unsafe tracked path: '+name)
    data=(root/name).read_bytes()
    if re.search(rb'\b[0-9]{8,}:[A-Za-z0-9_-]{30,}\b',data):
        raise SystemExit('Potential token detected: '+name)
bundle=out/'repository.bundle'
subprocess.run(['git','bundle','create',str(bundle),'--all'],cwd=root,check=True,stdout=subprocess.DEVNULL)
manifest={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in files}
manifest['repository.bundle']=hashlib.sha256(bundle.read_bytes()).hexdigest()
archive=out/'KlubOK_submission.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for name in files:z.write(root/name,name)
    z.write(bundle,'repository.bundle')
    z.writestr('MANIFEST_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    z.writestr('OPEN_FIRST.txt', 'Report: output/pdf/KlubOK_report.pdf or docs/REPORT.html. Source: README.md.\nGit history: git clone repository.bundle KlubOK\n.env is intentionally excluded. Configure your own token to run.\nAI use and remaining course requirements: docs/STUDENT_TASKS.md\n')
with zipfile.ZipFile(archive) as z:
    if z.testzip():raise SystemExit('Archive CRC check failed')
    for name,digest in manifest.items():
        if hashlib.sha256(z.read(name)).hexdigest()!=digest:raise SystemExit('Archive hash mismatch')
print(f'Package verified: {len(files)} files + Git bundle + manifest. {archive}')

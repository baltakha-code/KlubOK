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
def git(*args):
    return subprocess.check_output(['git', *args], cwd=root)


branch = git('symbolic-ref', 'HEAD').decode().strip()
commits = git('rev-list', 'HEAD').decode().splitlines()
files = []
blobs = {}
for commit in commits:
    for record in git('ls-tree', '-rz', commit).split(b'\0'):
        if not record:
            continue
        meta, raw_name = record.split(b'\t', 1)
        mode, kind, oid = meta.split()
        name = raw_name.decode('utf-8')
        path = Path(name.lower())
        restricted = {'.git','.venv','.tools','runtime','delivery','node_modules','.wrangler'}
        if (kind != b'blob' or mode == b'120000' or restricted.intersection(path.parts)
                or path.name.startswith(('.dev.vars','.cloudflare.env'))
                or (path.name.startswith('.env') and path.name != '.env.example')):
            raise SystemExit(f'Unsafe tracked path in {commit[:7]}: {name}')
        blobs[oid] = name
        if commit == commits[0]:
            files.append(name)

# Check earlier versions as well. A file deleted from HEAD may still be in the bundle.
token = re.compile(rb'\b(?:[0-9]{7,}:[A-Za-z0-9_-]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b')
with subprocess.Popen(['git', 'cat-file', '--batch'], cwd=root,
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE) as batch:
    for oid, name in blobs.items():
        batch.stdin.write(oid + b'\n')
        batch.stdin.flush()
        actual, kind, size = batch.stdout.readline().split()
        if actual != oid or kind != b'blob':
            raise SystemExit('Unexpected Git object for ' + name)
        if token.search(batch.stdout.read(int(size))):
            raise SystemExit('Potential token detected in history: ' + name)
        if batch.stdout.read(1) != b'\n':
            raise SystemExit('Incomplete Git object for ' + name)
    batch.stdin.close()
    if batch.wait():
        raise SystemExit('Git object scan failed')
for name in files:
    if token.search((root/name).read_bytes()):
        raise SystemExit('Potential token detected: ' + name)

bundle=out/'repository.bundle'
git('bundle','create',str(bundle),branch,'HEAD')
git('bundle','verify',str(bundle))
print(f'Checked {len(commits)} commits on {branch} and {len(blobs)} file versions.')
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

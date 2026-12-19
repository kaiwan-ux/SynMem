import argparse,hashlib,json,zipfile
from pathlib import Path
from audit import audit
from core import ROOT
ap=argparse.ArgumentParser();ap.add_argument('runs',nargs='+');ap.add_argument('--output',default='e06_review.zip');a=ap.parse_args()
out=Path(a.output)
if out.exists():raise SystemExit('Output exists; choose a new name')
runs=[Path(r).resolve() for r in a.runs]
assert len({p.name for p in runs})==len(runs),'Run folders must have distinct basenames'
for p in runs:audit(p)
files=[]
for p in ROOT.rglob('*'):
    if p.is_file() and '__pycache__' not in p.parts and (p.relative_to(ROOT).parts[0] in ('engine_source','configs','tests') or p.parent==ROOT and p.suffix in ('.py','.md','.txt')):
        files.append((p,'experiment/'+p.relative_to(ROOT).as_posix()))
for r in runs:
    for p in r.iterdir():
        if p.is_file() and p.suffix in ('.json','.jsonl','.csv','.md','.pdf','.png'):
            files.append((p,'runs/'+r.name+'/'+p.name))
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
    sums={}
    for p,n in files:z.write(p,n);sums[n]=hashlib.sha256(p.read_bytes()).hexdigest()
    z.writestr('SHA256SUMS.json',json.dumps(sums,indent=2))
print('Created',out)

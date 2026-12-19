import argparse,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('run_dirs',nargs='+',type=Path);p.add_argument('--out',default='e04_review.zip');a=p.parse_args()
root=Path(__file__).resolve().parent
with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for d in a.run_dirs:
        if not (d/'analysis_report.md').is_file():raise SystemExit(f'Analyze {d} first.')
        for f in sorted(d.rglob('*')):
            if f.is_file():z.write(f,Path(d.name)/f.relative_to(d))
    for f in ('run.py','analyze.py','workload.py','README.md','requirements-plot.txt','pack_review.py'):
        z.write(root/f,f)
    for f in sorted((root/'configs').glob('*.json')):z.write(f,f.relative_to(root))
print(a.out)

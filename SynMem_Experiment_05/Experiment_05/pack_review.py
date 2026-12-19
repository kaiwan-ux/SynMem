import argparse,zipfile,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('run_dirs',nargs='+',type=Path);p.add_argument('--dataset',type=Path,required=True);p.add_argument('--out',default='e05_review.zip');a=p.parse_args()
root=Path(__file__).resolve().parent
for d in a.run_dirs:
    if not (d/'analysis_report.md').is_file():raise SystemExit(f'Analyze {d} first')
    if json.loads((d/'run_metadata.json').read_text())['frozen']['mock']:raise SystemExit('Mock outputs are not research results')
with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for d in a.run_dirs:
        for f in sorted(d.rglob('*')):
            if f.is_file():z.write(f,Path(d.name)/f.relative_to(d))
    for f in ('tasks.jsonl','dataset_metadata.json'):z.write(a.dataset/f,Path('dataset')/f)
    for f in ('run.py','prepare_benchmark.py','analyze.py','workload.py','README.md','pack_review.py'):
        z.write(root/f,f)
print(a.out)

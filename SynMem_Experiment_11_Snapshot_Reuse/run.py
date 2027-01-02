import argparse,json,itertools,platform,sys,time,hashlib,pathlib,os
from core import trial
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['smoke','pilot','full','large'],default='smoke');p.add_argument('--out',default='results');p.add_argument('--resume',action='store_true');a=p.parse_args()
config=json.loads(pathlib.Path('configs/'+a.mode+'.json').read_text())
out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True)
sources={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(pathlib.Path('.').glob('*.py'))}
metadata=dict(config=config,source_sha256=sources,python=sys.version,platform=platform.platform(),mode=a.mode,clock='perf_counter_ns',network='modeled; no physical network')
meta=out/'metadata.json';raw=out/'trials.jsonl'
if a.resume:
    assert json.loads(meta.read_text())==metadata,'Resume metadata mismatch'
else:
    assert not meta.exists() and not raw.exists(),'Choose a fresh output directory or --resume'
    meta.write_text(json.dumps(metadata,indent=2))
keys=['seed','n','q','profile','method','pattern','available']
done=set()
if raw.exists():
    for line in raw.read_text().splitlines():
        r=json.loads(line);done.add(tuple(r[k] for k in keys))
grid=list(itertools.product(config['seeds'],config['sizes'],config['queries'],config['profiles'],config['methods'],config['patterns'],[True]))
grid+=list(itertools.product(config['seeds'],[config['sizes'][0]],[10],['missing_override'],config['methods'],['diverse'],[False]))
start=time.monotonic()
with raw.open('a') as f:
    for i,args in enumerate(grid):
        if args in done: continue
        row=trial(*args);f.write(json.dumps(row,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
        if i%10==0: print(f'{i+1}/{len(grid)} trials; {time.monotonic()-start:.1f}s',flush=True)
print('Completed. Run: python analyze.py --out '+a.out)

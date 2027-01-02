import argparse,pathlib,json,csv,statistics,zipfile,random
p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();out=pathlib.Path(a.out)
meta=json.loads((out/'metadata.json').read_text());rows=[json.loads(s) for s in (out/'trials.jsonl').read_text().splitlines()]
keys=['seed','n','q','profile','method','pattern','available'];assert len({tuple(r[k] for k in keys) for r in rows})==len(rows)
# Independent answer audit: compute highest priority from regenerated authoritative records.
from core import make
for r in rows:
 authority,_,queries=make(r['seed'],r['n'],r['profile'])
 if r['pattern']=='repeated': queries=[queries[0]]*1000
 expected=[];memo={}
 for s,t in queries[:r['q']]:
  if (s,t) not in memo:
   options=[(v['priority'],k,v) for k,v in authority.items() if v['subject'] in (s,'*') and v['stage'] in (t,'*')]
   _,k,v=max(options);memo[s,t]=[k,v]
  expected.append(memo[s,t])
 assert r['expected']==expected
 c=sum(x is not None and x==y for x,y in zip(r['answers'],expected));f=sum(x is None for x in r['answers'])
 assert (r['correct'],r['wrong'],r['refused'])==(c,r['q']-c-f,f)
 if r['method']!='selected': assert r['wrong']==0
 if not r['available']: assert f==r['q']
expected_trials=len(meta['config']['seeds'])*len(meta['config']['sizes'])*len(meta['config']['queries'])*len(meta['config']['profiles'])*len(meta['config']['methods'])*len(meta['config']['patterns'])+len(meta['config']['seeds'])*len(meta['config']['methods'])
audit=dict(passed=True,complete=len(rows)==expected_trials,trials=len(rows),expected_trials=expected_trials)
(out/'audit.json').write_text(json.dumps(audit,indent=2))
flat=[]
for r in rows:
 for rtt in meta['config']['rtt_ms']:
  d={k:v for k,v in r.items() if k not in ('answers','expected')};d.update(rtt_ms=rtt,warm_ms_per_query=(r['local_ns']/1e6+r['calls']*rtt)/r['q'],cold_ms_per_query=(r['local_ns']/1e6+r['client_preprocessing_ns']/1e6+(r['calls']+int(r['method']!='direct'))*rtt)/r['q'],warm_bytes_per_query=r['bytes']/r['q'],cold_bytes_per_query=(r['bytes']+r['cold_bytes'])/r['q']);flat.append(d)
with (out/'metrics.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
# Paired seed-level bootstrap of relative latency; never treat query repeats as independent seeds.
lookup={(r['seed'],r['n'],r['q'],r['profile'],r['pattern'],r['available'],r['rtt_ms'],r['method']):r for r in flat}
summary=[]
for n,q,profile,pattern,rtt,method in sorted({(r['n'],r['q'],r['profile'],r['pattern'],r['rtt_ms'],r['method']) for r in flat if r['available']}):
 matched=[(r,lookup[r['seed'],n,q,profile,pattern,True,rtt,'direct']) for r in flat if (r['n'],r['q'],r['profile'],r['pattern'],r['rtt_ms'],r['method'],r['available'])==(n,q,profile,pattern,rtt,method,True)]
 vals=[100*(1-x['warm_ms_per_query']/y['warm_ms_per_query']) for x,y in matched]
 rng=random.Random(73);boot=sorted(statistics.mean(rng.choices(vals,k=len(vals))) for _ in range(2000))
 summary.append(dict(n=n,q=q,profile=profile,pattern=pattern,rtt_ms=rtt,method=method,seeds=len(vals),warm_latency_saving_pct=statistics.mean(vals),ci_low=boot[49],ci_high=boot[1949],warm_bytes=statistics.mean(x['warm_bytes_per_query'] for x,y in matched),cold_bytes=statistics.mean(x['cold_bytes_per_query'] for x,y in matched),wrong=sum(x['wrong'] for x,y in matched)))
with (out/'summary.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
# First observed joint win, with initial cache transfer either excluded or included.
crossovers=[]
for n,profile,pattern,rtt,method in sorted({(r['n'],r['profile'],r['pattern'],r['rtt_ms'],r['method']) for r in flat if r['available'] and r['method']!='direct'}):
 for cost in ['warm','cold']:
  wins=[]
  for q in sorted({r['q'] for r in flat}):
   pairs=[(r,lookup[r['seed'],n,q,profile,pattern,True,rtt,'direct']) for r in flat if (r['n'],r['q'],r['profile'],r['pattern'],r['rtt_ms'],r['method'],r['available'])==(n,q,profile,pattern,rtt,method,True)]
   if not pairs: continue
   latency=statistics.mean(x[cost+'_ms_per_query'] for x,y in pairs)
   direct_latency=statistics.mean(y[cost+'_ms_per_query'] for x,y in pairs)
   traffic=statistics.mean(x[cost+'_bytes_per_query'] for x,y in pairs)
   direct_traffic=statistics.mean(y[cost+'_bytes_per_query'] for x,y in pairs)
   if all(x['wrong']==0 and x['correct']==y['correct'] and x['refused']==y['refused'] for x,y in pairs) and latency<=.95*direct_latency and traffic<=.95*direct_traffic: wins.append(q)
  crossovers.append(dict(n=n,profile=profile,pattern=pattern,rtt_ms=rtt,method=method,cost=cost,first_observed_joint_win=min(wins) if wins else 'none_tested'))
with (out/'break_even.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(crossovers[0]));w.writeheader();w.writerows(crossovers)
(out/'REPORT.md').write_text('# E11 results\n\n'+json.dumps(audit)+'\n\nSee metrics.csv for absolute costs and summary.csv for matched comparisons. Positive savings favor the named method. Intervals resample seeds, not queries. Smoke/pilot are debugging only. Inspect correctness, cold costs and scope requirements before making a performance claim. No measured physical-network or production claim is supported.\n')
with zipfile.ZipFile(str(out)+'_review.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in out.rglob('*'):
  if f.is_file(): z.write(f,out.name+'/'+str(f.relative_to(out)))
 for f in pathlib.Path('.').rglob('*.py'):
  if out not in f.parents: z.write(f,'runner/'+str(f))
 for f in pathlib.Path('configs').glob('*.json'):z.write(f,'runner/'+str(f))
print(audit);print(str(out)+'_review.zip')

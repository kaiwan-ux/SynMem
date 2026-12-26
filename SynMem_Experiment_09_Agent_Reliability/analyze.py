"""Independent validation and matched summaries. Does not execute any models."""
import argparse,csv,json,statistics as st,math,zipfile,random
from pathlib import Path
from collections import Counter,defaultdict
from workload import scenarios,FAULTS,METHODS
def quantile(v,q):
    a=sorted(v);return a[max(0,math.ceil(q*len(a))-1)] if a else None
def savecsv(path,rows):
    if rows:
        with path.open('w',newline='',encoding='utf8') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def summarize(rows):
    return dict(n=len(rows),exact_states=sum(r['exact_state'] for r in rows),wrong_states=sum(r['wrong_state'] for r in rows),
      success=sum(r['task_success'] for r in rows),executed=sum(r['executed'] for r in rows),
      wrong_actions=sum(r['wrong_action'] for r in rows),memory_refusals=sum(r['memory_refused'] for r in rows),
      model_no_call=sum(r['model_no_call'] for r in rows),invalid_or_truncated=sum(r['invalid_or_truncated'] for r in rows),
      retrieval_has_target=sum(r['retrieval_has_target'] for r in rows),
      median_bytes=st.median(r['recovery_bytes'] for r in rows),median_rounds=st.median(r['rounds'] for r in rows),
      median_recovery_ms=st.median(r['recovery_ms'] for r in rows),p95_recovery_ms=quantile([r['recovery_ms'] for r in rows],.95),
      median_total_ms=st.median(r['total_ms'] for r in rows),p95_total_ms=quantile([r['total_ms'] for r in rows],.95),
      median_api_ms=st.median(r['api_ms'] for r in rows),median_persist_ms=st.median(r['persist_ms'] for r in rows),
      median_retrieval_ms=st.median(r['retrieval_ms'] for r in rows))
def analyze(out):
    meta=json.loads((out/'metadata.json').read_text());i=meta['identity']
    rows=[json.loads(x) for x in (out/'trials.jsonl').read_text().splitlines()]
    index={(r['scenario'],r['fault'],r['method']):r for r in rows}
    assert len(index)==len(rows)
    expected={(s['id'],f,m) for s in i['scenarios'] for f in i['faults'] for m in i['methods']}
    assert set(index)<=expected
    assert i['scenarios']==list(scenarios(24 if i['mode']=='full' else 4))
    if meta['status']=='COMPLETE':assert set(index)==expected
    for r in rows:
        actions=r['actions'];assert r['task_success']==(actions==[r['expected']])
        assert r['wrong_action']==(bool(actions) and not r['task_success'])
        assert r['memory_refused']==(not r['released'])
        assert r['exact_state']==(r['released'] and r['release_hash']==r['target_hash'])
        assert not(r['memory_refused'] and actions)
        assert r['recovery_bytes']==sum(x['bytes'] for x in r['ops'])
        if r['method']!='unchecked':assert not r['wrong_state']
    for s,f,_ in sorted(index):
        group=[index[(s,f,m)] for m in i['methods'] if (s,f,m) in index]
        assert len({r['target_hash'] for r in group})==len({r['observed_hash'] for r in group})==1
    overall=[];strata=[];paired=[]
    for m in i['methods']:
        g=[r for r in rows if r['method']==m]
        if not g:continue
        overall.append(dict(method=m,**summarize(g)))
        for f in i['faults']:
            q=[r for r in g if r['fault']==f]
            if q:strata.append(dict(method=m,fault=f,**summarize(q)))
    # Pair relative to unchecked on the same scenario/fault. Count observed wrong actions
    # withheld or corrected, without assuming what the model would have done after refusal.
    for m in i['methods'][1:]:
        for f in ['ALL']+i['faults']:
            pairs=[(r,index[(r['scenario'],r['fault'],'unchecked')]) for r in rows
                   if r['method']==m and (f=='ALL' or r['fault']==f) and (r['scenario'],r['fault'],'unchecked') in index]
            if not pairs:continue
            # Resample whole scenarios, preserving all faults nested within each one.
            by=defaultdict(list)
            for a,b in pairs:by[a['scenario']].append(int(a['task_success'])-int(b['task_success']))
            ids=sorted(by);rng=random.Random(91029)
            boot=[]
            for _ in range(2000):
                sample=[v for _ in ids for v in by[rng.choice(ids)]]
                boot.append(100*st.mean(sample))
            paired.append(dict(method=m,fault=f,n=len(pairs),scenario_clusters=len(ids),
                success_delta_ci_low=quantile(boot,.025),success_delta_ci_high=quantile(boot,.975),
                unchecked_wrong_checked_refused=sum(b['wrong_action'] and a['memory_refused'] for a,b in pairs),
                unchecked_wrong_checked_success=sum(b['wrong_action'] and a['task_success'] for a,b in pairs),
                unchecked_success_checked_wrong=sum(b['task_success'] and a['wrong_action'] for a,b in pairs),
                success_delta_pp=100*sum(int(a['task_success'])-int(b['task_success']) for a,b in pairs)/len(pairs),
                wrong_action_delta_pp=100*sum(int(a['wrong_action'])-int(b['wrong_action']) for a,b in pairs)/len(pairs)))
    savecsv(out/'overall.csv',overall);savecsv(out/'by_fault.csv',strata);savecsv(out/'paired.csv',paired)
    stratified=[]
    for m in i['methods']:
        for size in sorted({r['records'] for r in rows}):
            for delay in sorted({r['rtt_ms'] for r in rows}):
                q=[r for r in rows if r['method']==m and r['records']==size and r['rtt_ms']==delay]
                if q:stratified.append(dict(method=m,records=size,rtt_ms=delay,**summarize(q)))
    savecsv(out/'by_size_rtt.csv',stratified)
    # Direct deferred comparisons on both-successful pairs; refuses cannot create wins.
    compare=[]
    for m in ['checked_full','checked_rateless']:
        pairs=[(r,index[(r['scenario'],r['fault'],m)]) for r in rows if r['method']=='synmem_deferred' and (r['scenario'],r['fault'],m) in index]
        for f in ['ALL']+i['faults']:
            pts=[(a,b) for a,b in pairs if (f=='ALL' or a['fault']==f) and a['task_success'] and b['task_success']]
            if not pts:continue
            compare.append(dict(baseline=m,fault=f,both_success=len(pts),
                median_byte_reduction_pct=st.median(100*(1-a['recovery_bytes']/b['recovery_bytes']) for a,b in pts if b['recovery_bytes']),
                median_recovery_time_reduction_pct=st.median(100*(1-a['recovery_ms']/b['recovery_ms']) for a,b in pts),
                median_total_time_reduction_pct=st.median(100*(1-a['total_ms']/b['total_ms']) for a,b in pts)))
    savecsv(out/'checked_paired.csv',compare)
    if (out/'commitment.json').exists():
        c=json.loads((out/'commitment.json').read_text());savecsv(out/'commitment_trials.csv',c['rows'])
        assert c['compact_accepts_collision'] and c['strong_detects_collision']
    print(f'{meta["status"]}: {len(rows)}/{len(expected)}; mode={i["mode"]}')
    for r in overall:print(r['method'],f'{r["success"]}/{r["n"]} task successes, {r["wrong_actions"]} wrong actions, {r["memory_refusals"]} integrity refusals')
    return meta
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--pack',action='store_true');a=p.parse_args();out=Path(a.out)
    meta=analyze(out)
    if a.pack:
        dest=out.parent/('e9_agent_'+out.name+'_'+meta['status'].lower()+'.zip')
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.glob('*')):
                if p.is_file():z.write(p,'results/'+p.name)
        print('Return this archive:',dest)
if __name__=='__main__':main()

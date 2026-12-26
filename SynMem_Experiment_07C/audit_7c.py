"""Audit matched coverage, hashes, expected outcomes and bound; summarize paired costs."""
import argparse,csv,json,statistics as st
from collections import Counter,defaultdict
from pathlib import Path
from run_7c import METHODS,make_cases,case_id,order_for,file_hashes
from e06_runner_reference import target_values,body_digest
from workloads_7c import damage
from deferred_policy import count_sketch,encode_sketch,estimate,request_estimate
from core import DurableStore
def check(cond,msg):
    if not cond:raise RuntimeError(msg)
def audit(root):
    root=Path(root);meta=json.loads((root/'run_metadata.json').read_text())
    check(meta['status']=='COMPLETE' and meta['provenance']['mode']=='official_upstream_go','not complete real codec run')
    check(meta['provenance']['harness_sha256']==file_hashes(),'source mismatch')
    check(meta['provenance']['upstream_tests']==meta['provenance']['bridge_selftest']=='PASS','missing conformance')
    if meta['scope']!='SMOKE ONLY; not evaluation':
        check(meta['config']==json.loads((Path(__file__).resolve().parent/'study_config_7c.json').read_text()),'config mismatch')
    rows=[json.loads(x) for x in (root/'raw_trials.jsonl').read_text().splitlines()]
    with (root/'raw_trials.csv').open(newline='',encoding='utf8') as f:csvrows=list(csv.DictReader(f))
    check(len(csvrows)==len(rows) and all(all(c[k]==('' if r.get(k) is None else str(r[k])) for k in c) for c,r in zip(csvrows,rows)),'CSV/JSONL mismatch')
    cases={case_id(c):c for c in make_cases(meta['config'])}
    by=defaultdict(dict)
    for r in rows:
        check(r['case_id'] in cases and r['method'] in METHODS and r['method'] not in by[r['case_id']],'unexpected/duplicate row')
        by[r['case_id']][r['method']]=r
    check(set(by)==set(cases) and len(rows)==meta['planned_rows']==meta['completed_rows']==len(cases)*len(METHODS),'missing run')
    targets={}
    for cid,c in cases.items():
        n,p,f,d,rtt,bw,blocked,seed,group=c
        if (n,p) not in targets:targets[n,p]=target_values(n,p)[1]
        target=targets[n,p];obs,actual,missing,extra=damage(target,d,f,seed)
        th=body_digest(target);oh=body_digest(obs)
        g=by[cid];check(set(g)==set(METHODS),'missing arm')
        for order,m in enumerate(order_for(c)):
            r=g[m]
            check((r['records'],r['payload_bytes'],r['fault'],r['difference'],r['rtt_ms'],r['bandwidth_mbps'],r['blocked'],r['seed'],r['group'])==c,'case mismatch')
            check((r['order'],r['missing'],r['extra'],r['target_body_sha256'],r['observed_body_sha256'])==(order,missing,extra,th,oh),'target/fault mismatch')
            expect='refused' if blocked and missing else 'exact'
            check(r['outcome']==r['expected']==expect and r['returned_body_sha256']==(th if expect=='exact' else None),'bad release')
            check(r['bytes']==r['tx']+r['rx'] and r['ms']>0 and r['rounds']>=1,'bad counter')
            if m in ('official_budget','cap_only','air_7b'):
                cap=2*r['manifest_quote'] if m in ('cap_only','air_7b') else r['manifest_quote']//2
                check(r['cap']==cap and r['discovery_bytes']<=cap+r['manifest_quote']*r['manifest_used'],'budget violation')
            if m in ('deferred_gap','deferred_full','synmem_7c'):
                width={'deferred_gap':0,'deferred_full':128,'synmem_7c':32}[m]
                check(r['cap']==2*r['manifest_quote'] and r['prefix_discovery_bytes']<=r['cap'],'prefix cap violation')
                check(r['discovery_bytes']==r['prefix_discovery_bytes']+r['manifest_bytes'] and r['discovery_bytes']<=r['bytes'] and r['manifest_bytes']<=r['manifest_quote']+2048,'discovery accounting')
                check(bool(r['manifest_bytes'])==r['manifest_used'],'manifest count mismatch')
                base={k for k,b in obs.items() if DurableStore.valid(k,b)}
                gap=abs(len(target)-len(base));check(gap==r['count_gap'],'gap mismatch')
                sent=False;d_est=gap;offset=r['initial_prefix'];trace=r['deferred_trace']
                for j,t in enumerate(trace):
                    check(t['offset']==offset and offset>0 and t['bytes']>0,'offset/counter mismatch')
                    expected_send=request_estimate(gap,offset,sent,width)
                    check(bool(t['sketch_bytes'])==expected_send,'selective activation mismatch')
                    if expected_send:
                        encoded=encode_sketch(base,width)
                        check(t['sketch_bytes']==len(encoded),'sketch byte mismatch')
                        d_est=estimate(count_sketch(target,width),encoded,gap,len(target)+len(base));sent=True
                    check(t['estimate']==d_est,'estimate mismatch')
                    if t['route']=='prefix':
                        check(t['symbols']>0,'empty extension');offset+=t['symbols']
                    else:
                        check(t['route']=='manifest' and j==len(trace)-1 and t['symbols']==0 and t['bytes']==r['manifest_bytes'],'invalid manifest trace')
                check(offset==r['symbol_count'] and offset<=8192,'symbol count mismatch')
                check(r['prefix_discovery_bytes']==r['initial_discovery_bytes']+sum(t['bytes'] for t in trace if t['route']=='prefix'),'prefix trace accounting')
                check(r['prefix_rpcs']==int(r['initial_prefix']>0)+sum(t['route']=='prefix' for t in trace),'prefix count mismatch')
                check(r['estimate_sent']==sent and r['estimator_bytes']==sum(t['sketch_bytes'] for t in trace),'estimator accounting')
                check(r['decode_failures']>=len(trace) and (not trace or r['decode_failures']>0),'estimate not triggered by failure')
                if trace:check(r['estimate']==d_est,'final estimate mismatch')

    primary=[by[k] for k,c in cases.items() if c[-1]=='primary']
    def compare(groups,m,b):
        x=[g[m]['bytes']/g[b]['bytes'] for g in groups];y=[g[m]['ms']/g[b]['ms'] for g in groups]
        return dict(n=len(x),median_byte_reduction_pct=100*(1-st.median(x)),median_latency_reduction_pct=100*(1-st.median(y)),
                    both_at_least_5pct=sum(a<=.95 and b<=.95 for a,b in zip(x,y)),latency_at_least_5pct=sum(b<=.95 for b in y),
                    byte_regressions_over_10pct=sum(a>1.10 for a in x),latency_regressions_over_10pct=sum(b>1.10 for b in y))
    result=dict(audit='PASS',scope=meta['scope'],rows=len(rows),cases=len(cases),primary=len(primary),outcomes=dict(Counter(r['outcome'] for r in rows)),methods={})
    for m in METHODS:
        result['methods'][m]=dict(outcomes=dict(Counter(r['outcome'] for r in rows if r['method']==m)),
          paths=dict(Counter(r['path'] for r in rows if r['method']==m)),
          versus={b:compare(primary,m,b) for b in ('official_batched','official_budget','e06_hybrid','manifest','cap_only','air_7b','deferred_gap','deferred_full')})
    a=result['methods']['synmem_7c']['versus']['official_batched']
    union=sum(g['synmem_7c']['bytes']/g['official_batched']['bytes']>1.10 or g['synmem_7c']['ms']/g['official_batched']['ms']>1.10 for g in primary)
    criteria=dict(latency=a['median_latency_reduction_pct']>=5,bytes=a['median_byte_reduction_pct']>=0,joint=a['both_at_least_5pct']>=.25*len(primary),regressions=union<=.25*len(primary))
    result['feasibility_screen']=dict(criteria=criteria,union_regressions_over_10pct=union,pass_all=all(criteria.values()) if meta['scope']!='SMOKE ONLY; not evaluation' else None)
    subsets={'stale_mixed':[g for g in primary if g['synmem_7c']['fault'] in ('stale','mixed')],
             'deletion':[g for g in primary if g['synmem_7c']['fault']=='delete']}
    result['subsets']={}
    for key,gs in subsets.items():
        result['subsets'][key]={m:compare(gs,m,'official_batched') for m in METHODS}
    sub=subsets['stale_mixed'];delete=subsets['deletion']
    st_m=result['subsets']['stale_mixed']['synmem_7c'];de_m=result['subsets']['deletion']['synmem_7c']
    def unions(gs):
        return sum(g['synmem_7c']['bytes']/g['official_batched']['bytes']>1.10 or g['synmem_7c']['ms']/g['official_batched']['ms']>1.10 for g in gs)
    sc=dict(stale_mixed_latency=st_m['median_latency_reduction_pct']>=10,stale_mixed_bytes=st_m['median_byte_reduction_pct']>=0,
            stale_mixed_joint=st_m['both_at_least_5pct']>=.25*len(sub),stale_mixed_regressions=unions(sub)<=.25*len(sub),
            deletion_latency=de_m['median_latency_reduction_pct']>=-5,deletion_bytes=de_m['median_byte_reduction_pct']>=-2,
            deletion_regressions=unions(delete)<=.25*len(delete))
    result['specialized_screen']=dict(criteria=sc,stale_mixed_union=unions(sub),deletion_union=unions(delete),pass_all=all(sc.values()) if meta['scope']!='SMOKE ONLY; not evaluation' else None)
    result['activation']={m:dict(cases=len(primary),activated=sum(g[m]['estimate_sent'] for g in primary),
                          sketch_bytes=sum(g[m]['estimator_bytes'] for g in primary)) for m in ('deferred_gap','deferred_full','synmem_7c')}
    with (root/'controller_trace.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f);w.writerow(['case_id','method','fault','records','difference','gap','initial_prefix','estimator_bytes','estimate','prefix_rpcs','rounds','path','prefix_discovery_bytes','manifest_bytes','bytes','ms'])
        for g in primary:
            for m in ('deferred_gap','deferred_full','synmem_7c'):
                r=g[m];w.writerow([r[k] for k in ('case_id','method','fault','records','difference','count_gap','initial_prefix','estimator_bytes','estimate','prefix_rpcs','rounds','path','prefix_discovery_bytes','manifest_bytes','bytes','ms')])
    (root/'audit.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    strata=defaultdict(list)
    for g in primary:
        r=g['synmem_7c'];strata[(r['records'],r['fault'],r['difference'],r['rtt_ms'],r['bandwidth_mbps'])].append(g)
    with (root/'strata.csv').open('w',newline='',encoding='utf8') as f:
        fields=['records','fault','difference','rtt_ms','bandwidth_mbps','method','n','median_byte_reduction_pct','median_latency_reduction_pct','both_at_least_5pct','latency_at_least_5pct','byte_regressions_over_10pct','latency_regressions_over_10pct']
        w=csv.DictWriter(f,fields);w.writeheader()
        for key,groups in sorted(strata.items()):
            for m in METHODS:w.writerow(dict(zip(fields[:5],key),method=m,**compare(groups,m,'official_batched')))
    with (root/'matched_pairs.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f);w.writerow(['case_id','method','baseline','byte_ratio_candidate_over_baseline','latency_ratio_candidate_over_baseline'])
        for g in primary:
            for m in METHODS:
                for b in ('official_batched','official_budget','e06_hybrid','manifest','cap_only','air_7b','deferred_gap','deferred_full'):
                    w.writerow([g[m]['case_id'],m,b,g[m]['bytes']/g[b]['bytes'],g[m]['ms']/g[b]['ms']])
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');print(json.dumps(audit(p.parse_args().root),indent=2))

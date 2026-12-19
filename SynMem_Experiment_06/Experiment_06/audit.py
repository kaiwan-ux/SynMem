"""Structural, provenance and deterministic matched-input checks; not an independent measurement of timing."""
import argparse, collections, json, math, random
from pathlib import Path
from core import ROOT,EXPECTED,METHODS,LADDER,digest
from run import config_cases,case_id,target_values,damage,body_digest,sha

def audit(out):
    out=Path(out);meta=json.loads((out/'run_metadata.json').read_text())
    assert meta['source_sha256']==EXPECTED and meta['methods']==list(METHODS)
    for file,h in meta['harness_sha256'].items(): assert sha(ROOT/file)==h,file
    cases=config_cases(meta['config']);expected={case_id(c):c for c in cases}
    rows=[json.loads(l) for l in (out/'raw_trials.jsonl').read_text().splitlines()]
    assert meta['status']=='COMPLETE' and len(rows)==meta['planned_rows']==len(cases)*len(METHODS)==meta['completed_rows']
    grp=collections.defaultdict(list)
    for r in rows: grp[r['case_id']].append(r)
    assert set(grp)==set(expected)
    current=None; target=None
    for cid,case in expected.items():
        n,p,d,rtt,fault,blocked,seed=case
        if current!=(n,p): _,target=target_values(n,p);current=(n,p)
        observed,actual,missing,extra=damage(target,d,fault,seed)
        th=body_digest(target);oh=body_digest(observed);td=digest(target).hex();od=digest(observed).hex()
        group=grp[cid];assert sorted(r['method'] for r in group)==sorted(METHODS)
        order=list(METHODS);random.Random(int(cid,16)).shuffle(order)
        for r in group:
            assert (r['records'],r['payload_bytes'],r['difference'],r['rtt_ms'],r['fault'],r['payload_blocked'],r['seed'])==case
            assert r['missing']==missing and r['extra']==extra
            assert r['target_body_sha256']==th and r['observed_body_sha256']==oh and r['target_digest']==td and r['observed_digest']==od
            assert r['order']==order.index(r['method']) and r['total_bytes']==r['tx_bytes']+r['rx_bytes']
            assert r['rounds']>=1 and r['tx_bytes']>0 and r['rx_bytes']>0 and math.isfinite(r['ms']) and r['ms']>=0
            assert r['outcome'] in ('exact','refused','wrong_release')
            assert r['outcome']!='wrong_release',r
            if r['outcome']=='exact': assert r['returned_body_sha256']==th and r['returned_digest']==td
            else: assert r['returned_body_sha256'] is None and r['returned_digest'] is None and r['reason']
            assert all(m in LADDER for m in r['attempted_cells'])
            if not blocked: assert r['outcome']=='exact',r
            if r['method'] in ('fixed_native','fixed_batch'): assert r['attempted_cells'] in ([],[58])
            if r['method'] in ('manifest_batch','verified_full'): assert not r['attempted_cells']
    errors=out/'execution_errors.jsonl'
    report={'status':'PASS','cases':len(cases),'rows':len(rows),'outcomes':dict(collections.Counter(r['outcome'] for r in rows)),
            'execution_error_events':len(errors.read_text().splitlines()) if errors.exists() else 0,
            'scope':'deterministic input and row/provenance checks; not independent replay of socket timing or returned bodies'}
    (out/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    return rows,meta
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out');audit(ap.parse_args().out)

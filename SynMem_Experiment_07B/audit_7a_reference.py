"""Official-pilot-only independent checks and paired metrics."""
import argparse,json,statistics
from collections import defaultdict
from pathlib import Path
from run_7a_reference import METHODS,make_cases
def audit(root):
    root=Path(root);metadata=json.loads((root/'run_metadata.json').read_text())
    if metadata['status']!='COMPLETE' or metadata['provenance']['mode']!='official_upstream_go':raise RuntimeError('not complete official run')
    if metadata['provenance']['upstream_tests']!='PASS' or metadata['provenance']['bridge_selftest']!='PASS':raise RuntimeError('official validation missing')
    rows=[json.loads(x) for x in (root/'raw_trials.jsonl').read_text().splitlines()]
    by=defaultdict(dict)
    for r in rows:
        assert r['method'] in METHODS and r['method'] not in by[r['case_id']]
        by[r['case_id']][r['method']]=r
        expected='refused' if r['blocked'] and r['missing'] else 'exact'
        assert r['outcome']==expected and r['expected']==expected
        assert r['returned_body_sha256']==(r['target_body_sha256'] if expected=='exact' else None)
        if r['method']=='official_budget':
            assert r['cap']==r['manifest_quote']//2
            assert r['discovery_bytes']<=r['cap']+r['manifest_quote']*r['manifest_used']
    assert len(rows)==metadata['planned_rows']==metadata['completed_rows']
    assert len(by)==metadata['cases']==len(make_cases(metadata['config']))
    for g in by.values():
        assert set(g)==set(METHODS)
        assert len({(r['records'],r['payload_bytes'],r['fault'],r['difference'],r['rtt_ms'],r['blocked'],r['seed'],r['target_body_sha256']) for r in g.values()})==1
    s={'audit':'PASS','scope':'integration pilot only; matched batched protocol (not continuous-stream SOTA benchmark)','rows':len(rows),'cases':len(by),'exact':sum(r['outcome']=='exact' for r in rows),'refusals':sum(r['outcome']=='refused' for r in rows),'wrong':0,'budget_violations':0,'methods':{}}
    for m in METHODS:
        rs=[g[m] for g in by.values()]
        ps=[g for g in by.values() if g[m]['difference']>0 and not g[m]['blocked']]
        s['methods'][m]={'exact':sum(r['outcome']=='exact' for r in rs),'refused':sum(r['outcome']=='refused' for r in rs),'wrong':0,'median_bytes':statistics.median(r['bytes'] for r in rs),'median_ms':statistics.median(r['ms'] for r in rs),'comparisons':{}}
        for base in ('e06_hybrid','official_batched'):
            pairs=[(g[base],g[m]) for g in ps]
            s['methods'][m]['comparisons'][base]={'matched_damaged_unblocked':len(pairs),'median_paired_byte_ratio':statistics.median(a['bytes']/b['bytes'] for a,b in pairs),'median_paired_speed_ratio':statistics.median(a['ms']/b['ms'] for a,b in pairs),'both_improved':sum(a['bytes']>b['bytes'] and a['ms']>b['ms'] for a,b in pairs)}
    (root/'audit.json').write_text(json.dumps(s,indent=2))
    return s
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');print(json.dumps(audit(p.parse_args().root),indent=2))

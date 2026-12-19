"""Check completed E02 outputs without changing measured data."""
import csv, hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from workload import cases
from native import METHODS

def audit(folder):
    def read(name):
        with (folder / (name+'.csv')).open(newline='') as f:
            return list(csv.DictReader(f))
    md=json.loads((folder/'run_metadata.json').read_text())
    assert md['status']=='COMPLETE' and not md['source_differences_from_e01']
    for file,sha in md['source_sha256'].items():
        assert hashlib.sha256((Path('../..')/file).read_bytes()).hexdigest()==sha
    cfg=md['config']
    expected={(n,p,d,f,s,i,m) for n,p,d,f,s in cases(cfg)
              for i in range(cfg['repeats']) for m in METHODS}
    setup=read('setup_metrics')
    assert all('SEARCH' in r['manifest_query_plan'] for r in setup)
    assert {(int(r['records']),int(r['payload_bytes'])) for r in setup}=={k[:2] for k in expected}
    rows=read('raw_trials')
    assert len(rows)==md['planned_rows']==len(expected)
    groups=defaultdict(dict)
    fall=Counter()
    for r in rows:
        n,p,d,i=map(int,(r['records'],r['payload_bytes'],r['difference'],r['seed']))
        f,s,m=r['fault'],r['sweeps'],r['method']
        expected.remove((n,p,d,f,s,i,m))
        assert r['outcome']=='correct_release' and not r['error']
        assert bool(r['python_peak_bytes'])==(md['memory_enabled'] and i==0)
        assert int(r['sql_logical_bytes'])==sum(int(r[k+'_bytes']) for k in ('body','identifier','sketch','certificate','other'))
        assert int(r['sql_logical_bytes'])==sum(int(r[k+'_bytes']) for k in ('sql_text','sql_blob','sql_scalar_decimal'))
        missing={'extra':0,'stale':d//2,'mixed':(d+1)//2}.get(f,d)
        fallback=r['fallback']=='True'
        assert fallback==((m=='synmem' and r['decode_success']=='False') or (m=='verified_full' and d>0))
        q={'SELECT epoch,side,cert FROM meta WHERE id=1':1}
        count=1
        if fallback:
            q['SELECT slot,key,body FROM ledger ORDER BY seq']=1
            count+=n
        elif m=='verified_index':
            q['SELECT key,body FROM current']=1
            count+=n
        elif m=='manifest_fetch':
            q={'SELECT epoch,cert FROM meta WHERE id=1':1,'SELECT key FROM current':1}
            count+=n+missing
            if missing:q['SELECT body FROM current WHERE key=?']=missing
        elif m=='synmem' and missing:
            q['SELECT body FROM ledger WHERE key=? LIMIT 1']=missing
            count+=missing
        assert q==json.loads(r['query_counts_json']) and count==int(r['sql_rows']) and sum(q.values())==int(r['sql_queries']),r
        if m=='synmem' and fallback:fall[d]+=1
        groups[n,p,d,f,s,m][i]=(float(r['latency_ms']),int(r['sql_logical_bytes']))
    pairs=read('paired_comparison')
    assert len(pairs)==3*len(cases(cfg))
    assert len(read('stratum_summary'))==len(groups)
    print(folder,len(rows),'exact rows;',len(setup),'indexed setups; SynMem fallback by difference',dict(fall))
    for r in pairs:
        k=(int(r['records']),int(r['payload_bytes']),int(r['difference']),r['fault'],r['sweeps'])
        a,b=groups[k+('synmem',)],groups[k+(r['baseline'],)]
        assert median(b[i][0]/a[i][0] for i in a)==float(r['median_baseline_over_synmem_latency_ratio'])
        assert median(100*(1-a[i][1]/b[i][1]) for i in a)==float(r['median_logical_byte_reduction_pct'])
    for m in sorted(set(METHODS)-{'synmem'}):
        subset=[r for r in pairs if r['baseline']==m]
        print(m,len(subset),'strata; SynMem faster',sum(float(r['median_baseline_over_synmem_latency_ratio'])>1 for r in subset),'lower bytes',sum(float(r['median_logical_byte_reduction_pct'])>0 for r in subset))
for arg in sys.argv[1:]:
    audit(Path(arg))

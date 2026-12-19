"""Cross-check E03 outputs against the configured design and RPC policies."""
import csv, hashlib, json, sys
from pathlib import Path
from statistics import median
from collections import defaultdict, Counter
from protocol import METHODS, scenarios

def audit(root):
    def table(name):
        with (root/(name+'.csv')).open(newline='') as f:
            return list(csv.DictReader(f))
    def lines(name):
        return [json.loads(line) for line in (root/(name+'.jsonl')).read_text().splitlines()]
    md=json.loads((root/'run_metadata.json').read_text())
    assert md['status']=='COMPLETE' and md['deployment']=='lan' and not md['source_differences_from_e01']
    for file,sha in md['source_sha256'].items():
        assert hashlib.sha256((Path('../..')/file).read_bytes()).hexdigest()==sha
    cfg=md['config']
    design=scenarios(cfg)
    setups=lines('setups')
    assert len(setups)==len(set((n,p) for n,p,d,f in design))
    assert all('SEARCH' in str(s['manifest_query_plan']) for s in setups)
    cal={}
    for c in lines('calibration'):
        conn=c['connection']
        assert conn['connected_peer']=='192.168.18.115' and conn['client_ip']==conn['peer_ip']=='192.168.18.79' and conn['client_host']!=conn['server_host']
        assert conn['source_sha256']==md['source_sha256']
        assert len(c['ping_ms'])==3 and c['bulk_probe_rx_bytes']>=262144
        assert cfg['profiles'][c['profile']]==conn['profile']
        cal[c['records'],c['payload_bytes'],c['profile']]=c
    assert set(cal)=={(n,p,f) for n,p,d,f in design}
    rows=table('raw_trials')
    expected={(n,p,d,f,i,m) for n,p,d,f in design for i in range(cfg['repeats']) for m in METHODS}
    groups=defaultdict(dict)
    fallback=Counter()
    for r in rows:
        n,p,d,i=map(int,(r['records'],r['payload_bytes'],r['difference'],r['seed']))
        f,m=r['profile'],r['method']
        expected.remove((n,p,d,f,i,m))
        assert r['deployment']=='lan' and r['outcome']=='correct_release' and not r['error']
        assert int(r['total_bytes'])==int(r['tx_bytes'])+int(r['rx_bytes'])
        c=cal[n,p,f]
        assert float(r['ping_median_ms'])==median(c['ping_ms']) and float(r['bulk_probe_ms'])==c['bulk_probe_ms']
        fb=r['fallback']=='True'
        if m=='synmem_native' and fb:fallback[d]+=1
        rounds=dict(synmem_native=2 if fb else 1+d,verified_full_native=1+bool(d),
                    verified_index_native=2,manifest_seq=2+d,manifest_batch=1+bool(d),inventory_batch=1)
        assert int(r['rpc_rounds'])==rounds[m],r
        groups[n,p,d,f,m][i]=(float(r['e2e_ms']),int(r['total_bytes']),int(r['rpc_rounds']))
    assert not expected and len(rows)==md['planned_rows']
    pairs=table('paired_comparison')
    assert len(pairs)==len(design)*5
    for r in pairs:
        k=(int(r['records']),int(r['payload_bytes']),int(r['difference']),r['profile'])
        a,b=groups[k+('synmem_native',)],groups[k+(r['baseline'],)]
        assert median(b[i][0]/a[i][0] for i in a)==float(r['median_latency_ratio_baseline_over_synmem'])
        assert median(100*(1-a[i][1]/b[i][1]) for i in a)==float(r['median_byte_reduction_pct'])
        assert median(b[i][2]-a[i][2] for i in a)==float(r['median_round_difference'])
    print(root,len(rows),'exact trials,',len(pairs),'paired summaries, fallback by difference',dict(fallback))
    for m in METHODS:
        subset=[r for r in pairs if r['baseline']==m]
        if subset:print(m,'SynMem faster',sum(float(r['median_latency_ratio_baseline_over_synmem'])>1 for r in subset),'lower traffic',sum(float(r['median_byte_reduction_pct'])>0 for r in subset),'out of',len(subset))
    for f in cfg['profiles']:
        print(f,'median of ping medians and median bulk ms',round(median(median(c['ping_ms']) for c in cal.values() if c['profile']==f),3),round(median(c['bulk_probe_ms'] for c in cal.values() if c['profile']==f),3))
for name in sys.argv[1:]:
    audit(Path(name))

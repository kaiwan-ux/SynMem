"""Matched official-codec pilot. No mock/fake results can be written by production CLI."""
import argparse,csv,hashlib,json,platform,random,tempfile,time
from pathlib import Path
from core import Authority,Client,recover
from e06_runner_reference import setup,damage,body_digest
from progressive import recover_progressive
from official import Bridge,EXE,ROOT
from prepare import sha,verify_source
METHODS=('e06_hybrid','manifest','adaptive_rebuild','official_batched','official_budget')
def make_cases(config):
    return [(n,config['payload_bytes'],fault,d,rtt,blocked,seed) for n in config['records'] for fault,d,rtt,blocked in config['scenarios'] for seed in config['seeds']]
def run_trials(config,out,enc_bridge,dec_bridge,provenance):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    cases=make_cases(config);rows=[]
    metadata={'scope':config['scope'],'cases':len(cases),'methods':METHODS,'planned_rows':len(cases)*len(METHODS),'config':config,'provenance':provenance,'python':platform.python_version(),'platform':platform.platform(),'status':'RUNNING','setup':[]}
    (out/'run_metadata.json').write_text(json.dumps(metadata,indent=2))
    for n in config['records']:
        with tempfile.TemporaryDirectory() as tmp:
            t=time.perf_counter();path=str(Path(tmp)/'snapshot.db');target=setup(n,config['payload_bytes'],path)
            server=Authority(path,official_bridge=enc_bridge)
            metadata['setup'].append({'records':n,'setup_ms':(time.perf_counter()-t)*1000})
            try:
                for case in (c for c in cases if c[0]==n):
                    n,payload,fault,d,rtt,blocked,seed=case
                    obs,actual,missing,extra=damage(target,d,fault,seed)
                    cid=hashlib.sha256(json.dumps(case).encode()).hexdigest()[:20]
                    order=list(METHODS);random.Random(cid).shuffle(order)
                    for ordinal,method in enumerate(order):
                        ch=Client(server.port,rtt,blocked)
                        try:
                            t=time.perf_counter()
                            if method in ('official_batched','official_budget'):
                                got,stats=recover_progressive(ch,obs,capped=method=='official_budget',official_bridge=dec_bridge)
                            else:
                                got,stats=recover(ch,obs,{'e06_hybrid':'adaptive_manifest','manifest':'manifest_batch','adaptive_rebuild':'adaptive_iblt'}[method])
                            ms=(time.perf_counter()-t)*1000
                            outcome='refused' if got is None else 'exact' if got==target else 'wrong_release'
                            expected='refused' if blocked and missing else 'exact'
                            row=dict(case_id=cid,method=method,records=n,payload_bytes=payload,fault=fault,difference=actual,seed=seed,rtt_ms=rtt,blocked=blocked,missing=missing,extra=extra,order=ordinal,ms=ms,bytes=ch.tx+ch.rx,rounds=ch.rounds,server_ms=ch.server_ms,outcome=outcome,expected=expected,returned_body_sha256=None if got is None else body_digest(got),target_body_sha256=body_digest(target),**stats)
                            with (out/'raw_trials.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
                            rows.append(row)
                            if outcome!=expected:raise RuntimeError(f'outcome mismatch, preserved row {cid} {method}: {outcome} expected {expected}')
                            if method=='official_budget' and stats['manifest_quote'] and stats['discovery_bytes']>stats['cap']+stats['manifest_quote']*stats['manifest_used']:raise RuntimeError('budget violation')
                        finally:ch.close()
                    print(f'{len(rows)}/{metadata["planned_rows"]} runs, N={n} fault={fault} d={d} RTT={rtt}',flush=True)
            finally:server.close()
    fields=sorted(set().union(*(r.keys() for r in rows)))
    with (out/'raw_trials.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    metadata['status']='COMPLETE';metadata['completed_rows']=len(rows)
    (out/'run_metadata.json').write_text(json.dumps(metadata,indent=2))
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args()
    verify_source()
    metadata=json.loads((ROOT/'bin'/'build_metadata.json').read_text())
    assert metadata['executable_sha256']==sha(EXE) and metadata['upstream_tests']=='PASS' and metadata['bridge_selftest']=='PASS'
    assert metadata['bridge_source_sha256']==sha(ROOT/'official_riblt/cmd/synmembridge/main.go')
    assert metadata['upstream_archive_sha256']=='a8061782c11eba6b564471b81ca8f070f96e99518a885f1101fec1e9b985a88a'
    metadata['mode']='official_upstream_go'
    metadata['harness_sha256']={p.name:sha(p) for p in (ROOT/'run.py',ROOT/'core.py',ROOT/'progressive.py',ROOT/'official.py',ROOT/'pilot_config.json',ROOT/'prefix.py',ROOT/'e06_runner_reference.py',ROOT/'air.py')}
    a=Bridge();b=Bridge()
    try:run_trials(json.loads((ROOT/'pilot_config.json').read_text()),args.out,a,b,metadata)
    finally:a.close();b.close()
if __name__=='__main__':main()

"""Production runs require the compiled unchanged Go codec; no mock CLI."""
import argparse,csv,hashlib,itertools,json,os,platform,random,sqlite3,sys,tempfile,time
from pathlib import Path
from core import Authority,Client,recover
from official import Bridge,EXE,ROOT
from prepare import sha,verify_source
from progressive import recover_progressive
from recovery_7b import recover_controller
from e06_runner_reference import setup,body_digest
from workloads_7c import damage
from recovery_7c import recover_deferred
METHODS=('e06_hybrid','manifest','official_batched','official_budget','cap_only','air_7b','deferred_gap','deferred_full','synmem_7c')
def make_cases(c):
    out=[]
    for n in c['records']:
        for f,frac,rtt,bw,seed in itertools.product(c['faults'],c['difference_fractions'],c['rtt_ms'],c['bandwidth_mbps'],c['seeds']):
            d=max(2,round(n*frac));d-=d%2
            out.append((n,c['payload_bytes'],f,d,rtt,bw,False,seed,'primary'))
        for (f,d,blocked),seed in itertools.product(c['controls'],c['seeds']):
            out.append((n,c['payload_bytes'],f,d,c['control_rtt_ms'],c['control_bandwidth_mbps'],blocked,seed,'control'))
    if len(out)!=len(set(out)):raise ValueError('duplicate case')
    return out
def case_id(case):return hashlib.sha256(json.dumps(case,separators=(',',':')).encode()).hexdigest()[:20]
def order_for(case):
    order=list(METHODS);random.Random(case_id(case)).shuffle(order);return order
def save_json(p,obj):p.write_text(json.dumps(obj,indent=2),encoding='utf-8')
def file_hashes():
    return {p.name:sha(p) for p in [ROOT/f for f in ('core.py','progressive.py','prefix.py','official.py','air.py','cost_policy.py','recovery_7b.py','run_7c.py','study_config_7c.json','e06_runner_reference.py','audit_7c.py','deferred_policy.py','recovery_7c.py','workloads_7c.py')]}
def run_trials(cfg,out,enc,dec,provenance):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    cases=make_cases(cfg);rows=[]
    metadata=dict(scope=cfg['scope'],config=cfg,methods=list(METHODS),cases=len(cases),planned_rows=len(cases)*len(METHODS),
                  provenance=provenance,python=sys.version,platform=platform.platform(),processor=platform.processor(),
                  machine=platform.machine(),logical_cpus=os.cpu_count(),sqlite=sqlite3.sqlite_version,
                  status='RUNNING',setup=[])
    save_json(out/'run_metadata.json',metadata)
    print('Planned',len(cases),'cases /',metadata['planned_rows'],'executions',flush=True)
    with (out/'raw_trials.jsonl').open('w',encoding='utf8') as raw:
        for n in cfg['records']:
            with tempfile.TemporaryDirectory() as tmp:
                start=time.perf_counter();target=setup(n,cfg['payload_bytes'],str(Path(tmp)/'snapshot.db'))
                server=Authority(str(Path(tmp)/'snapshot.db'),official_bridge=enc)
                metadata['setup'].append(dict(records=n,setup_ms=1000*(time.perf_counter()-start)))
                target_hash=body_digest(target)
                try:
                    for case in (r for r in cases if r[0]==n):
                        n,p,f,d,rtt,bw,blocked,seed,group=case
                        server.bandwidth_mbps=bw
                        obs,actual,missing,extra=damage(target,d,f,seed)
                        observed_hash=body_digest(obs)
                        for ordinal,method in enumerate(order_for(case)):
                            ch=Client(server.port,rtt,blocked)
                            try:
                                t=time.perf_counter()
                                if method in ('official_budget','official_batched'):
                                    got,stats=recover_progressive(ch,obs,method=='official_budget',dec)
                                elif method in ('cap_only','air_7b'):
                                    got,stats=recover_controller(ch,obs,dec,{'cap_only':'cap_only','air_7b':'combined'}[method],bw)
                                elif method in ('deferred_gap','deferred_full','synmem_7c'):
                                    got,stats=recover_deferred(ch,obs,dec,{'deferred_gap':0,'deferred_full':128,'synmem_7c':32}[method])
                                else:
                                    got,stats=recover(ch,obs,{'e06_hybrid':'adaptive_manifest','manifest':'manifest_batch','adaptive_rebuild':'adaptive_iblt'}[method])
                                ms=(time.perf_counter()-t)*1000
                                outcome='refused' if got is None else 'exact' if got==target else 'wrong_release'
                                expected='refused' if blocked and missing else 'exact'
                                row=dict(case_id=case_id(case),method=method,records=n,payload_bytes=p,fault=f,difference=actual,
                                         rtt_ms=rtt,bandwidth_mbps=bw,blocked=blocked,seed=seed,group=group,missing=missing,extra=extra,
                                         order=ordinal,ms=ms,bytes=ch.tx+ch.rx,tx=ch.tx,rx=ch.rx,rounds=ch.rounds,server_ms=ch.server_ms,
                                         outcome=outcome,expected=expected,returned_body_sha256=None if got is None else body_digest(got),
                                         target_body_sha256=target_hash,observed_body_sha256=observed_hash,**stats)
                                raw.write(json.dumps(row)+'\n');raw.flush();rows.append(row)
                                if outcome!=expected:raise RuntimeError('unexpected outcome; preserved raw row')
                                if method in ('official_budget','cap_only','air_7b') and stats['discovery_bytes']>stats['cap']+stats['manifest_quote']*stats['manifest_used']:raise RuntimeError('exploration bound exceeded')
                            except Exception as e:
                                with (out/'execution_errors.jsonl').open('a',encoding='utf8') as err:
                                    err.write(json.dumps(dict(case=case,method=method,error=repr(e)))+'\n')
                                raise
                            finally:ch.close()
                        print(f'{len(rows)}/{metadata["planned_rows"]} N={n} {f} d={d} RTT={rtt} bw={bw}',flush=True)
                finally:server.close()
    with (out/'raw_trials.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=sorted(set().union(*(r.keys() for r in rows))));w.writeheader();w.writerows(rows)
    metadata.update(status='COMPLETE',completed_rows=len(rows));save_json(out/'run_metadata.json',metadata)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--smoke',action='store_true');args=p.parse_args()
    verify_source();build=json.loads((ROOT/'bin'/'build_metadata.json').read_text())
    for k,v in [('executable_sha256',sha(EXE)),('bridge_source_sha256',sha(ROOT/'official_riblt/cmd/synmembridge/main.go')),('upstream_tests','PASS'),('bridge_selftest','PASS')]:
        if build[k]!=v:raise RuntimeError('build identity mismatch: '+k)
    cfg=json.loads((ROOT/'study_config_7c.json').read_text())
    if args.smoke:
        cfg.update(scope='SMOKE ONLY; not evaluation',records=[200],seeds=[811],difference_fractions=[.1,.5],rtt_ms=[0],bandwidth_mbps=[1000])
    build.update(mode='official_upstream_go',harness_sha256=file_hashes())
    a=Bridge();b=Bridge()
    try:run_trials(cfg,args.out,a,b,build)
    finally:a.close();b.close()
if __name__=='__main__':main()

import argparse,csv,hashlib,itertools,json,os,platform,random,sqlite3,sys,tempfile,time
from pathlib import Path
from core import Authority,Client,recover,digest,DurableStore,record,valid_map,LADDER,hybrid_next
from e06_runner_reference import setup,body_digest,target_values
from workloads_7c import damage as original_damage
from progressive import recover_progressive
from recovery_7c import recover_deferred
from new_methods import recover_new
from official import Bridge,EXE,ROOT
from mini import Mini
from merkle import Tree
import v2.engine as engine
from slot import recover_slot
SLOTS=('residual','repeat','range','flat')
METHODS=('adaptive_manifest','manifest_batch','official_batched','synmem_7c','merkle','minisketch','verified_index')+SLOTS
LOCAL=tuple(m for m in METHODS if m not in ('official_batched','synmem_7c','minisketch'))
def cases(c):
    for n in c['records']:
        for fault,d,rtt,seed in itertools.product(c['faults'],c['differences'],c['rtt_ms'],c['seeds']):
            yield (n,c['payload_bytes'],fault,d,rtt,c['mbps'],False,seed,'stress' if fault=='stride' else 'primary')
        for (fault,d,blocked),seed in itertools.product(c['controls'],c['seeds']):
            yield (n,c['payload_bytes'],fault,d,0,c['mbps'],blocked,seed,'control')
def damage(target,d,fault,seed):
    if fault not in ('burst','stride','duplicate'):return original_damage(target,d,fault,seed)
    obs=dict(target);n=len(target);start=random.Random(seed).randrange(n)
    byslot={int(json.loads(b)['slot']):k for k,b in target.items()}
    if fault=='duplicate':
        k,b=record(str(start),'conflict');obs[k]=b
    else:
        for i in range(d//2):
            slot=(start+i*(8 if fault=='stride' else 1))%n
            obs.pop(byslot[slot]);k,b=record(str(slot),'old:'+str(seed));obs[k]=b
    missing=len(target.keys()-obs.keys());extra=len(obs.keys()-target.keys())
    if missing+extra!=d:raise RuntimeError('damage mismatch')
    return obs,d,missing,extra
def config(mode):
    c=json.loads((ROOT/'config.json').read_text())
    if mode!='FULL':c.update(records=[512],seeds=[99991],differences=[8,48],rtt_ms=[0])
    return c
def cid(case):return hashlib.sha256(json.dumps(case,separators=(',',':')).encode()).hexdigest()[:20]
def dump(p,x):p.write_text(json.dumps(x,indent=2),encoding='utf8')
def emit(f,row):f.write(json.dumps(row,sort_keys=True)+'\n');f.flush()
def csvwrite(p,rows):
    if not rows:return
    with p.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=sorted(set().union(*(r.keys() for r in rows))));w.writeheader()
        for row in rows:w.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def timed(fn):
    t=time.perf_counter_ns();v=fn();return v,(time.perf_counter_ns()-t)/1e6
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--smoke',action='store_true');p.add_argument('--local-smoke',action='store_true');args=p.parse_args()
    mode='FULL'
    if args.smoke or args.local_smoke:
        mode='LOCAL_SMOKE' if args.local_smoke else 'NATIVE_SMOKE'
    cfg=config(mode)
    methods=LOCAL if args.local_smoke else METHODS
    enc=dec=mini=None;provenance={}
    if not args.local_smoke:
        from prepare import verify_source
        verify_source()
        build=json.loads((ROOT/'bin'/'build_metadata.json').read_text())
        if build['executable_sha256']!=sha(EXE) or build['upstream_tests']!='PASS' or build['bridge_selftest']!='PASS':raise RuntimeError('Go build provenance mismatch')
        mb=json.loads((ROOT/'bin'/'minisketch_metadata.json').read_text());lib=ROOT/mb['library']
        if sha(lib)!=mb['sha256'] or mb['upstream_tests']!='PASS' or mb['adapter_selftest']!='PASS':raise RuntimeError('Minisketch provenance mismatch')
        mini=Mini(lib);mini.selftest();enc=Bridge();dec=Bridge();provenance=dict(riblt=build,minisketch=mb)
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    planned=list(cases(cfg));meta=dict(status='RUNNING',mode=mode,config=cfg,methods=list(methods),planned_rows=len(planned)*len(methods),
        python=sys.version,platform=platform.platform(),processor=platform.processor(),machine=platform.machine(),logical_cpus=os.cpu_count(),
        sqlite=sqlite3.sqlite_version,provenance=provenance,setup=[])
    dump(out/'metadata.json',meta);rows=[];abl=[]
    try:
        with (out/'recovery.jsonl').open('w',encoding='utf8') as raw:
            for n in cfg['records']:
                with tempfile.TemporaryDirectory() as tmp:
                    path=str(Path(tmp)/'snapshot.db')
                    target,setup_ms=timed(lambda:setup(n,cfg['payload_bytes'],path))
                    server,start_ms=timed(lambda:Authority(path,official_bridge=enc,mini=mini))
                    meta['setup'].append(dict(records=n,sqlite_snapshot_ms=setup_ms,authority_start_ms=start_ms,**server.setup_metrics))
                    dump(out/'metadata.json',meta)
                    try:

                        target_hash=body_digest(target)
                        for case in (x for x in planned if x[0]==n):
                            n,payload,fault,d,rtt,bw,blocked,seed,group=case;server.bandwidth_mbps=bw
                            obs,actual,missing,extra=damage(target,d,fault,seed);oh=body_digest(obs)
                            order=list(methods);random.Random(cid(case)).shuffle(order)
                            for i,method in enumerate(order):
                                ch=Client(server.port,rtt,blocked)
                                try:
                                    def call():
                                        if method=='official_batched':return recover_progressive(ch,obs,False,dec)
                                        if method=='synmem_7c':return recover_deferred(ch,obs,dec,32)
                                        if method in ('merkle','minisketch','verified_index'):return recover_new(ch,obs,method,mini)
                                        if method in SLOTS:return recover_slot(ch,obs,method)
                                        return recover(ch,obs,method)
                                    (got,stats),ms=timed(call)
                                    expected='must_refuse' if blocked and missing else 'recoverable'
                                    outcome='refused' if got is None else 'exact' if got==target else 'wrong_release'
                                    row=dict(case_id=cid(case),method=method,records=n,payload_bytes=payload,fault=fault,difference=actual,
                                             rtt_ms=rtt,bandwidth_mbps=bw,blocked=blocked,seed=seed,group=group,missing=missing,extra=extra,order=i,
                                             ms=ms,bytes=ch.tx+ch.rx,tx=ch.tx,rx=ch.rx,rounds=ch.rounds,server_ms=ch.server_ms,
                                             rpc_ms=sum(a['ms'] for a in ch.ops),ops=ch.ops,outcome=outcome,expected=expected,
                                             target_body_sha256=target_hash,observed_body_sha256=oh,returned_body_sha256=None if got is None else body_digest(got),stats=stats)
                                    emit(raw,row);rows.append(row)
                                    if outcome=='wrong_release' or (expected=='must_refuse' and outcome!='refused'):raise RuntimeError('unsafe release; row retained')
                                except Exception as e:
                                    with (out/'errors.jsonl').open('a',encoding='utf8') as ef:emit(ef,dict(case=case,method=method,error=repr(e),server_error=server.error))
                                    raise
                                finally:ch.close()
                            print(f'{len(rows)}/{meta["planned_rows"]} N={n} {fault} d={d} RTT={rtt} {bw} Mbps',flush=True)
                    finally:server.close()
        csvwrite(out/'recovery.csv',rows)

        meta.update(status='COMPLETE',completed_rows=len(rows));dump(out/'metadata.json',meta)
    finally:
        if enc:enc.close()
        if dec:dec.close()
if __name__=='__main__':main()

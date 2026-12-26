import argparse,csv,hashlib,itertools,json,os,platform,random,sqlite3,sys,tempfile,time
from pathlib import Path
from core import Authority,Client,recover,digest,DurableStore,record,valid_map,LADDER,hybrid_next
from e06_runner_reference import setup,body_digest,target_values
from workloads_7c import damage
from progressive import recover_progressive
from recovery_7c import recover_deferred
from new_methods import recover_new
from official import Bridge,EXE,ROOT
from mini import Mini
from merkle import Tree
import v2.engine as engine
METHODS=('fixed_batch','adaptive_iblt','adaptive_manifest','manifest_batch','verified_full','verified_index','official_batched','synmem_7c','merkle','minisketch')
LOCAL=tuple(m for m in METHODS if m not in ('official_batched','synmem_7c','minisketch'))
SENSITIVITY={
    'hybrid_gap16':(16,3,20,20),
    'hybrid_factor2':(32,2,20,20),
    'hybrid_proxy10':(32,3,10,20),
    'hybrid_retry40':(32,3,20,40),
}
def variant_policy(params):
    threshold,factor,proxy,retry=params
    def choose(n,gap,rtt,attempted):
        remaining=[m for m in LADDER if m not in attempted and (not attempted or m>attempted[-1])]
        if attempted and (rtt>retry or len(attempted)>=2):return None
        for m in remaining:
            if (m==58 and gap<=threshold or m>=factor*gap) and (m==58 or (16+16*m)*4/3<proxy*n):return m
        return None
    return choose
def methods_for(case,methods):
    return list(methods)+(list(SENSITIVITY) if case[0]==10000 and case[-1]=='primary' else [])
def cases(c):
    for n in c['records']:
        for fault,f,rtt,seed in itertools.product(c['faults'],c['fractions'],c['rtt_ms'],c['seeds']):
            d=max(2,round(n*f));d-=d%2
            yield (n,c['payload_bytes'],fault,d,rtt,c['primary_bandwidth_mbps'],False,seed,'primary')
        for (fault,d,blocked),seed in itertools.product(c['controls'],c['seeds']):
            yield (n,c['payload_bytes'],fault,d,c['control_rtt_ms'],c['primary_bandwidth_mbps'],blocked,seed,'control')
        # additional link-rate stress only at 10k; paired and not pooled as primary
        if n==10000:
            for bw,seed in itertools.product((10,1000),c['seeds']):
                yield (n,c['payload_bytes'],'stale',200,40,bw,False,seed,'rate')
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
def ablations(target,n,seed):
    cert=digest(target).hex()
    for fault,d in [('delete',0),('delete',8),('extra',8),('body',8),('stale',8),('mixed',8)]:
        obs,*_=damage(target,d,fault,seed)
        # Candidate as presented at release boundary; NO filtering/repair here.
        bodies,tb=timed(lambda:all(DurableStore.valid(k,b) for k,b in obs.items()))
        ids,ti=timed(lambda:digest(obs).hex()==cert)
        both,tt=timed(lambda:valid_map(obs,cert))
        for policy,ok,ms in [('body_only',bodies,tb),('id_only',ids,ti),('both',both,tt)]:
            yield dict(records=n,seed=seed,fault=fault,difference=d,policy=policy,accepted=ok,exact_candidate=obs==target,
                       outcome='exact' if ok and obs==target else 'wrong_release' if ok else 'refused',ms=ms)
def writes(c,out):
    rows=[]
    for n in c['records']:
        for batch in c['write_batches']:
            for seed in c['seeds']:
                with tempfile.TemporaryDirectory() as tmp:
                    path=str(Path(tmp)/'writes.db');values,target=target_values(n,c['payload_bytes'])
                    st=DurableStore(path)
                    try:
                        _,init_ms=timed(lambda:st.update('initial',values,expected_epoch=0))
                        keys=set(target);by_slot={json.loads(b)['slot']:k for k,b in target.items()}
                        tree,tree_init_ms=timed(lambda:Tree(keys))
                        rng=random.Random(seed)
                        for rep in range(c['write_repetitions']):
                            slots=rng.sample(sorted(by_slot),batch)
                            changes={slot:f'E08-write-{seed}-{rep}-{slot}' for slot in slots}
                            # Maintain same in-memory membership; compare hash root work only.
                            updates=[(by_slot[s],record(s,changes[s])[0],s) for s in slots]
                            for old,new,s in updates:
                                if new in keys:raise RuntimeError('write key collision')
                                keys.remove(old);keys.add(new);by_slot[s]=new
                            _,digest_ms=timed(lambda:digest(keys))
                            _,incremental_ms=timed(lambda:[tree.replace(old,new) for old,new,s in updates])
                            # Instrument original commitment function as a whole, no per-record timer.
                            timings=[]
                            original=engine.digest
                            def measured(x):
                                result,ms=timed(lambda:original(x));timings.append(ms);return result
                            engine.digest=measured
                            try:_,update_ms=timed(lambda:st.update('write-'+str(rep),changes,expected_epoch=rep+1))
                            finally:engine.digest=original
                            cert=st.db.execute('SELECT cert FROM meta').fetchone()[0]
                            if cert!=digest(keys) or tree.nodes[1]!=Tree(keys).nodes[1] or len(timings)!=1:
                                raise RuntimeError('write benchmark parity mismatch')
                            row=dict(records=n,batch=batch,seed=seed,rep=rep,update_ms=update_ms,commitment_ms=timings[0],
                                     memory_sorted_digest_ms=digest_ms,memory_merkle_update_ms=incremental_ms,
                                     initial_sqlite_ms=init_ms,initial_merkle_ms=tree_init_ms,parity=True)
                            rows.append(row)
                            with (out/'writes.jsonl').open('a',encoding='utf8') as f:emit(f,row)
                    finally:st.close()
    return rows
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--smoke',action='store_true');p.add_argument('--local-smoke',action='store_true');args=p.parse_args()
    cfg=json.loads((ROOT/'config.json').read_text());mode='FULL'
    if args.smoke or args.local_smoke:
        cfg.update(records=[200],seeds=[811],write_repetitions=2);mode='LOCAL_SMOKE' if args.local_smoke else 'NATIVE_SMOKE'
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
    planned=list(cases(cfg));meta=dict(status='RUNNING',mode=mode,config=cfg,methods=list(methods),planned_rows=sum(len(methods_for(c,methods)) for c in planned),sensitivity=SENSITIVITY,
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
                        for seed in cfg['seeds']:abl.extend(ablations(target,n,seed))
                        target_hash=body_digest(target)
                        for case in (x for x in planned if x[0]==n):
                            n,payload,fault,d,rtt,bw,blocked,seed,group=case;server.bandwidth_mbps=bw
                            obs,actual,missing,extra=damage(target,d,fault,seed);oh=body_digest(obs)
                            order=methods_for(case,methods);random.Random(cid(case)).shuffle(order)
                            for i,method in enumerate(order):
                                ch=Client(server.port,rtt,blocked)
                                try:
                                    def call():
                                        if method=='official_batched':return recover_progressive(ch,obs,False,dec)
                                        if method=='synmem_7c':return recover_deferred(ch,obs,dec,32)
                                        if method in ('merkle','minisketch','verified_index'):return recover_new(ch,obs,method,mini)
                                        if method in SENSITIVITY:return recover(ch,obs,'adaptive_manifest',variant_policy(SENSITIVITY[method]))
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
        csvwrite(out/'recovery.csv',rows);csvwrite(out/'ablation.csv',abl)
        wr=writes(cfg,out);csvwrite(out/'writes.csv',wr)
        meta.update(status='COMPLETE',completed_rows=len(rows));dump(out/'metadata.json',meta)
    finally:
        if enc:enc.close()
        if dec:dec.close()
if __name__=='__main__':main()

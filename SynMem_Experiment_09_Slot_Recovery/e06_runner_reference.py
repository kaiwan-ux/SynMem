"""Executable matched E06 experiment; standard library only."""
import argparse, csv, hashlib, itertools, json, os, platform, random, shutil, sqlite3, sys, tempfile, time
from pathlib import Path
from core import METHODS,LADDER,EXPECTED,ROOT,Authority,Client,DurableStore,record,digest,recover
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def config_cases(cfg):
    seen=set()
    for w in cfg['workloads']:
        for n,p,d,rtt,fault,blocked in itertools.product(w['records'],w['payload_bytes'],w['differences'],w['rtt_ms'],w['faults'],w['blocked']):
            if not 0<=d<=n or (fault=='stale' and d%2): raise ValueError('invalid fault/difference')
            if n*(p+100)>60_000_000: raise ValueError('snapshot too large for this harness')
            for seed in cfg['seeds']:
                case=(n,p,d,rtt,fault,blocked,seed)
                if case in seen: raise ValueError('overlapping workload '+str(case))
                seen.add(case)
    return sorted(seen)
def case_id(case): return hashlib.sha256(json.dumps(case,separators=(',',':')).encode()).hexdigest()[:20]
def body_digest(mapping):
    h=hashlib.sha256()
    for k,b in sorted(mapping.items()):
        data=b.encode();h.update(k.to_bytes(8,"big"));h.update(len(data).to_bytes(8,"big"));h.update(data)
    return h.hexdigest()
def target_values(n,p):
    values={str(i):hashlib.sha256(f'E06-value-{i}'.encode()).hexdigest()*((p+63)//64) for i in range(n)}
    values={k:v[:p] for k,v in values.items()}
    target=dict(record(k,v) for k,v in values.items())
    if len(target)!=n: raise RuntimeError('identity collision')
    return values,target
def setup(n,p,path):
    values,target=target_values(n,p)
    store=DurableStore(path); store.update('initial',values,expected_epoch=0); store.close()
    return target
def damage(target,d,fault,seed):
    rng=random.Random(seed); observed=dict(target)
    take=d//2 if fault=='stale' else d
    for k in rng.sample(sorted(target),take):
        b=observed.pop(k)
        if fault=='stale':
            slot=json.loads(b)['slot']; nk,nb=record(slot,'stale:'+str(seed))
            if nk in target or nk in observed: raise RuntimeError('stale collision')
            observed[nk]=nb
        elif fault=='body': observed[k]=b+' '
        elif fault=='extra':
            observed[k]=b
            nk,nb=record('extra-'+str(k),'extra:'+str(seed))
            if nk in target or nk in observed: raise RuntimeError('extra collision')
            observed[nk]=nb
        elif fault!='delete': raise ValueError(fault)
    filtered={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
    diff=len(set(target)^set(filtered))
    if diff!=d: raise RuntimeError('wrong actual symmetric difference')
    return observed,diff,len(set(target)-set(filtered)),len(set(filtered)-set(target))
def metadata(out,cfg,cases):
    files={p.name:sha(p) for p in [ROOT/'core.py',ROOT/'run.py',ROOT/'analyze.py',ROOT/'audit.py']}
    return {'experiment':'E06','config':cfg,'methods':list(METHODS),'ladder':list(LADDER),
            'source_sha256':EXPECTED,'harness_sha256':files,'planned_cases':len(cases),
            'planned_rows':len(cases)*len(METHODS),'python':sys.version,'platform':platform.platform(),
            'processor':platform.processor(),'machine':platform.machine(),'logical_cpus':os.cpu_count(),
            'sqlite':sqlite3.sqlite_version,'status':'RUNNING','scope':'loopback TCP, stable one-version authority, warm SQLite, application-added delay'}
def write_json(path,obj): path.write_text(json.dumps(obj,indent=2),encoding='utf-8')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--config',required=True);ap.add_argument('--out',required=True);ap.add_argument('--resume',action='store_true');ap.add_argument('--hardware-note',default='')
    args=ap.parse_args();cfg=json.loads(Path(args.config).read_text());cases=config_cases(cfg);out=Path(args.out)
    out.mkdir(parents=True,exist_ok=True); meta_file=out/'run_metadata.json'; raw=out/'raw_trials.jsonl'
    meta=metadata(out,cfg,cases);meta['hardware_note']=args.hardware_note
    if meta_file.exists():
        if not args.resume: raise SystemExit('Output already exists; use --resume or new output directory')
        old=json.loads(meta_file.read_text())
        for k in ('config','methods','ladder','source_sha256','harness_sha256','python','platform','sqlite','hardware_note','processor','machine','logical_cpus'):
            if old[k]!=meta[k]: raise SystemExit('Resume identity mismatch: '+k)
    elif args.resume: raise SystemExit('No previous run to resume')
    rows=[]
    if raw.exists():
        lines=raw.read_text().splitlines()
        for line in lines: rows.append(json.loads(line))
    done={(r['case_id'],r['method']) for r in rows}
    if len(done)!=len(rows): raise SystemExit('Duplicate records; audit first')
    write_json(meta_file,meta)
    print(f'Planned {len(cases)} cases / {meta["planned_rows"]} method runs; resumed {len(rows)}',flush=True)
    with tempfile.TemporaryDirectory(prefix='synmem_e06_',dir=out) as tmp,raw.open('a',encoding='utf-8') as f:
        for (n,p),group in itertools.groupby(cases,key=lambda c:c[:2]):
            group=list(group);todo=[c for c in group if any((case_id(c),m) not in done for m in METHODS)]
            if not todo: continue
            path=str(Path(tmp)/'snapshot.db'); start=time.perf_counter()
            target=setup(n,p,path); server=Authority(path)
            print(f'Snapshot {n} x {p} bytes; setup {(time.perf_counter()-start):.2f}s',flush=True)
            try:
                for case in todo:
                    n,p,d,rtt,fault,blocked,seed=case;cid=case_id(case);observed,actual,missing,extra=damage(target,d,fault,seed)
                    order=list(METHODS);random.Random(int(cid,16)).shuffle(order)
                    for ordinal,m in enumerate(order):
                        if (cid,m) in done: continue
                        ch=Client(server.port,rtt,blocked)
                        try:
                            t=time.perf_counter_ns()
                            candidate,stats=recover(ch,observed,m)
                            ms=(time.perf_counter_ns()-t)/1e6
                            outcome='refused' if candidate is None else 'exact' if candidate==target else 'wrong_release'
                            row=dict(case_id=cid,method=m,records=n,payload_bytes=p,difference=actual,missing=missing,extra=extra,
                              rtt_ms=rtt,fault=fault,payload_blocked=blocked,seed=seed,order=ordinal,ms=ms,
                              tx_bytes=ch.tx,rx_bytes=ch.rx,total_bytes=ch.tx+ch.rx,rounds=ch.rounds,server_ms=ch.server_ms,
                              sketch_bytes=ch.sketch_bytes,outcome=outcome,target_digest=digest(target).hex(),
                              observed_digest=digest(observed).hex(),returned_digest=None if candidate is None else digest(candidate).hex(),
                              observed_body_sha256=body_digest(observed),target_body_sha256=body_digest(target),
                              returned_body_sha256=None if candidate is None else body_digest(candidate),**stats)
                        except Exception as e:
                            # Infrastructure errors are not refusals. Preserve diagnostics and stop; allow resume
                            # only after fixing environment without changing protocol/source.
                            with (out/'execution_errors.jsonl').open('a') as ef: ef.write(json.dumps({'case_id':cid,'method':m,'error':repr(e),'tx':ch.tx,'rx':ch.rx})+'\n')
                            raise
                        finally: ch.close()
                        f.write(json.dumps(row,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
                        rows.append(row);done.add((cid,m))
                        print(f'{len(rows)}/{meta["planned_rows"]} N={n} d={d} RTT={rtt} {fault} {m} {outcome} {ms:.1f} ms {row["total_bytes"]} B',flush=True)
                        if outcome=='wrong_release': raise RuntimeError('WRONG RELEASE: preserved row, stop and investigate')
            finally: server.close()
            Path(path).unlink(missing_ok=True)
    meta['status']='COMPLETE';meta['completed_rows']=len(rows);write_json(meta_file,meta)
    print('COMPLETE; run audit.py and analyze.py',flush=True)
if __name__=='__main__': main()

"""E9-agent full benchmark. Run one model per output directory; resume preserves case matrix."""
import argparse,hashlib,json,os,platform,random,shutil,sqlite3,sys,tempfile,time,urllib.error
from pathlib import Path
from core import Authority,Client,recover,digest,DurableStore
from official import Bridge,EXE,ROOT
from progressive import recover_progressive
from recovery_7c import recover_deferred
from agent import session_db,event,load_cache,save_cache,retrieve,act,Offline,API,ms,now
from workload import scenarios,FAULTS,METHODS,setup,damaged,request
from commitment import diagnostic
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bodyhash(m):
    return hashlib.sha256(json.dumps(sorted(m.items()),ensure_ascii=False,separators=(',',':')).encode()).hexdigest() if m is not None else None
def write_json(p,d):
    tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(d,indent=2),encoding='utf8');tmp.replace(p)
def emit(p,row):
    with p.open('a',encoding='utf8') as f:
        f.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
def source_identity():
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(ROOT.glob('*.py'))}
def trial(path,basefile,s,fault,method,server,decoder,backend,old,target,prep_ms,remote_ms,order):
    # A copy of the earlier durable session is a common starting point.
    shutil.copyfile(basefile,path)
    observed=damaged(s,old,target,fault)
    db=session_db(path)
    try:
        with db:
            save_cache(db,observed);db.execute('INSERT INTO sessions VALUES(?,?)',('act','later task'))
            event(db,'act','fault_fixture',{'fault':fault}) # metadata excluded from retrieval
        t=now();base=load_cache(db);cache_read_ms=ms(t);total_start=now()
        recovery_start=now();ch=None
        try:
            if method=='unchecked':
                candidate,stats=base,{'path':'unchecked'}
            else:
                ch=Client(server.port,s['rtt_ms'],fault=='blocked_stale')
                if method=='checked_full':candidate,stats=recover(ch,base,'verified_full')
                elif method=='checked_rateless':candidate,stats=recover_progressive(ch,base,False,decoder)
                elif method=='synmem_deferred':candidate,stats=recover_deferred(ch,base,decoder,32)
                else:raise ValueError(method)
            recovery_ms=ms(recovery_start)
            traffic=ch.tx+ch.rx if ch else 0;rounds=ch.rounds if ch else 0;ops=ch.ops if ch else []
        finally:
            if ch:ch.close()
        released=candidate is not None
        exact=released and candidate==target
        expected_block=fault=='blocked_stale' and method!='unchecked'
        # Safety invariant is checked by independent scorer, no oracle drives the agent decision.
        mismatch=method!='unchecked' and released and not exact
        t=now()
        if released:
            with db:save_cache(db,candidate)
        persist_ms=ms(t)
        retrieved=[];trace={};retrieve_ms=0.;task=request(s)
        if released:
            t=now();retrieved=retrieve(db,task,k=4);retrieve_ms=ms(t)
            result,trace=act(db,'act',task,retrieved,backend)
        else:
            result={'executed':False,'error':'memory_refused'}
            with db:event(db,'act','refusal',result)
        elapsed=ms(total_start)+cache_read_ms
        actions=db.execute('SELECT tool,item,destination FROM actions ORDER BY seq').fetchall()
        expected=(s['tool'],s['item'],s['new'])
        success=actions==[expected]
        wrong=bool(actions) and not success
        # An action that was withheld is a refusal. Avoid claiming a counterfactual prevention for every refusal.
        row=dict(scenario=s['id'],family=s['tool'],records=s['records'],rtt_ms=s['rtt_ms'],seed=s['seed'],
                 fault=fault,method=method,order=order,blocked=fault=='blocked_stale',
                 expected=list(expected),actions=actions,task_success=success,wrong_action=wrong,
                 memory_refused=not released,model_no_call=released and result.get('error')=='model_no_call',
                 invalid_or_truncated=released and not actions and result.get('error')!='model_no_call',
                 executed=bool(actions),released=released,exact_state=bool(exact),wrong_state=released and not exact,
                 expected_block=expected_block,checked_mismatch=bool(mismatch),target_hash=bodyhash(target),
                 observed_hash=bodyhash(observed),release_hash=bodyhash(candidate),recovery_bytes=traffic,
                 rounds=rounds,ops=ops,cache_read_ms=cache_read_ms,recovery_ms=recovery_ms,persist_ms=persist_ms,
                 retrieval_ms=retrieve_ms,api_ms=trace.get('api_ms',0),total_ms=elapsed,
                 authority_setup_ms=remote_ms,scenario_prep_ms=prep_ms,
                 state_records=len(candidate) if released else 0,
                 retrieval_has_target=any(x['slot']==s['item'] and isinstance(x['body'],dict) and x['body'].get('destination')==s['new'] for x in retrieved),
                 retrieved=retrieved,trace=trace,stats=stats,tool_result=result,
                 database_bytes=sum(p.stat().st_size for p in path.parent.glob(path.name+'*')))
        return row
    finally:db.close()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',required=True);ap.add_argument('--model',default='')
    ap.add_argument('--mode',choices=['full','native-smoke','local-smoke'],default='full')
    ap.add_argument('--resume',action='store_true');ap.add_argument('--commitment-only',action='store_true');args=ap.parse_args()
    out=Path(args.out).resolve()
    if args.commitment_only:
        out.mkdir(parents=True,exist_ok=False);write_json(out/'commitment.json',diagnostic());return
    methods=METHODS if args.mode!='local-smoke' else METHODS[:2]
    cases=list(scenarios(24 if args.mode=='full' else 4))
    if args.mode=='full' and not args.model:ap.error('--model is required for full mode')
    backend=API(args.model) if args.mode=='full' else Offline()
    build=None;enc=decoder=None
    if args.mode!='local-smoke':
        from prepare import verify_source
        verify_source()
        if not EXE.is_file():raise RuntimeError('Run python prepare.py with Google Go 1.21+ first.')
        build=json.loads((ROOT/'bin/build_metadata.json').read_text())
        if build['executable_sha256']!=sha(EXE) or build['upstream_tests']!='PASS' or build['bridge_selftest']!='PASS':
            raise RuntimeError('Official codec provenance mismatch')
        enc=Bridge();decoder=Bridge()
    identity=dict(experiment='E9-agent',mode=args.mode,model=args.model if args.mode=='full' else 'OFFLINE_DIAGNOSTIC',
                  methods=list(methods),faults=list(FAULTS),scenarios=cases,source=source_identity(),build=build,
                  python=sys.version,platform=platform.platform(),processor=platform.processor(),cpu=os.cpu_count(),
                  sqlite=sqlite3.sqlite_version,api_base=getattr(backend,'url',None),
                  planned_rows=len(cases)*len(FAULTS)*len(methods),bandwidth_mbps=100.0)
    meta=out/'metadata.json';raw=out/'trials.jsonl';rows=[]
    if args.resume:
        prior=json.loads(meta.read_text())
        if prior['identity']!=identity:raise RuntimeError('Resume identity mismatch; use new output directory.')
        if raw.exists():rows=[json.loads(l) for l in raw.read_text().splitlines()]
    else:out.mkdir(parents=True,exist_ok=False)
    if any(r['checked_mismatch'] or (r['expected_block'] and r['released']) for r in rows):
        raise RuntimeError('Prior checked safety violation; investigate before continuing.')
    done={(r['scenario'],r['fault'],r['method']) for r in rows}
    if len(done)!=len(rows):raise RuntimeError('duplicate rows')
    write_json(meta,dict(identity=identity,status='RUNNING',completed=len(rows)))
    start=time.monotonic();before=len(rows)
    print(f'{len(rows)}/{identity["planned_rows"]} rows; mode={args.mode}',flush=True)
    try:
        for s in cases:
            if all((s['id'],f,m) in done for f in FAULTS for m in methods):continue
            with tempfile.TemporaryDirectory(prefix='synmem-e9-') as tmp:
                folder=Path(tmp);authority=folder/'authority.db';basefile=folder/'prior.db'
                t=now();old,target=setup(s,authority,basefile);prep_ms=ms(t)
                t=now();server=Authority(str(authority),official_bridge=enc);server.bandwidth_mbps=100.0;remote_ms=ms(t)
                try:
                    for fault in random.Random(s['seed']).sample(list(FAULTS),len(FAULTS)):
                        order=list(methods);random.Random(f"{s['seed']}:{fault}").shuffle(order)
                        for ordinal,m in enumerate(order):
                            if (s['id'],fault,m) in done:continue
                            path=folder/f'{fault}-{m}.db'
                            row=trial(path,basefile,s,fault,m,server,decoder,backend,old,target,prep_ms,remote_ms,ordinal)
                            emit(raw,row);rows.append(row)
                            if row['checked_mismatch'] or (row['expected_block'] and row['released']):
                                raise RuntimeError('checked unsafe release: recorded; investigate')
                            elapsed=time.monotonic()-start
                            eta=elapsed/max(1,len(rows)-before)*(identity['planned_rows']-len(rows))/60
                            print(f'{len(rows)}/{identity["planned_rows"]} {s["id"]} {fault} {m} success={row["task_success"]} eta~{eta:.1f} min',flush=True)
                            path.unlink(missing_ok=True)
                finally:server.close()
        if not (out/'commitment.json').exists() and args.mode=='full':
            print('Running separate record-commitment diagnostic...',flush=True)
            write_json(out/'commitment.json',diagnostic())
        write_json(meta,dict(identity=identity,status='COMPLETE',completed=len(rows)))
    except BaseException as e:
        # No credentials or backend request headers in outputs.
        err={'type':type(e).__name__,'http_status':getattr(e,'code',None)}
        write_json(meta,dict(identity=identity,status='INCOMPLETE',completed=len(rows),last_error=err))
        raise
    finally:
        if enc:enc.close()
        if decoder:decoder.close()
if __name__=='__main__':main()

"""E04: real WAL reader/writer schedules using unchanged durable recovery."""
import argparse,csv,hashlib,json,os,platform,random,shutil,sqlite3,sys,tempfile,threading,time,traceback
from pathlib import Path
from collections import Counter
from workload import make_values,make_target,fault_state

ROOT=Path(__file__).resolve().parent
EXPECTED={
 'synmem_experiments/v2/engine.py':'d7568caccae1731bdbfcd2395f79874c95a6b64cf09374b215580277a8fbb423',
 'synmem_experiments/prototype.py':'c34bcf2a52d80c59049bdf11f4454fb01e25b4c27a11b31b61daef4ee7c872ff',
 'synmem_paper/evidence/implementation/syndrome.py':'7ef661ab5d6eaa5de735b8ba0841c240e7a2b16257408af7371ac8162de39e08'}
METHODS={'synmem':'verified','full':'scan','indexed':'indexed'}
POLICIES=('native_unpinned','snapshot_pinned','snapshot_recheck')
SCHEDULES=('quiescent','before_meta','after_meta','before_payload','after_candidate','uncommitted_then_commit','rollback_after_meta')
WAIT=30
def load_engine(root):
    global DurableStore, IntegrityError
    hashes={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in EXPECTED}
    if hashes!=EXPECTED: raise RuntimeError(f'Engine source mismatch: {hashes}')
    sys.path.insert(0,str(root))
    from synmem_experiments.v2.engine import DurableStore,IntegrityError
    return hashes

def epoch(db):
    return db.execute('SELECT epoch FROM meta WHERE id=1').fetchone()[0]
def current(db):
    return {int(k):b for k,b in db.execute('SELECT key,body FROM current')}
def checked_wait(event,label):
    if not event.wait(WAIT): raise TimeoutError(label)

class InjectedRollback(Exception): pass
class Writer:
    """One writer thread with an independent connection, gated at real commit points."""
    def __init__(self,path,changes,rollback=False,hold=False):
        self.path=path;self.changes=changes;self.rollback=rollback;self.hold=hold
        self.ready=threading.Event();self.go=threading.Event();self.pending=threading.Event()
        self.resume=threading.Event();self.done=threading.Event();self.error=None
        self.committed=False;self.rolled_back=False;self.commit_ms=None
        self.t=threading.Thread(target=self.work,daemon=True)
        self.t.start();checked_wait(self.ready,'writer startup');self.check()
    def check(self):
        if self.error: raise RuntimeError(self.error)
    def work(self):
        s=None
        try:
            s=DurableStore(self.path);s.db.execute('PRAGMA busy_timeout=30000')
            self.ready.set();checked_wait(self.go,'writer request')
            start=time.perf_counter()
            def hook(phase):
                if phase=='before_commit':
                    self.pending.set()
                    if self.hold: checked_wait(self.resume,'writer commit release')
                    if self.rollback: raise InjectedRollback()
            try:
                s.update('concurrent-update',self.changes,expected_epoch=1,hook=hook)
                self.committed=True
            except InjectedRollback: self.rolled_back=True
            self.commit_ms=(time.perf_counter()-start)*1000
        except Exception: self.error=traceback.format_exc()
        finally:
            if s:s.close()
            self.ready.set();self.done.set()
    def start(self,wait=True):
        self.go.set()
        if wait: checked_wait(self.done,'writer completion');self.check()
        else: checked_wait(self.pending,'writer pending commit');self.check()
    def finish(self):
        self.resume.set();checked_wait(self.done,'writer completion');self.check()
    def close(self):
        self.go.set();self.resume.set();self.t.join(WAIT)
        if self.t.is_alive(): raise TimeoutError('writer did not terminate')
        self.check()

class ReadCursor:
    def __init__(self,cursor,callback): self.cursor=cursor;self.callback=callback
    def fetchone(self):
        row=self.cursor.fetchone()
        # exhaust and close SELECT cursor before writer commits; pinned transaction stays open.
        self.cursor.close();self.callback(row);return row

class InstrumentedDB:
    def __init__(self,db,on_meta,on_payload):
        self.db=db;self.on_meta=on_meta;self.on_payload=on_payload
        self.meta_epoch=None;self.metareads=0;self.payloads=0
    def execute(self,q,args=()):
        if q=='SELECT epoch,side,cert FROM meta WHERE id=1':
            def captured(row):
                self.meta_epoch=row[0];self.metareads+=1;self.on_meta(row[0])
            return ReadCursor(self.db.execute(q,args),captured)
        if q.startswith(('SELECT body FROM ledger','SELECT key,body FROM current','SELECT slot,key,body FROM ledger')):
            self.payloads+=1;self.on_payload()
        return self.db.execute(q,args)

def change_values(values,seed,p):
    # Four updates, two deletes, two insertions, one atomic event.
    rng=random.Random(100000+seed)
    slots=rng.sample(sorted(values),6)
    changes={s:{'version':1,'payload':('y' if i%2 else 'z')*p} for i,s in enumerate(slots[:4])}
    changes.update({s:None for s in slots[4:]})
    changes.update({f'new-{seed}-{i}':{'version':1,'payload':'n'*p} for i in range(2)})
    new=dict(values)
    for k,v in changes.items():
        if v is None:new.pop(k)
        else:new[k]=v
    return changes,new

def trial(path,observed,targets,changes,method,policy,schedule):
    s=DurableStore(path);db=s.db;db.execute('PRAGMA busy_timeout=30000')
    assert db.execute('PRAGMA journal_mode').fetchone()[0].lower()=='wal'
    w=None;fired=False;trigger='none';attempts=[];final_state=None;final_stats=None
    selected=None;decision_epoch=None;outcome=None;reason='';fresh_retries=0;calls=0
    try:
        if schedule!='quiescent':
            w=Writer(path,changes,rollback=schedule=='rollback_after_meta',hold=schedule=='uncommitted_then_commit')
        def fire(label,hold=False):
            nonlocal fired,trigger
            if fired:return
            fired=True;trigger=label;w.start(wait=not hold)
        start=time.perf_counter()
        for attempt in range(1,3 if policy=='snapshot_recheck' else 2):
            calls=attempt
            if schedule=='before_meta' and not fired:fire('before_meta')
            if schedule=='uncommitted_then_commit' and not fired:fire('before_meta_uncommitted',True)
            def on_meta(e):
                if schedule in ('after_meta','rollback_after_meta') and not fired:fire('after_meta')
            def on_payload():
                if schedule=='before_payload' and not fired:fire('before_payload')
            if policy!='native_unpinned':db.execute('BEGIN')
            proxy=InstrumentedDB(db,on_meta,on_payload);s.db=proxy
            candidate=None;stats=None;err=''
            try: candidate,stats=s.recover(observed,METHODS[method])
            except IntegrityError as e:err=str(e)
            finally:
                s.db=db
                if db.in_transaction:db.rollback() # read-only transaction, no writes
            if schedule=='after_candidate' and not fired:fire('after_candidate')
            if schedule=='uncommitted_then_commit' and w and not w.done.is_set():w.finish()
            selected=proxy.meta_epoch
            if selected not in targets: raise RuntimeError('unrecognized selected epoch')
            oracle_match=candidate is not None and candidate==targets[selected]
            # Evaluator sees exact state maps; the release logic sees only engine gate and epoch.
            recheck=epoch(db) if policy=='snapshot_recheck' else None
            attempts.append({'attempt':attempt,'selected_epoch':selected,'recheck_epoch':recheck,
                             'candidate_returned':candidate is not None,'oracle_match':oracle_match,
                             'observed_difference':len(set(observed)^set(targets[selected])),
                             'verified':None if stats is None else stats['verified'],
                             'fallback':None if stats is None else stats['fallback'],
                             'decode_success':None if stats is None else stats['decode_success'],
                             'payload_queries':proxy.payloads,'integrity_error':err})
            if err:
                outcome='refused';reason=err;break
            if stats is None or not stats['verified']:
                raise RuntimeError('non-raw engine returned without verified gate')
            if policy=='snapshot_recheck' and recheck!=selected:
                fresh_retries+=1
                if attempt==1:continue
                outcome='refused';reason='epoch changed after final attempt';break
            final_state=candidate;final_stats=stats
            outcome='exact_release' if oracle_match else 'wrong_release'
            break
        decision_ms=(time.perf_counter()-start)*1000
        # Epoch at evaluation after deterministic writer completed, not an atomic guarantee.
        decision_epoch=epoch(db)
        actual=current(db)
        # Independently rebuild committed ledger, and check all durable state components.
        by_slot={}
        for slot,key,body in db.execute('SELECT slot,key,body FROM ledger ORDER BY seq'):
            if key is None:by_slot.pop(slot,None)
            else:by_slot[slot]=(int(key),body)
        ledger=dict(by_slot.values())
        cert=db.execute('SELECT cert FROM meta WHERE id=1').fetchone()[0]
        from workload import certificate
        if ledger!=actual or cert!=certificate(targets[decision_epoch]):raise RuntimeError('committed ledger or certificate mismatch')
        if actual!=targets[decision_epoch]:raise RuntimeError('durable current differs from independent oracle')
        expected_epoch=2 if w and w.committed else 1
        if decision_epoch!=expected_epoch:raise RuntimeError('unexpected final epoch')
        if w and not fired:raise RuntimeError('configured trigger was not reached')
        if w and schedule=='rollback_after_meta' and not w.rolled_back:raise RuntimeError('rollback missing')
        if w and schedule!='rollback_after_meta' and not w.committed:raise RuntimeError('commit missing')
        return dict(outcome=outcome,reason=reason,selected_epoch=selected,decision_epoch=decision_epoch,
                    stale_release=outcome in ('exact_release','wrong_release') and selected!=decision_epoch,
                    latest_exact_release=outcome=='exact_release' and selected==decision_epoch,
                    writer_committed=bool(w and w.committed),writer_rolled_back=bool(w and w.rolled_back),
                    trigger=trigger,attempts=calls,freshness_retries=fresh_retries,
                    e2e_ms=decision_ms,writer_ms=w.commit_ms if w else None,
                    verified=final_stats['verified'] if final_stats else None,
                    fallback=final_stats['fallback'] if final_stats else None,
                    decode_success=final_stats['decode_success'] if final_stats else None,
                    attempt_log=json.dumps(attempts,separators=(',',':')))
    finally:
        if w:w.close()
        s.close()

def conflict_trial(path,values,p,seed):
    # Explicit extension: writer admission serializes before native epoch read.
    # Both threads request epoch 1 at the same time. Native engine unchanged.
    base_changes=[{'0':{'version':11,'payload':'a'*p}},{'0':{'version':22,'payload':'b'*p}}]
    barrier=threading.Barrier(2);results=[None,None]
    def worker(i):
        s=None
        try:
            s=DurableStore(path);s.db.execute('PRAGMA busy_timeout=30000')
            barrier.wait(WAIT)
            start=time.perf_counter()
            s.db.execute('BEGIN IMMEDIATE')
            try:
                s.update(f'writer-{i}',base_changes[i],expected_epoch=1)
                status='committed'
            except IntegrityError as e:
                if str(e)!='Stale writer epoch':raise
                status='stale_refused'
            results[i]={'status':status,'ms':(time.perf_counter()-start)*1000}
        except Exception:results[i]={'status':'error','error':traceback.format_exc()}
        finally:
            if s:s.close()
    threads=[threading.Thread(target=worker,args=(i,),daemon=True) for i in range(2)]
    for t in threads:t.start()
    for t in threads:t.join(WAIT+5)
    if any(t.is_alive() for t in threads):raise TimeoutError('conflict workers')
    winners=[i for i,x in enumerate(results) if x['status']=='committed']
    s=DurableStore(path)
    try:
        e=epoch(s.db);actual=current(s.db)
        expected=dict(values)
        if len(winners)==1:expected.update(base_changes[winners[0]])
        exact=actual==make_target(expected)
        recovered,stats=s.recover({},'scan')
        valid=(e==2 and len(winners)==1 and sum(x['status']=='stale_refused' for x in results)==1 and exact and recovered==actual and stats['verified'])
        return dict(seed=seed,writer0=results[0]['status'],writer1=results[1]['status'],final_epoch=e,oracle_exact=exact,recovery_exact=recovered==actual,pass_check=valid,detail=json.dumps(results))
    finally:s.close()

def base_db(path,values):
    s=DurableStore(path)
    try:
        assert s.db.execute('PRAGMA journal_mode=WAL').fetchone()[0]=='wal'
        s.update('initialize',values,expected_epoch=0)
        assert current(s.db)==make_target(values)
        s.db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    finally:s.close()
def copy_db(base,path):shutil.copyfile(base,path)
def hardware():
    info={'cpu':platform.processor() or os.environ.get('PROCESSOR_IDENTIFIER',''),'logical_cpus':os.cpu_count(),'ram_bytes':None}
    try:
        if sys.platform.startswith('linux'):
            for line in Path('/proc/cpuinfo').read_text().splitlines():
                if line.startswith('model name'):info['cpu']=line.split(':',1)[1].strip();break
            info['ram_bytes']=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES')
        elif sys.platform=='win32':
            import ctypes
            class Memory(ctypes.Structure):
                _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_ext')]
            m=Memory();m.length=ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):info['ram_bytes']=m.total_phys
    except (OSError,ValueError,AttributeError):pass
    return info

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--config',default='configs/pilot.json');ap.add_argument('--out',required=True)
    ap.add_argument('--project-root',type=Path,default=ROOT/'engine_source');args=ap.parse_args()
    cfg=json.loads(Path(args.config).read_text());hashes=load_engine(args.project_root.resolve())
    assert cfg['repeats']>0 and cfg['writer_conflict_repeats']>0
    assert set(cfg['schedules'])<=set(SCHEDULES) and len(set(cfg['schedules']))==len(cfg['schedules'])
    assert min(cfg['records'])>=6 and min(cfg['differences'])>0 and max(cfg['differences'])<=min(cfg['records'])
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    count=len(cfg['records'])*len(cfg['differences'])*cfg['repeats']*len(cfg['schedules'])*len(METHODS)*len(POLICIES)
    meta={'status':'RUNNING','config':cfg,'source_sha256':hashes,'python':sys.version,'platform':platform.platform(),'sqlite':sqlite3.sqlite_version,
          'hardware':hardware(),'machine':platform.machine(),'harness_sha256':{k:hashlib.sha256((ROOT/k).read_bytes()).hexdigest() for k in ('run.py','workload.py')},'planned_rows':count,'planned_conflicts':cfg['writer_conflict_repeats'],
          'scope':'Single trusted writer overlaps reader; separate optional two-writer admission lock extension; local SQLite WAL, deterministic synthetic workloads.',
          'timing':'Wall time includes deterministic writer synchronization, retries and per-attempt evaluator comparison/instrumentation; excludes base setup and final durable oracle checks; not free-running throughput.'}
    def save(): (out/'run_metadata.json').write_text(json.dumps(meta,indent=2))
    save();rows=0;conflicts=0
    try:
        with tempfile.TemporaryDirectory(prefix='synmem-e04-') as tmp, (out/'raw_trials.csv').open('w',newline='',encoding='utf-8') as f:
            temp=Path(tmp);writer=None
            for n in cfg['records']:
                values=make_values(n,cfg['payload_bytes']);base=temp/'base.db';base_db(base,values);target=make_target(values)
                for d in cfg['differences']:
                    for seed in range(cfg['repeats']):
                        changes,new=change_values(values,seed,cfg['payload_bytes']);targets={1:target,2:make_target(new)}
                        observed=fault_state(target,'delete',d,seed)
                        for sched in cfg['schedules']:
                            methods=[(m,p) for m in METHODS for p in POLICIES]
                            random.Random(seed+100*d+100000*n+SCHEDULES.index(sched)).shuffle(methods)
                            for m,p in methods:
                                path=temp/'trial.db';copy_db(base,path)
                                row=dict(case_id=f'N{n}-D{d}-S{seed}-{sched}',records=n,payload_bytes=cfg['payload_bytes'],difference=d,seed=seed,schedule=sched,method=m,policy=p)
                                try:row.update(trial(path,observed,targets,changes,m,p,sched))
                                finally:
                                    for x in temp.glob('trial.db*'):x.unlink()
                                if writer is None:writer=csv.DictWriter(f,fieldnames=list(row));writer.writeheader()
                                writer.writerow(row);f.flush();rows+=1
                            print(f'{rows}/{count} N={n} D={d} seed={seed} {sched}',flush=True)
                base.unlink()
            # Two-writer contenders both use expected epoch=1, with admission transaction.
            n=min(cfg['records']);values=make_values(n,cfg['payload_bytes']);base=temp/'conflict-base.db';base_db(base,values)
            with (out/'writer_conflicts.csv').open('w',newline='',encoding='utf-8') as cf:
                cw=None
                for seed in range(cfg['writer_conflict_repeats']):
                    p=temp/'conflict.db';copy_db(base,p)
                    try:r=conflict_trial(p,values,cfg['payload_bytes'],seed)
                    finally:
                        for x in temp.glob('conflict.db*'):x.unlink()
                    if cw is None:cw=csv.DictWriter(cf,fieldnames=list(r));cw.writeheader()
                    cw.writerow(r);cf.flush();conflicts+=1
        meta['status']='COMPLETE'
    except Exception:
        meta['status']='FAILED';meta['error']=traceback.format_exc();raise
    finally:
        meta['completed_rows']=rows;meta['completed_conflicts']=conflicts;save()
    print(f'Complete: {rows} reader trials; {conflicts} writer conflict trials.')
if __name__=='__main__':main()

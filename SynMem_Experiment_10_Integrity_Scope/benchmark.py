"""E10: matched, event-driven SQLite experiment (Python >=3.10, stdlib)."""
import argparse, csv, hashlib, itertools, json, os, platform, random, sqlite3, sys, tempfile, time
from pathlib import Path

METHODS=('Direct','Selected versions','Periodic','TTL','Whole state','Unchecked')
PROFILES={
 'clean':dict(write=.35,locality=.40,loss=0,delay=0,crash=0,outage=0),
 'loss':dict(write=.65,locality=.40,loss=.20,delay=.20,crash=0,outage=0),
 'restart':dict(write=.65,locality=.40,loss=.10,delay=.15,crash=.08,outage=0),
 'mixed':dict(write=.80,locality=.40,loss=.20,delay=.20,crash=.08,outage=.12),
}
PERIOD=8
TTL=4
CHECKPOINT=8
STAGES=('authorize','route','settle')
def enc(x): return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def record(slot,v):
    b=enc({'slot':slot,'value':v}).decode()
    return (int.from_bytes(hashlib.blake2b(b.encode(),digest_size=8,person=b'SynMemV2').digest(),'big') or 1),b
def valid(k,b):
    try:
        d=json.loads(b)
        return set(d)=={'slot','value'} and record(d['slot'],d['value'])==(k,b)
    except (ValueError,TypeError,KeyError,OverflowError):return False
def digest(ids):
    h=hashlib.sha256()
    for k in sorted(ids):h.update(k.to_bytes(8,'big'))
    return h.hexdigest()
def check(records,commitment):
    return all(valid(k,b) for k,b in records.items()) and digest(records)==commitment
def wire(x):return 4+len(enc(x))
def topic(slot):return slot.rsplit(':',1)[0]
def value(priority,token,pad):
    return {'priority':priority,'destination':token,'note':'x'*pad}
def choose(rows):
    # deterministic priority retrieval: overrides rank above base rules.
    if not rows:return None
    return max(rows,key=lambda r:(r[2]['priority'],r[0]))
def immutable(rows):return [(s,k,v) for s,k,v in rows]
def map_of(rows):
    result={}
    for s,k,v in rows:
        if k in result:raise RuntimeError('Record-ID collision in workload')
        result[k]=enc({'slot':s,'value':v}).decode()
    return result
def initial(n,seed):
    rng=random.Random(seed)
    rows={}
    # 24 logical subjects, 3 stages, one base rule per topic.
    for i in range(24):
        for st in STAGES:
            s=f'job{i:02d}:{st}:base'
            rows[s]=value(10,f'initial-{i}-{st}',rng.choice((64,256,1024)))
    for i in range(n-len(rows)):
        rows[f'background{i:06d}:misc:base']=value(10,f'background-{i}',rng.choice((64,256,1024)))
    return rows
def schedule(n,seed,profile,tasks):
    rng=random.Random(seed+731); p=PROFILES[profile]
    # 24 tasks with interleaved stages across three sessions, not repeated identical requests.
    hot=rng.sample(range(24),8)
    # Distinct workflow IDs can reuse a subject's policy; grouped sessions create actual TTL hits.
    subjects=[rng.choice(hot) for _ in range(tasks)]
    queries=[(j,subjects[j],st) for start in range(0,tasks,4) for st in STAGES for j in range(start,min(start+4,tasks))]
    events=[]
    for t,(j,subject,st) in enumerate(queries,1):
        q=f'job{subject:02d}:{st}'; intents=[]
        # Draw both writers from the same starting snapshot; some have conflicting epochs.
        for w in range(2):
            if rng.random()<p['write']:
                if rng.random()<p['locality']:
                    target=f'job{rng.choice(hot):02d}:{rng.choice(STAGES)}'
                else:
                    target=f'background{rng.randrange(n-72):06d}:misc'
                # Not keyed to the current query; overrides are additions/removals.
                suffix='override' if target.startswith('job') and rng.random()<.50 else 'base'
                s=target+':'+suffix
                v=None if suffix=='override' and rng.random()<.28 else value(20 if suffix=='override' else 10,
                         f'w{w}-t{t}-{rng.randrange(10**9)}',rng.choice((64,256,1024)))
                intents.append({'slot':s,'value':v,'drop':rng.random()<p['loss'],
                                'delay':rng.randint(1,3) if rng.random()<p['delay'] else 0})
        events.append({'step':t,'job':j,'stage':st,'topic':q,'writes':intents,
                       'crash':rng.random()<p['crash'],'offline':rng.random()<p['outage']})
    return events

class Authority:
    def __init__(self,db,initial_values,commit):
        self.db=db;self.epoch=0;self.commit=commit;self.write_ms=0.;self.digest_ms=0.;self.conflicts=0
        self.rows={};self.journal=[];self.by_topic={}
        db.executescript('CREATE TABLE active(slot TEXT PRIMARY KEY, topic TEXT NOT NULL, key TEXT NOT NULL, body TEXT NOT NULL); CREATE INDEX active_topic ON active(topic); CREATE TABLE epochs(epoch INTEGER PRIMARY KEY,digest TEXT); CREATE TABLE journal(epoch INTEGER PRIMARY KEY,slot TEXT,body TEXT);')
        start=time.perf_counter()
        with db:
            for s,v in initial_values.items():
                k,b=record(s,v);self.rows[s]=(s,k,v);self.by_topic.setdefault(topic(s),set()).add(s)
                db.execute('INSERT INTO active VALUES(?,?,?,?)',(s,topic(s),str(k),b))
            self.refresh_commitment();db.execute('INSERT INTO epochs VALUES(0,?)',(self.cert,))
        self.setup_ms=(time.perf_counter()-start)*1000
    def refresh_commitment(self):
        t=time.perf_counter()
        self.cert=digest(r[1] for r in self.rows.values()) if self.commit else None
        self.digest_ms+=(time.perf_counter()-t)*1000
    def update(self,intent,expected):
        if expected!=self.epoch:
            self.conflicts+=1;return None
        t=time.perf_counter()
        s=intent['slot'];v=intent['value'];self.epoch+=1;e=self.epoch
        with self.db:
            if v is None:
                self.rows.pop(s,None);self.by_topic.get(topic(s),set()).discard(s)
                self.db.execute('DELETE FROM active WHERE slot=?',(s,))
                k,b=None,None
            else:
                k,b=record(s,v);self.rows[s]=(s,k,v);self.by_topic.setdefault(topic(s),set()).add(s)
                self.db.execute('INSERT OR REPLACE INTO active VALUES(?,?,?,?)',(s,topic(s),str(k),b))
            self.refresh_commitment()
            self.db.execute('INSERT INTO epochs VALUES(?,?)',(e,self.cert))
            self.db.execute('INSERT INTO journal VALUES(?,?,?)',(e,s,b))
        msg=(e,s,k,v);self.journal.append(msg)
        self.write_ms+=(time.perf_counter()-t)*1000
        return msg
    def query(self,q):
        return choose([(s,int(k),json.loads(b)['value']) for s,k,b in self.db.execute('SELECT slot,key,body FROM active WHERE topic=?',(q,))])
    def exact(self,cache):return cache==self.rows

class Cache:
    def __init__(self,rows,db):
        self.db=db
        db.executescript('CREATE TABLE checkpoint(slot TEXT PRIMARY KEY, key TEXT, body TEXT, version INTEGER); CREATE TABLE anchor(epoch INTEGER);')
        self.rows=dict(rows);self.versions={};self.anchor=0;self.index={}
        self.reindex();self.save()
    def reindex(self):
        self.index={}
        self.bodies=map_of(self.rows.values())
        for s in self.rows:self.index.setdefault(topic(s),set()).add(s)
    def query(self,q):return choose([self.rows[s] for s in self.index.get(q,())])
    def apply(self,msg):
        e,s,k,v=msg
        if e<=max(self.anchor,self.versions.get(s,0)):return
        self.versions[s]=e
        if s in self.rows:self.bodies.pop(self.rows[s][1],None)
        if v is None:
            self.rows.pop(s,None);self.index.get(topic(s),set()).discard(s)
        else:
            self.rows[s]=(s,k,v);self.index.setdefault(topic(s),set()).add(s)
            self.bodies[k]=enc({'slot':s,'value':v}).decode()
    def install(self,rows,e):
        self.rows=dict(rows);self.anchor=e;self.versions={};self.reindex()
    def save(self):
        with self.db:
            self.db.execute('DELETE FROM checkpoint');self.db.execute('DELETE FROM anchor')
            self.db.execute('INSERT INTO anchor VALUES(?)',(self.anchor,))
            # Save tombstone versions as well, to reject delayed old messages.
            self.db.executemany('INSERT INTO checkpoint VALUES(?,?,?,?)',
               ((s,str(self.rows[s][1]),enc(self.rows[s][2]).decode(),self.versions.get(s,0)) if s in self.rows else (s,None,None,self.versions[s])
                for s in self.rows.keys()|self.versions.keys()))
    def restore(self):
        self.anchor=self.db.execute('SELECT epoch FROM anchor').fetchone()[0];self.rows={};self.versions={}
        for s,k,b,v in self.db.execute('SELECT slot,key,body,version FROM checkpoint'):
            if k is not None:self.rows[s]=(s,int(k),json.loads(b))
            if v:self.versions[s]=v
        self.reindex()

class Link:
    def __init__(self,offline,rtt):self.offline=offline;self.rtt=rtt;self.bytes=0;self.calls=0;self.ops=[]
    def rpc(self,op,args,fn):
        self.calls+=1; sent=wire({'op':op,'args':args})
        # Explicit bounded failure response; a real timeout may cost more.
        result=None if self.offline else fn()
        received=wire({'ok':not self.offline,'result':result})
        self.bytes+=sent+received;self.ops.append((op,sent+received))
        return (not self.offline),result

def repair(a,c,link):
    ok,meta=link.rpc('declaration',{},lambda:(a.epoch,a.cert))
    if not ok:return False,'authority unavailable'
    epoch,cert=meta
    if check(c.bodies,cert):return True,'cache match'
    ok,ids=link.rpc('manifest',{'epoch':epoch},lambda:sorted(r[1] for r in a.rows.values()))
    if not ok:return False,'manifest unavailable'
    target=set(ids);candidate={s:r for s,r in c.rows.items() if r[1] in target and valid(r[1],c.bodies[r[1]])}
    missing=target-{r[1] for r in candidate.values()}
    if missing:
        ok,bodies=link.rpc('bodies',{'epoch':epoch,'ids':sorted(missing)},lambda:[r for r in a.rows.values() if r[1] in missing])
        if not ok:return False,'body unavailable'
        candidate.update((r[0],tuple(r)) for r in bodies)
    if not check(map_of(candidate.values()),cert):return False,'failed recheck'
    c.install(candidate,epoch)
    return True,'manifest repair'

def decision(method,a,c,link,q,t,ttl_cache):
    if method=='Direct':
        ok,r=link.rpc('query',{'topic':q},lambda:a.query(q))
        return r,'direct' if ok else 'authority unavailable',not ok
    if method=='Selected versions':
        r=c.query(q)
        # Strong selected-only baseline: query authority on missing/obsolete evidence; no new candidate search if current.
        def validate_selected():
            if r is not None and a.rows.get(r[0])==r:return ('current',None,a.epoch)
            return ('refresh',a.query(q),a.epoch)
        ok,out=link.rpc('validate_selected',{'topic':q,'selected':None if r is None else (r[0],r[1])},validate_selected)
        if not ok:return None,'authority unavailable',True
        if out[0]=='refresh':
            new=out[1]
            if r is not None and (new is None or new[0]!=r[0]):
                c.apply((out[2],r[0],None,None))
            if new is not None:c.apply((out[2],*new))
        return (r if out[0]=='current' else out[1]),out[0],False
    if method=='Periodic':
        if t%PERIOD==0:
            ok,delta=link.rpc('delta_since',{'epoch':c.anchor},lambda:(a.epoch,[m for m in a.journal if m[0]>c.anchor]))
            if ok:
                for m in delta[1]:c.apply(m)
                c.anchor=delta[0]
            # stale-while-revalidate: retain cache on failed periodic refresh.
        return c.query(q),'periodic cache',False
    if method=='TTL':
        old=ttl_cache.get(q)
        if old is not None and t-old[0]<TTL:
            return old[1],'TTL hit',False
        ok,r=link.rpc('query',{'topic':q},lambda:a.query(q))
        if not ok:return None,'expired and unavailable',True
        ttl_cache[q]=(t,r)
        return r,'TTL refresh',False
    if method=='Whole state':
        ok,why=repair(a,c,link)
        return (c.query(q) if ok else None),why,not ok
    return c.query(q),'unchecked',False

def scenario(n,seed,profile,rtt,tasks,method):
    ev=schedule(n,seed,profile,tasks);initial_values=initial(n,seed)
    start=time.perf_counter(); results=[]
    with tempfile.TemporaryDirectory(prefix='synmem-e10-') as d:
        adb=sqlite3.connect(str(Path(d)/'authority.db')); cdb=sqlite3.connect(str(Path(d)/'client.db')); tools=sqlite3.connect(str(Path(d)/'tools.db'))
        for db in (adb,cdb,tools):db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=NORMAL')
        a=Authority(adb,initial_values,method=='Whole state')
        cstart=time.perf_counter()
        cache=None if method in ('Direct','TTL') else Cache(a.rows,cdb)
        warm_ms=(time.perf_counter()-cstart)*1000
        warm_bytes=0 if cache is None else wire({'snapshot':list(a.rows.values())})
        tools.execute('CREATE TABLE actions(step INTEGER PRIMARY KEY, job INTEGER, stage TEXT, destination TEXT, correct INTEGER)')
        pending=[];ttl_cache={};push_total=0
        for e in ev:
            t=e['step'];q=e['topic'];push=delivered=lost=0;checkpoint_ms=restore_ms=0.;commit0=a.write_ms;dig0=a.digest_ms;conf0=a.conflicts
            base=a.epoch
            for intent in e['writes']:
                msg=a.update(intent,base)
                if msg is None:msg=a.update(intent,a.epoch)
                if cache is not None:
                    push+=wire({'push':msg})
                    if intent['drop'] or e['offline']:lost+=1
                    else:pending.append((t+intent['delay'],msg))
            if cache is not None:
                if e['crash']:
                    t0=time.perf_counter();cache.restore();ttl_cache.clear();restore_ms=(time.perf_counter()-t0)*1000
                for due,msg in sorted(pending,key=lambda x:(x[0],x[1][0])):
                    if due<=t:
                        if e['offline']:lost+=1
                        else:
                            cache.apply(msg);ttl_cache.pop(topic(msg[1]),None);delivered+=1
                pending=[x for x in pending if x[0]>t]
            if method=='TTL' and e['crash']:ttl_cache.clear()
            push_total+=push
            oracle=a.query(q);assert oracle is not None
            cache_exact_before=None if cache is None else a.exact(cache.rows)
            link=Link(e['offline'],rtt);t0=time.perf_counter()
            r,why,refused=decision(method,a,cache,link,q,t,ttl_cache)
            decision_ms=(time.perf_counter()-t0)*1000
            # Actual sandbox writes. The independent oracle is not consulted by the decision policy.
            correct=r is not None and r[2]['destination']==oracle[2]['destination']
            outcome='refused' if refused else ('no_action' if r is None else ('correct' if correct else 'wrong'))
            if r is not None:
                with tools:tools.execute('INSERT INTO actions VALUES(?,?,?,?,?)',(t,e['job'],e['stage'],r[2]['destination'],int(correct)))
            if method=='Whole state' and not refused:
                assert a.exact(cache.rows), 'accepted incorrect complete state'
            if cache is not None and t%CHECKPOINT==0:
                t0=time.perf_counter();cache.save();checkpoint_ms=(time.perf_counter()-t0)*1000
            results.append(dict(step=t,job=e['job'],stage=e['stage'],epoch=a.epoch,offline=e['offline'],crash=e['crash'],
                writers=len(e['writes']),conflicts=a.conflicts-conf0,delivered=delivered,lost=lost,
                expected=oracle[2]['destination'],selected=None if r is None else r[2]['destination'],
                expected_id=oracle[1],selected_id=None if r is None else r[1],outcome=outcome,reason=why,
                cache_exact_before=cache_exact_before,cache_exact_after=None if cache is None else a.exact(cache.rows),
                calls=link.calls,query_bytes=link.bytes,push_bytes=push,ops=link.ops,
                decision_ms=decision_ms,modeled_ms=decision_ms+rtt*link.calls,write_ms=a.write_ms-commit0,
                digest_ms=a.digest_ms-dig0,checkpoint_ms=checkpoint_ms,restore_ms=restore_ms))
        assert tools.execute('SELECT count(*) FROM actions').fetchone()[0]==sum(r['outcome'] in ('correct','wrong') for r in results)
        for db in (adb,cdb,tools):db.close()
    return dict(n=n,seed=seed,profile=profile,rtt=rtt,tasks=tasks,method=method,warm_bytes=warm_bytes,warm_ms=warm_ms,authority_setup_ms=a.setup_ms,
                schedule_hash=hashlib.sha256(enc(ev)).hexdigest(),steps=results)

def cases(mode):
    if mode=='smoke': sizes,profiles,rtts,seeds,tasks=(256,),('clean','mixed'),(20,),(1001,),6
    elif mode=='pilot': sizes,profiles,rtts,seeds,tasks=(256,4096),tuple(PROFILES),(1,40),(1001,1002),12
    else:sizes,profiles,rtts,seeds,tasks=(256,4096),tuple(PROFILES),(1,40),tuple(range(1001,1009)),24
    blocks=list(itertools.product(sizes,seeds,profiles,rtts))
    for n,seed,p,rtt in blocks:
        order=list(METHODS);random.Random(seed+n+rtt+sum(map(ord,p))).shuffle(order)
        for m in order:yield (n,seed,p,rtt,tasks,m)
def key(row):return tuple(row[x] for x in ('n','seed','profile','rtt','tasks','method'))
def source_hash():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=('smoke','pilot','full'),required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--resume',action='store_true');args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True);meta=args.out/'metadata.json';log=args.out/'trials.jsonl';cs=list(cases(args.mode))
    config=dict(mode=args.mode,source_hash=source_hash(),expected_runs=len(cs),methods=METHODS,profiles=PROFILES,period=PERIOD,ttl=TTL,checkpoint=CHECKPOINT,python=sys.version,sqlite=sqlite3.sqlite_version,platform=platform.platform(),cpu_count=os.cpu_count(),processor=platform.processor())
    config=json.loads(json.dumps(config))
    done={}
    if meta.exists():
        if not args.resume:raise SystemExit('Output exists; use --resume or a new directory.')
        if json.loads(meta.read_text())!=config:raise SystemExit('Configuration or environment changed; use new output.')
        if log.exists():
            for line in log.read_text().splitlines():
                r=json.loads(line)
                if key(r) in done:raise RuntimeError('Duplicate trial')
                done[key(r)]=r
    else:
        if log.exists():raise SystemExit('Missing metadata; use new output.')
        meta.write_text(json.dumps(config,indent=2))
    start=time.perf_counter();total=0
    with log.open('a',encoding='utf-8') as f:
        for c in cs:
            if c in done:continue
            r=scenario(*c);f.write(json.dumps(r,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
            total+=1
            elapsed=time.perf_counter()-start;completed=len(done)+total
            print(f'{completed}/{len(cs)} {c}: {elapsed:.1f}s elapsed; ETA {(len(cs)-completed)*elapsed/total/60:.1f} min',flush=True)
    print('Complete. Run analyze.py.')
if __name__=='__main__':main()

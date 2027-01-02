"""Controlled snapshot benchmark; standard library only."""
import hashlib,json,time,random

def wire(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def rid(body):
    return hashlib.blake2b(wire(body),digest_size=8,person=b'SynMemv2').hexdigest()
def digest(records):
    return hashlib.sha256(b''.join(bytes.fromhex(k) for k in sorted(records))).hexdigest()
def valid(records):
    return all(rid(v)==k for k,v in records.items())
def closure(body,subject,stage):
    return body['subject'] in (subject,'*') and body['stage'] in (stage,'*')
def subset(records,subject,stage):
    return {k:v for k,v in records.items() if closure(v,subject,stage)}
def retrieve(records,subject,stage):
    candidates=[(v['priority'],k,v) for k,v in records.items() if closure(v,subject,stage)]
    return max(candidates,default=(0,None,None)) [1:]
def index(records):
    out={(str(s),str(t)):{} for s in range(32) for t in range(3)}
    for k,b in records.items():
        ss=range(32) if b["subject"]=="*" else [int(b["subject"])]
        ts=range(3) if b["stage"]=="*" else [int(b["stage"])]
        for s in ss:
            for t in ts: out[str(s),str(t)][k]=b
    return out

def make(seed,n,profile):
    rng=random.Random(seed)
    records={}
    for i in range(n):
        b=dict(subject=str(i%32),stage=str((i//32)%3),priority=i,action='allow' if i%2 else 'deny',payload='x'*256)
        records[rid(b)]=b
    b=dict(subject='*',stage='*',priority=n+1,action='deny',payload='override')
    records[rid(b)]=b
    cache={k:dict(v) for k,v in records.items()}
    if profile=='missing_override': cache.pop(rid(b))
    elif profile=='corrupt':
        cache[rid(b)]['action']='allow'
    elif profile=='stale':
        cache.pop(rid(b)); old=dict(b,priority=n,action='allow');cache[rid(old)]=old
    queries=[(str(rng.randrange(32)),str(rng.randrange(3))) for _ in range(1000)]
    return records,cache,queries

class Link:
    def __init__(self): self.bytes=0;self.calls=0;self.ns=0
    def call(self,request,fn):
        self.calls+=1;self.bytes+=len(wire(request))
        start=time.perf_counter_ns(); result=fn(); self.ns+=time.perf_counter_ns()-start
        self.bytes+=len(wire(result)); return result

def trial(seed,n,q,profile,method,queries_kind='diverse',available=True):
    authority,cache,queries=make(seed,n,profile)
    if queries_kind=='repeated': queries=[queries[0]]*1000
    queries=queries[:q]; epoch=f'{seed}:1'
    root=digest(authority)
    # Prepared indexed scope declarations; charged separately below.
    prep=time.perf_counter_ns()
    scopes=index(authority)
    roots={st:digest(rs) for st,rs in scopes.items()}
    prep_ns=time.perf_counter_ns()-prep
    client_start=time.perf_counter_ns();cache_scopes=index(cache);client_preprocessing_ns=time.perf_counter_ns()-client_start
    cold_bytes=len(wire({'epoch':epoch,'records':cache}))
    link=Link(); answers=[];accepted_scopes=set();whole_ok=False; validation_ns=0;repair_bytes=0
    # One explicit online pin per burst. All policies use the identical immutable epoch.
    started=time.perf_counter_ns()
    if available:
        link.call({'op':'pin','epoch':epoch},lambda:{'epoch':epoch})
    for subject,stage in queries:
        if not available:
            answers.append(None);continue
        st=(subject,stage)
        if method=='direct':
            answer=link.call({'op':'query','epoch':epoch,'subject':subject,'stage':stage},lambda:retrieve(scopes[st],subject,stage))
        elif method=='selected':
            answer=retrieve(cache_scopes[st],subject,stage)
            present=link.call({'op':'record_version','epoch':epoch,'id':answer[0]},lambda:answer[0] in authority and answer[1]==authority.get(answer[0]))
            if not present:
                answer=link.call({'op':'query','epoch':epoch,'subject':subject,'stage':stage},lambda:retrieve(scopes[st],subject,stage))
        else:
            scoped=method=='scoped_reuse'
            check=(st not in accepted_scopes) if scoped else (not whole_ok or method=='whole_every_query')
            if check:
                declaration=link.call({'op':'declaration','epoch':epoch,'scope':list(st) if scoped else 'whole'},lambda:{'epoch':epoch,'digest':roots[st] if scoped else root})
                candidate=cache_scopes[st] if scoped else cache
                vt=time.perf_counter_ns(); ok=valid(candidate) and digest(candidate)==declaration['digest'];validation_ns+=time.perf_counter_ns()-vt
                if not ok:
                    before=link.bytes
                    manifest=link.call({'op':'manifest','epoch':epoch,'scope':list(st) if scoped else 'whole'},lambda:sorted(scopes[st] if scoped else authority))
                    missing=[k for k in manifest if k not in candidate or rid(candidate[k])!=k]
                    bodies=link.call({'op':'bodies','epoch':epoch,'ids':missing},lambda:{k:authority[k] for k in missing})
                    repaired={k:bodies.get(k,candidate.get(k)) for k in manifest}
                    vt=time.perf_counter_ns(); ok=valid(repaired) and digest(repaired)==declaration['digest'];validation_ns+=time.perf_counter_ns()-vt
                    if not ok: raise AssertionError('Repair did not match declaration')
                    if scoped:
                        for k in list(cache):
                            if closure(cache[k],*st): del cache[k]
                        cache.update(repaired)
                    else: cache=repaired
                    cache_scopes=index(cache)
                    repair_bytes+=link.bytes-before
                if scoped: accepted_scopes.add(st)
                else: whole_ok=True
            answer=retrieve(cache_scopes[st],subject,stage)
        answers.append(answer)
    elapsed=time.perf_counter_ns()-started
    expected=[retrieve(scopes[st],*st) for st in queries]
    correct=sum(a is not None and a==b for a,b in zip(answers,expected))
    refused=sum(a is None for a in answers)
    return dict(seed=seed,n=n,q=q,profile=profile,method=method,pattern=queries_kind,available=available,
        correct=correct,wrong=q-correct-refused,refused=refused,bytes=link.bytes,calls=link.calls,
        cold_bytes=0 if method=='direct' else cold_bytes,local_ns=elapsed,authority_ns=link.ns,
        validation_ns=validation_ns,repair_bytes=repair_bytes,scope_preprocessing_ns=prep_ns,client_preprocessing_ns=client_preprocessing_ns,
        answers=answers,expected=expected)

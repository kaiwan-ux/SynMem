"""Experiment 01: matched state-release safety and recovery ablation."""
import argparse, csv, hashlib, importlib, json, platform, random, statistics, time, traceback
from collections import defaultdict
from pathlib import Path

METHODS = ('raw_sparse','raw_resync','verified_sparse','verified_full','verified_index','synmem')
FIELDS = ('suite','seed','cycle','fault','requested','actual_difference','invalid_bodies','authority_available','method','outcome','path','fallback_attempted','latency_ms','returned_bytes','error')

def body(slot, version):
    return json.dumps({'slot':str(slot),'value':{'version':version,'payload':'x'*128}},sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')

def ident(b):
    return int.from_bytes(hashlib.blake2b(b,digest_size=8,person=b'SynMemV2').digest(),'big') or 1

def digest(keys):
    return hashlib.sha256(b''.join(k.to_bytes(8,'big') for k in sorted(keys))).hexdigest()

def canonical_valid(k,b):
    try:
        obj=json.loads(b.decode('utf-8'))
        return isinstance(obj,dict) and set(obj)=={'slot','value'} and isinstance(obj['slot'],str) and json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')==b and ident(b)==k
    except (ValueError,TypeError,UnicodeError,AttributeError): return False

def make_state(n): return {ident(b):b for b in (body(i,0) for i in range(n))}

def evolve(state, rng, cycle):
    # An authoritative replacement; all methods receive identical committed state.
    k=rng.choice(sorted(state)); slot=json.loads(state.pop(k))['slot']; b=body(slot,cycle); state[ident(b)]=b

def inject(observed, target, fault, count, seed):
    rng=random.Random(seed); out=dict(observed)
    keys=sorted(out); chosen=rng.sample(keys,min(count,len(keys)))
    if fault=='clean': return out
    if fault=='delete':
        for k in chosen: out.pop(k)
    elif fault=='body':
        for k in chosen: out[k]=b'{corrupted'
    elif fault=='extra':
        for i in range(count):
            b=body(f'extra-{seed}-{i}',-1); out[ident(b)]=b
    elif fault=='stale':
        # Fixed stale versions of actual slots, not arbitrary new slots.
        candidates=[k for k in chosen if canonical_valid(k,out[k])]
        for k in candidates:
            slot=json.loads(out.pop(k))['slot']; b=body(slot,-1); out[ident(b)]=b
    elif fault=='mixed':
        for i,k in enumerate(chosen):
            if i%2: out[k]=b'{corrupted'
            else: out.pop(k)
        for i in range(count//2):
            b=body(f'extra-{seed}-{i}',-1); out[ident(b)]=b
    else: raise ValueError(fault)
    return out

class Authority:
    """Protected epoch/certificate remains available; record recovery may fail.
    Instrumentation counts returned canonical bodies, not SQL or network bytes.
    Adapter may use these accessors or report its own separately documented metric.
    """
    def __init__(self,state,epoch,available):
        self._state=dict(state); self.epoch=epoch; self.certificate=digest(state); self.available=available; self.bytes=0
    def keys(self):
        if not self.available: raise OSError('authority unavailable')
        return frozenset(self._state)
    def fetch(self, keys):
        if not self.available: raise OSError('authority unavailable')
        result={k:self._state[k] for k in keys}; self.bytes+=sum(map(len,result.values())); return result
    def full(self): return self.fetch(self.keys())
    def accept(self,candidate): return all(canonical_valid(k,b) for k,b in candidate.items()) and digest(candidate)==self.certificate

def evaluate(adapter, method, target, observed, epoch, available, meta):
    authority=Authority(target,epoch,available); start=time.perf_counter_ns(); result=None; err=''
    try:
        result=adapter.recover(method,dict(observed),authority)
        if not isinstance(result,dict) or 'released' not in result or 'path' not in result or 'fallback_attempted' not in result: raise TypeError('adapter contract violated')
        if result['released'] is not None and not isinstance(result['released'],dict): raise TypeError('released must be a map or None')
        released=result['released']; outcome='refused' if released is None else ('correct_release' if released==target else 'incorrect_release')
    except Exception as e:
        outcome='execution_error'; released=None; err=f'{type(e).__name__}: {e}'; result={}
    row=dict(meta,authority_available=available,method=method,outcome=outcome,path=result.get('path','error'),fallback_attempted=result.get('fallback_attempted',''),latency_ms=(time.perf_counter_ns()-start)/1e6,returned_bytes=authority.bytes,error=err)
    return row,released

def meta(suite,seed,cycle,fault,count,target,observed):
    valid={k for k,b in observed.items() if canonical_valid(k,b)}
    return dict(suite=suite,seed=seed,cycle=cycle,fault=fault,requested=count,actual_difference=len(set(target)^valid),invalid_bodies=len(observed)-len(valid))

def schedule(cfg):
    for seed in range(cfg['seeds']):
        target=make_state(cfg['slots'])
        for fault in cfg['faults']:
            counts=[0] if fault=='clean' else cfg['counts']
            for count in counts:
                for avail in cfg['availability']:
                    fs=int.from_bytes(hashlib.sha256(f'{seed}|{fault}|{count}'.encode()).digest()[:8],'big')
                    obs=inject(target,target,fault,count,fs)
                    yield seed,target,obs,fault,count,avail

def summary(rows):
    groups=defaultdict(list)
    for r in rows: groups[(r['suite'],r['method'],str(r['authority_available']),r['fault'],r['requested'])].append(r)
    out=[]
    for group,rs in sorted(groups.items()):
        counts={k:sum(r['outcome']==k for r in rs) for k in ('correct_release','incorrect_release','refused','execution_error')}
        times=sorted(r['latency_ms'] for r in rs)
        out.append(dict(zip(('suite','method','authority_available','fault','requested'),group),n=len(rs),**counts,median_latency_ms=statistics.median(times),total_returned_bytes=sum(r['returned_bytes'] for r in rs),fallback_attempts=sum(r['fallback_attempted'] is True for r in rs)))
    return out

def write_csv(path, rows, fields=None):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',required=True); p.add_argument('--adapter',required=True); p.add_argument('--out',required=True); p.add_argument('--demo',action='store_true'); args=p.parse_args()
    cfg=json.loads(Path(args.config).read_text()); adapter=importlib.import_module(args.adapter)
    demo=getattr(adapter,'DEMO_ONLY',None)
    if demo is not False and not args.demo: p.error('Production adapter must explicitly declare DEMO_ONLY=False; demo runs require --demo')
    if args.demo != (demo is True): p.error('Demo flag and adapter identity mismatch')
    out=Path(args.out); out.mkdir(parents=True,exist_ok=False)
    metadata=dict(status='DEMO_ONLY' if demo else 'USER_ADAPTER_UNVALIDATED',adapter=args.adapter,adapter_info=getattr(adapter,'PROVENANCE',{}),config=cfg,python=platform.python_version(),platform=platform.platform(),processor=platform.processor(),machine=platform.machine(),byte_metric='canonical body bytes returned via instrumented Authority.fetch; excludes identifiers, sketches, SQL metadata, network framing and any uninstrumented adapter traffic',refusal_policy='retain previous observed cache for next cycle; only released maps replace it',time_metric='in-process adapter invocation including Authority accesses; not directly comparable to original SQL timings')
    (out/'run_metadata.json').write_text(json.dumps(metadata,indent=2))
    rows=[]
    for seed,target,obs,fault,count,avail in schedule(cfg):
        m=meta('independent',seed,0,fault,count,target,obs)
        methods=list(METHODS); random.Random(f'{seed}-{fault}-{count}-{avail}').shuffle(methods)
        for method in methods: rows.append(evaluate(adapter,method,target,obs,0,avail,m)[0])
    for seed in range(cfg['trajectory_seeds']):
        target=make_state(cfg['slots']); caches={m:dict(target) for m in METHODS}; rng=random.Random(seed)
        for cycle in range(1,cfg['cycles']+1):
            evolve(target,rng,cycle)
            burst=cycle%25==0; fault='mixed' if burst else 'delete'; count=cfg['burst_count'] if burst else cfg['normal_count']; fs=seed*100000+cycle
            methods=list(METHODS); random.Random(fs).shuffle(methods)
            for method in methods:
                obs=inject(caches[method],target,fault,count,fs); m=meta('trajectory',seed,cycle,fault,count,target,obs)
                r,released=evaluate(adapter,method,target,obs,cycle,True,m); rows.append(r)
                caches[method]=dict(released) if released is not None else obs
    write_csv(out/'raw_trials.csv',rows,FIELDS); write_csv(out/'group_summary.csv',summary(rows))
    print(f"{metadata['status']}: {len(rows)} trials; output {out}")
    print('Errors:',sum(r['outcome']=='execution_error' for r in rows))
    if any(r['outcome']=='execution_error' for r in rows): return 2
    return 0
if __name__=='__main__': raise SystemExit(main())

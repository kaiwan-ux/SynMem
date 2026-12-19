import hashlib,json,random

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)

def record(slot,value):
    return canonical({'slot':str(slot),'value':value})

def identifier(body):
    return int.from_bytes(hashlib.blake2b(body.encode('utf-8'),digest_size=8,person=b'SynMemV2').digest(),'big') or 1

def valid(k,b):
    try:
        obj=json.loads(b)
        return (isinstance(obj,dict) and set(obj)=={'slot','value'} and
                isinstance(obj['slot'],str) and canonical(obj)==b and identifier(b)==k)
    except (ValueError,TypeError,UnicodeError): return False

def certificate(keys):
    return hashlib.sha256(b''.join(k.to_bytes(8,'big') for k in sorted(keys))).digest()

def make_values(n,payload_bytes):
    # Payload size is controlled; the canonical JSON record is larger and measured.
    return {str(i):{'version':0,'payload':'x'*payload_bytes} for i in range(n)}

def make_target(values):
    out={}
    for s,v in values.items():
        b=record(s,v); k=identifier(b)
        if k in out: raise RuntimeError('record identifier collision in generated workload')
        out[k]=b
    return out

def fault_state(target,fault,d,seed):
    if not 0<=d<=len(target): raise ValueError('invalid difference')
    if d==0: return dict(target)
    rng=random.Random(seed); out=dict(target); keys=sorted(target)
    def insert(b):
        k=identifier(b)
        if k in out or k in target: raise RuntimeError('generated fault identifier collision')
        out[k]=b
    if fault=='delete':
        for k in rng.sample(keys,d): del out[k]
    elif fault=='extra':
        for i in range(d): insert(record(f'extra-{seed}-{i}',{'version':-1,'payload':'extra'}))
    elif fault=='body':
        for k in rng.sample(keys,d): out[k]='{corrupted'
    elif fault=='stale':
        if d%2: raise ValueError('stale substitution requires even symmetric difference')
        for k in rng.sample(keys,d//2):
            obj=json.loads(out.pop(k)); obj['value']['version']=-1; insert(canonical(obj))
    elif fault=='mixed':
        missing=(d+1)//2
        for k in rng.sample(keys,missing): del out[k]
        for i in range(d-missing): insert(record(f'extra-{seed}-{i}',{'version':-1,'payload':'extra'}))
    else: raise ValueError(fault)
    good={k for k,b in out.items() if valid(k,b)}
    if len(good^target.keys())!=d: raise RuntimeError('fault generator did not achieve prescribed difference')
    return out

def cases(cfg):
    # Merge identical workloads across sweeps rather than double-count.
    merged={}
    for sweep in cfg['sweeps']:
        for n in sweep['records']:
            for p in sweep['payload_bytes']:
                for d in sweep['differences']:
                    for f in sweep['faults']:
                        if d==0 and f!='delete': continue
                        if d>n or (f=='stale' and d%2): raise ValueError(f'invalid configured case {n,p,d,f}')
                        k=(n,p,d,f); merged.setdefault(k,[]).append(sweep['name'])
    return [(n,p,d,f,'+'.join(v)) for (n,p,d,f),v in sorted(merged.items())]

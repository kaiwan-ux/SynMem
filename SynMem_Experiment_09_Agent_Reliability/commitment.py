"""Independent strong record commitment, offline diagnostic; not a deployed protocol."""
import hashlib,time,statistics,json,random,tracemalloc
from core import record,digest,DurableStore
def root(m):
    # Fixed width compact key and independent SHA-256 of exact canonical body.
    # Sorted keys and domain separation yield unambiguous encoding.
    h=hashlib.sha256(b'SynMem-body-root-v1\0')
    h.update(len(m).to_bytes(8,'big'))
    for k,v in sorted(m.items()):
        h.update(k.to_bytes(8,'big'));h.update(hashlib.sha256(v.encode()).digest())
    return h.digest()
def checked(m,cert):
    return all(DurableStore.valid(k,b) for k,b in m.items()) and digest(m)==cert
def toy_id(body):return (int.from_bytes(hashlib.blake2b(body.encode(),digest_size=8,person=b'SynMemV2').digest(),'big') or 1) & 255
def collision_fixture():
    # Deliberately truncate to 8 bits; no claim of finding 64-bit collisions.
    seen={}
    for i in range(10000):
        _,b=record('toy',f'value-{i}')
        key=toy_id(b)
        if key in seen and seen[key]!=b:return {key:seen[key]},{key:b}
        seen[key]=b
    raise RuntimeError('toy collision not found')
def diagnostic():
    a,b=collision_fixture()
    compact_same=digest(a)==digest(b) and all(toy_id(k)==i for i,k in b.items())
    assert compact_same and root(a)!=root(b)
    rows=[]
    for n in (160,1000,10000):
        for seed in (90210,90211,90212):
            m=dict(record(str(i),f'v-{seed}-{i}-'+'a'*220) for i in range(n))
            cert=digest(m);t=time.perf_counter_ns();strong=root(m);root_build_ms=(time.perf_counter_ns()-t)/1e6
            assert checked(m,cert)
            k=next(iter(m));bad=dict(m);bad[k]=bad[k]+' '
            assert not checked(bad,cert) and root(bad)!=strong
            for rep in range(5):
                order=['compact','compact_plus_body_root']
                random.Random(seed+rep).shuffle(order)
                for policy in order:
                    def call():return checked(m,cert) and (policy=='compact' or root(m)==strong)
                    t=time.perf_counter_ns();ok=call();dt=(time.perf_counter_ns()-t)/1e6
                    assert ok
                    # Peak allocation measured separately, so tracing does not affect time.
                    tracemalloc.start()
                    try:assert call();_,peak=tracemalloc.get_traced_memory()
                    finally:tracemalloc.stop()
                    rows.append(dict(records=n,seed=seed,rep=rep,policy=policy,validation_ms=dt,python_peak_bytes=peak,body_root_build_ms=root_build_ms,extra_commitment_bytes=32))
    return dict(toy_bits=8,compact_accepts_collision=compact_same,strong_detects_collision=root(a)!=root(b),
                root_spec='SHA256(domain||count||sorted(id64||SHA256(body)))',rows=rows)

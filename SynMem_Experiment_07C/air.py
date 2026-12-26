"""Development prototype, not a new rateless code. No evaluator inputs."""
import base64, math, time
from core import (LADDER, DurableStore, WideIBLT, Refusal, encode, digest,
                  valid_map, fetch)

def frame_cost(ch,op,quote,**kw):
    return 4+len(encode({'op':op,'delay_ms':ch.rtt_ms,'blocked':ch.blocked,**kw}))+quote

def exchange(ch,op,quote,**kw):
    expected=frame_cost(ch,op,quote,**kw)
    before=ch.tx+ch.rx
    data=ch.call(op,**kw)
    if ch.tx+ch.rx-before!=expected:
        raise RuntimeError('wire quote mismatch; stop pilot, not a refusal')
    return data,expected

def next_tier(gap,used,estimate=None):
    # E06 initial policy; after failure, use observed sketch statistics.
    threshold=3*max(gap,estimate or 0)
    for m in LADDER:
        if used and m<=used[-1]: continue
        if not used and m==58 and gap<=32: return m
        if m>=threshold:return m
    return None

def decode_and_measure(sketch,base):
    table=WideIBLT.deserialize(base64.b64decode(sketch,validate=True))
    diff=table.subtract(WideIBLT.from_keys(base,table.m,table.k,table.seed))
    # Method-of-moments statistic from signed cell counts; heuristic only.
    # Under independent uniform k-subsets per key, E[sum c_i^2]
    # = k(1-k/m)d + (k*k/m)(sum(sign))^2.
    counts=[c.count for c in diff.cells]
    g=sum(counts)/table.k
    est=(sum(v*v for v in counts)-(table.k**2/table.m)*g*g)/(table.k*(1-table.k/table.m))
    result=diff.list_entries()
    return result,max(abs(g),len(result['missing'])+len(result['extra']),est,0)

def recover_air(ch,observed,mode='progress'):
    stats=dict(path='',attempted_cells=[],discovery_bytes=0,manifest_quote=0,
               cap=0,manifest_used=False,reason='',estimate=None,filter_ms=0.,
               gate_ms=0.,decode_ms=0.)
    try:
        meta=ch.call('meta',fixed=False); cert=meta['cert']
        start=time.perf_counter()
        base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        stats['filter_ms']=(time.perf_counter()-start)*1000
        start=time.perf_counter(); clean=valid_map(base,cert)
        stats['gate_ms']+=(time.perf_counter()-start)*1000
        if clean:
            stats['path']='already_exact';return base,stats
        mq=frame_cost(ch,'manifest',meta['manifest_frame'])
        cap=mq//2 # fixed before pilot; no holdout tuning
        stats.update(manifest_quote=mq,cap=cap)
        gap=abs(meta['count']-len(base)); used=stats['attempted_cells']
        while mode!='manifest':
            estimate=stats['estimate'] if mode=='progress' else None
            m=next_tier(gap,used,estimate)
            if m is None: break
            q=meta['sketch_frames'][str(m)]
            c=frame_cost(ch,'sketch',q,cells=m)
            if stats['discovery_bytes']+c>cap: break
            reply,c=exchange(ch,'sketch',q,cells=m)
            used.append(m);stats['discovery_bytes']+=c
            start=time.perf_counter()
            dec,est=decode_and_measure(reply['sketch'],base)
            stats['decode_ms']+=(time.perf_counter()-start)*1000
            stats['estimate']=est
            if not dec['success']:continue
            missing=set(dec['missing']);extra=set(dec['extra'])
            if not extra<=base.keys() or missing&base.keys():break
            ids=(base.keys()-extra)|missing
            # Reject incorrect membership proposals BEFORE retrieving bodies.
            if len(ids)!=meta['count'] or digest(ids).hex()!=cert:break
            stats['path']='sparse'
            candidate={k:b for k,b in base.items() if k in ids}
            candidate.update(fetch(ch,missing,True))
            break
        else:
            candidate=None
        if stats['path']!='sparse':
            reply,c=exchange(ch,'manifest',meta['manifest_frame'])
            stats['discovery_bytes']+=c;stats['manifest_used']=True;stats['path']='manifest'
            ids=set(map(int,reply))
            if len(ids)!=meta['count'] or digest(ids).hex()!=cert:
                raise Refusal('manifest membership rejected')
            candidate={k:b for k,b in base.items() if k in ids}
            candidate.update(fetch(ch,ids-candidate.keys(),True))
        start=time.perf_counter();exact=valid_map(candidate,cert)
        stats['gate_ms']+=(time.perf_counter()-start)*1000
        if not exact:raise Refusal('final release check rejected')
        return candidate,stats
    except Refusal as e:
        stats['reason']=str(e);return None,stats

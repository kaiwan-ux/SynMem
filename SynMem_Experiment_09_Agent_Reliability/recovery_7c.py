"""Deferred recovery controller: existing release gate, estimate only after failure."""
import base64
from core import DurableStore,valid_map,digest,fetch,Refusal
from official import OfficialDecoder
from air import frame_cost,exchange
from deferred_policy import encode_sketch,request_estimate
from prefix import MAX_SYMBOLS

def recover_deferred(ch,observed,bridge,buckets):
    if buckets not in (0,32,128):raise ValueError('invalid ablation')
    s=dict(path='',symbol_count=0,prefix_rpcs=0,decode_failures=0,reason='',manifest_used=False,
           discovery_bytes=0,prefix_discovery_bytes=0,manifest_bytes=0,manifest_quote=0,cap=0,
           estimate=None,estimate_sent=False,estimator_bytes=0,initial_prefix=0,initial_discovery_bytes=0,deferred_trace=[],count_gap=0)
    try:
        base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        before=ch.tx+ch.rx
        # Exactly the same first exchange as the cap-only control.
        meta=ch.call('meta',fixed=False,stream=True,valid_count=len(base),capped=True,official=True,controller='cap_only')
        cert=meta['cert'];mq=frame_cost(ch,'manifest',meta['manifest_frame']);cap=2*mq
        if meta['explore_cap']!=cap:raise RuntimeError('cap mismatch')
        gap=abs(meta['count']-len(base));n=meta['prefix_n']
        s.update(manifest_quote=mq,cap=cap,count_gap=gap,initial_prefix=n)
        if n:s.update(symbol_count=n,prefix_rpcs=1,prefix_discovery_bytes=ch.tx+ch.rx-before)
        s['initial_discovery_bytes']=s['prefix_discovery_bytes']
        s['discovery_bytes']=s['prefix_discovery_bytes']
        if s['prefix_discovery_bytes']>cap:raise RuntimeError('initial cap exceeded')
        if valid_map(base,cert):s['path']='already_exact';return base,s
        ids=None
        if n:
            dec=OfficialDecoder(base,bridge);block=base64.b64decode(meta['prefix'],validate=True)
            if len(block)!=20*n:raise RuntimeError('initial prefix mismatch')
            dec.append(block)
            while True:
                proposal=dec.proposal()
                if proposal is not None:
                    missing,extra=proposal
                    if extra<=base.keys() and not missing&base.keys():
                        proposed=(base.keys()-extra)|missing
                        if len(proposed)==meta['count'] and digest(proposed).hex()==cert:
                            ids=proposed;s['path']='progressive';break
                s['decode_failures']+=1
                if dec.bad or n>=MAX_SYMBOLS:break
                kw=dict(offset=n)
                if request_estimate(gap,n,s['estimate_sent'],buckets):
                    kw.update(buckets=buckets,estimate_sketch=encode_sketch(base,buckets))
                    s['estimate_sent']=True;s['estimator_bytes']=len(kw['estimate_sketch'])
                before=ch.tx+ch.rx
                reply=ch.call('deferred_next',**kw);actual=ch.tx+ch.rx-before
                route=reply['route'];s['estimate']=reply['estimate']
                s['deferred_trace'].append(dict(offset=n,route=route,bytes=actual,sketch_bytes=len(kw.get('estimate_sketch','')),estimate=reply['estimate'],symbols=reply.get('symbols',0)))
                if route=='manifest':
                    s['manifest_bytes']=actual;s['manifest_used']=True;s['path']='manifest'
                    ids=set(map(int,reply['ids']));break
                if route!='prefix':raise RuntimeError('invalid deferred route')
                count=reply['symbols'];block=base64.b64decode(reply['prefix'],validate=True)
                if count<=0 or n+count>MAX_SYMBOLS or len(block)!=20*count:raise RuntimeError('extension mismatch')
                s['prefix_discovery_bytes']+=actual;s['prefix_rpcs']+=1
                if s['prefix_discovery_bytes']>cap:raise RuntimeError('prefix cap exceeded')
                dec.append(block);n+=count;s['symbol_count']=n
        if ids is None:
            reply,cost=exchange(ch,'manifest',meta['manifest_frame']);s['manifest_bytes']=cost
            s['manifest_used']=True;s['path']='manifest';ids=set(map(int,reply))
        s['discovery_bytes']=s['prefix_discovery_bytes']+s['manifest_bytes']
        if s['manifest_bytes']>mq+2048:raise RuntimeError('manifest overhead bound exceeded')
        if len(ids)!=meta['count'] or digest(ids).hex()!=cert:raise Refusal('membership rejected')
        candidate={k:b for k,b in base.items() if k in ids}
        candidate.update(fetch(ch,ids-candidate.keys(),True))
        if not valid_map(candidate,cert):raise Refusal('final gate rejected')
        return candidate,s
    except Refusal as e:
        s['discovery_bytes']=s['prefix_discovery_bytes']+s['manifest_bytes']
        s['reason']=str(e);return None,s

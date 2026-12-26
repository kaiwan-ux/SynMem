"""Controller ablations use the same official codec and final state gate."""
import base64
from core import DurableStore,valid_map,digest,fetch,Refusal
from official import OfficialDecoder
from air import frame_cost,exchange
from progressive import rx_size
from cost_policy import encode_sketch,extension_size,allow_extension,MAX_SYMBOLS
def recover_controller(ch,observed,bridge,mode,bw):
    assert mode in ('estimate','cost','combined','cap_only')
    cost_aware=mode in ('cost','combined')
    s=dict(path='',symbol_count=0,discovery_bytes=0,manifest_quote=0,cap=0,
           manifest_used=False,reason='',prefix_rpcs=0,estimate=None,estimator_bytes=0,decode_failures=0)
    try:
        base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        kw=dict(fixed=False,stream=True,valid_count=len(base),capped=True,official=True,controller=mode)
        if mode in ('estimate','combined'):
            kw['estimate_sketch']=encode_sketch(base);s['estimator_bytes']=len(kw['estimate_sketch'])
        before=ch.tx+ch.rx
        meta=ch.call('meta',**kw)
        cert=meta['cert'];mq=frame_cost(ch,'manifest',meta['manifest_frame'])
        cap=2*mq if cost_aware or mode=='cap_only' else mq//2
        if meta['explore_cap']!=cap:raise RuntimeError('cap mismatch')
        s.update(manifest_quote=mq,cap=cap,estimate=meta['estimate'])
        n=meta['prefix_n']
        if n:s.update(discovery_bytes=ch.tx+ch.rx-before,symbol_count=n,prefix_rpcs=1)
        if s['discovery_bytes']>cap:raise RuntimeError('initial cap exceeded')
        if valid_map(base,cert):s['path']='already_exact';return base,s
        ids=None
        if n:
            dec=OfficialDecoder(base,bridge)
            block=base64.b64decode(meta['prefix'],validate=True)
            if len(block)!=20*n:raise RuntimeError('prefix mismatch')
            dec.append(block)
            while True:
                proposal=dec.proposal()
                if proposal is not None:
                    missing,extra=proposal
                    if extra<=base.keys() and not missing&base.keys():
                        keys=(base.keys()-extra)|missing
                        if len(keys)==meta['count'] and digest(keys).hex()==cert:
                            ids=keys;s['path']='progressive';break
                s['decode_failures']+=1
                if dec.bad or n>=MAX_SYMBOLS:break
                count=extension_size(n,s['estimate'],cost_aware)
                quote=rx_size(count);cost=frame_cost(ch,'extend',quote,symbols=count,offset=n)
                if not allow_extension(cost,count,s['discovery_bytes'],cap,mq,ch.rtt_ms,bw,cost_aware):break
                reply,actual=exchange(ch,'extend',quote,symbols=count,offset=n)
                s['discovery_bytes']+=actual;s['prefix_rpcs']+=1
                block=base64.b64decode(reply['prefix'],validate=True)
                if len(block)!=20*count:raise RuntimeError('extension mismatch')
                dec.append(block);n+=count;s['symbol_count']=n
        if ids is None:
            reply,cost=exchange(ch,'manifest',meta['manifest_frame'])
            s['discovery_bytes']+=cost;s['manifest_used']=True;s['path']='manifest'
            ids=set(map(int,reply))
            if len(ids)!=meta['count'] or digest(ids).hex()!=cert:raise Refusal('manifest membership rejected')
        candidate={k:b for k,b in base.items() if k in ids}
        candidate.update(fetch(ch,ids-candidate.keys(),True))
        if not valid_map(candidate,cert):raise Refusal('final gate rejected')
        return candidate,s
    except Refusal as e:
        s['reason']=str(e);return None,s

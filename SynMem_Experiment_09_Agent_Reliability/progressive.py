"""Experimental budgeted progressive recovery with piggybacked prefix."""
import base64,time
from prefix import Decoder,CELL,MAX_SYMBOLS
from core import DurableStore,valid_map,digest,fetch,Refusal,encode
from air import frame_cost,exchange

def rx_size(n):
    data={'ok':True,'data':{'prefix':'A'*(4*((CELL.size*n+2)//3))},'server_ms':'0'*20}
    return 4+len(encode(data))

def recover_progressive(ch,observed,capped=True,official_bridge=None):
    s=dict(path='',symbol_count=0,discovery_bytes=0,manifest_quote=0,cap=0,
           manifest_used=False,reason='',prefix_rpcs=0,peel_steps=0)
    try:
        base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        before=ch.tx+ch.rx
        meta=ch.call('meta',fixed=False,stream=True,valid_count=len(base),capped=capped,official=official_bridge is not None)
        cert=meta['cert'];mq=frame_cost(ch,'manifest',meta['manifest_frame'])
        cap=mq//2;s['manifest_quote']=mq;s['cap']=cap
        n=meta['prefix_n']
        if n:
            s['discovery_bytes']=ch.tx+ch.rx-before;s['symbol_count']=n;s['prefix_rpcs']=1
        if capped and s['discovery_bytes']>cap:raise RuntimeError('initial cap exceeded')
        if valid_map(base,cert):
            s['path']='already_exact';return base,s
        ids=None
        if n:
            if official_bridge is None:d=Decoder(base)
            else:
                from official import OfficialDecoder
                d=OfficialDecoder(base,official_bridge)
            prefix=base64.b64decode(meta['prefix'],validate=True)
            if len(prefix)!=n*CELL.size:raise RuntimeError('prefix length mismatch')
            d.append(prefix)
            while True:
                s['peel_steps']=d.peel_steps
                proposal=d.proposal()
                if proposal is not None:
                    missing,extra=proposal
                    if extra<=base.keys() and not missing&base.keys():
                        keys=(base.keys()-extra)|missing
                        if len(keys)==meta['count'] and digest(keys).hex()==cert:
                            ids=keys;s['path']='progressive';break
                if d.bad or n>=MAX_SYMBOLS:break
                # Progressive doubling: reuse prefix, request only new cells.
                count=min(n,MAX_SYMBOLS-n)
                quote=rx_size(count)
                cost=frame_cost(ch,'extend',quote,symbols=count,offset=n)
                if capped and s['discovery_bytes']+cost>cap:break
                try:reply,actual=exchange(ch,'extend',quote,symbols=count,offset=n)
                except Refusal:raise
                s['discovery_bytes']+=actual;s['prefix_rpcs']+=1
                data=base64.b64decode(reply['prefix'],validate=True)
                if len(data)!=count*CELL.size:raise RuntimeError('extension length mismatch')
                d.append(data);n+=count;s['symbol_count']=n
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

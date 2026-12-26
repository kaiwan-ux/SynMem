import base64
from core import DurableStore,valid_map,digest,fetch,Refusal,manifest
from air import frame_cost
from merkle import reconcile
def recover_new(ch,observed,method,mini):
    s=dict(path='',reason='',attempted_capacities=[],decode_failures=0)
    try:
        meta=ch.call('meta',fixed=False,merkle=method=='merkle')
        cert=meta['cert'];base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        if valid_map(base,cert):s['path']='already_exact';return base,s
        ids=None
        if method=='verified_index':
            candidate={int(k):b for k,b in ch.call('index')}
            s['path']='index'
            if not valid_map(candidate,cert):raise Refusal('release rejected')
            return candidate,s
        if method=='merkle':
            ids=reconcile(ch,base,meta['merkle_root']);s['path']='merkle'
        else:
            gap=abs(len(base)-meta['count'])
            spent=0;budget=frame_cost(ch,'manifest',meta['manifest_frame'])
            for cap in (16,64,256,1024):
                if cap<gap:continue
                # exact fixed-size payload with conservative 256-byte framing allowance
                quote=4*((8*cap+2)//3)+256
                if spent+quote>budget:break
                before=ch.tx+ch.rx
                raw=base64.b64decode(ch.call('mini',capacity=cap)['sketch'],validate=True)
                spent+=ch.tx+ch.rx-before;s['attempted_capacities'].append(cap)
                delta=mini.sketch(base,cap,raw)
                if delta is not None:
                    proposal=set(base)^delta
                    if len(proposal)==meta['count'] and digest(proposal).hex()==cert:
                        ids=proposal;s['path']='minisketch';break
                s['decode_failures']+=1
        if ids is None:
            candidate=manifest(ch,base);s['path']='manifest_fallback'
        else:
            if len(ids)!=meta['count'] or digest(ids).hex()!=cert:raise Refusal('membership rejected')
            candidate={k:b for k,b in base.items() if k in ids}
            candidate.update(fetch(ch,ids-candidate.keys(),True))
        if not valid_map(candidate,cert):raise Refusal('release rejected')
        return candidate,s
    except Refusal as e:s['reason']=str(e);return None,s

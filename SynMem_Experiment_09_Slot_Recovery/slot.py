"""Proposed slot-difference protocol. All arithmetic uses exact integers.
A small node carries the sum of IDs and its first two slot-weighted moments.
A child omitted from the wire is reconstructed from its parent. A decoded
replacement needs only a fetch of the new ID, never a separate old-ID peel.
"""
import json,hashlib,struct,base64
from core import DurableStore,valid_map,fetch,manifest,Refusal
MAX=1<<32
def label(s):
    # Preserve ordinary slot numbers, map arbitrary strings into upper half.
    if s.isascii() and s.isdecimal() and len(s)<10 and str(int(s))==s:return int(s)
    return (1<<31) | (int.from_bytes(hashlib.sha256(s.encode()).digest()[:4],'big')>>1)
def group(x,width):
    return (x*2654435761 % MAX) % width
def moments(rows):
    a=b=c=0
    for x,k in rows:
        a+=k;b+=x*k;c+=x*x*k
    return a,b,c
def diff(a,b):return tuple(x-y for x,y in zip(a,b))
def singleton(d):
    a,b,c=d
    if not a or b%a:return None
    x=b//a
    return x if 0<=x<MAX and c==x*b else None
def pack(v,mode):
    # 11/15/19 bytes suffice for fewer than 16777216 entries per node.
    if mode=='range':return b''.join((a%MAX**2).to_bytes(8,'big') for a,b,c in v)
    return b''.join(a.to_bytes(11,'big')+b.to_bytes(15,'big')+c.to_bytes(19,'big') for a,b,c in v)
def unpack(s,mode):
    b=base64.b64decode(s,validate=True);n=8 if mode=='range' else 45
    if len(b)%n:raise RuntimeError('invalid summary')
    u=lambda v:int.from_bytes(v,'big')
    return [(u(b[i:i+8]),0,0) if n==8 else (u(b[i:i+11]),u(b[i+11:i+26]),u(b[i+26:i+45])) for i in range(0,len(b),n)]
def buckets(rows,w,ids=None):
    out={j:[] for j in (range(w) if ids is None else ids)}
    for x,k in rows:
        j=group(x,w)
        if j in out:out[j].append((x,k))
    return out
def server(rows,w,nodes,mode,inventory=False):
    bs=buckets(rows,w,nodes)
    if inventory:return [[str(k) for x,k in bs[j]] for j in nodes]
    return base64.b64encode(pack([moments(bs[j]) for j in nodes],mode)).decode()
def recover_slot(ch,observed,mode):
    s=dict(path='slot',reason='',levels=[],decoded=0,inventory_nodes=0)
    try:
        base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        # Common clean check before exploratory work, same as E8 manifest.
        meta=ch.call('meta',fixed=False);cert=meta['cert']
        if valid_map(base,cert):s['path']='already_exact';return base,s
        def fallback():
            s['path']='manifest_fallback';v=manifest(ch,base)
            if not valid_map(v,cert):raise Refusal('invalid fallback')
            return v,s
        local={label(json.loads(b)['slot']):k for k,b in base.items()}
        if len(local)!=len(base):return fallback()
        ids=set(base);gap=abs(len(base)-meta['count'])
        w=16
        while w<gap and w<1024:w*=2
        if mode=='flat':w=256
        nodes=list(range(w));parents=None;spent=0
        while nodes:
            # Send three children per unresolved parent, infer fourth by subtraction.
            ask=nodes if parents is None or mode=='repeat' else [j for j in nodes if j<3*(w//4)]
            if spent+len(ask)*(16 if mode=='range' else 68)>meta['manifest_frame']:return fallback()
            before=ch.tx+ch.rx
            wire=ch.call('slot_summary',w=w,nodes=ask,mode=mode)
            spent+=ch.tx+ch.rx-before
            vals=unpack(wire,mode)
            if len(vals)!=len(ask):raise RuntimeError('summary count mismatch')
            remote=dict(zip(ask,vals))
            if parents is not None and mode!='repeat':
                step=w//4
                for j,v in parents.items():
                    for i in range(3):v=diff(v,remote[j+i*step])
                    remote[j+3*step]=v
            bs=buckets(local.items(),w,nodes);bad={}
            for j in nodes:
                d=diff(remote[j],moments(bs[j]))
                if mode=='range':
                    if d[0]%(MAX**2)==0:continue
                    bad[j]=remote[j];continue
                if d==(0,0,0):continue
                x=singleton(d)
                if x is None or group(x,w)!=j:bad[j]=remote[j];continue
                old=local.get(x,0);new=old+d[0]
                if not 0<=new<2**64:bad[j]=remote[j];continue
                ids.discard(old)
                if new:ids.add(new)
                s['decoded']+=1
            s['levels'].append([w,len(ask),len(bad)])
            if not bad:break
            if mode=='flat' or w>=1024 or meta['count']<=w*8:
                s['inventory_nodes']=len(bad)
                reply=ch.call('slot_inventory',w=w,nodes=list(bad),mode=mode)
                if len(reply)!=len(bad):raise RuntimeError('inventory count mismatch')
                for j,v in zip(bad,reply):
                    ids.difference_update(k for x,k in bs[j]);ids.update(map(int,v))
                break
            parents=bad;nodes=[j+i*w for j in bad for i in range(4)];w*=4
        from core import digest
        if len(ids)!=meta['count'] or digest(ids).hex()!=cert:return fallback()
        candidate={k:b for k,b in base.items() if k in ids}
        candidate.update(fetch(ch,ids-base.keys(),True))
        if not valid_map(candidate,cert):raise Refusal('final gate rejected')
        return candidate,s
    except Refusal as e:s['reason']=str(e);return None,s

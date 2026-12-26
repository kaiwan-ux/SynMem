"""E06: common trusted-snapshot protocol; original v2 identity and IBLT unchanged."""
import base64, hashlib, json, socket, sqlite3, struct, sys, threading, time
from prefix import Encoder, CELL, MAX_SYMBOLS
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ENGINE=ROOT/'engine_source'
EXPECTED={
 'synmem_experiments/v2/engine.py':'d7568caccae1731bdbfcd2395f79874c95a6b64cf09374b215580277a8fbb423',
 'synmem_experiments/prototype.py':'c34bcf2a52d80c59049bdf11f4454fb01e25b4c27a11b31b61daef4ee7c872ff',
 'synmem_paper/evidence/implementation/syndrome.py':'7ef661ab5d6eaa5de735b8ba0841c240e7a2b16257408af7371ac8162de39e08'}
for p,h in EXPECTED.items():
    if hashlib.sha256((ENGINE/p).read_bytes()).hexdigest()!=h: raise RuntimeError('Original engine hash mismatch: '+p)
sys.path.insert(0,str(ENGINE/'synmem_experiments'))
from v2.engine import DurableStore, WideIBLT, record, digest
METHODS=('fixed_native','fixed_batch','adaptive_iblt','manifest_batch','verified_full','adaptive_manifest')
LADDER=(58,232,928,3712)
MAX_FRAME=256*1024*1024
class Refusal(Exception): pass

def encode(x): return json.dumps(x,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def send(sock,obj):
    b=encode(obj)
    if len(b)>MAX_FRAME: raise ValueError('frame too large')
    data=struct.pack('!I',len(b))+b
    sock.sendall(data)
    return len(data)
def receive(sock):
    def read(n):
        b=bytearray()
        while len(b)<n:
            chunk=sock.recv(min(n-len(b),65536))
            if not chunk: raise EOFError('socket closed')
            b.extend(chunk)
        return b
    n=struct.unpack('!I',read(4))[0]
    if n>MAX_FRAME: raise ValueError('frame too large')
    return json.loads(read(n)),n+4
def b64(b): return base64.b64encode(b).decode('ascii')
def valid_map(m,cert):
    return all(DurableStore.valid(k,b) for k,b in m.items()) and digest(m).hex()==cert
def decode(sketch,observed):
    t=WideIBLT.deserialize(base64.b64decode(sketch,validate=True))
    return t.subtract(WideIBLT.from_keys(observed,t.m,t.k,t.seed)).list_entries()

class Client:
    def __init__(self,port,rtt_ms,blocked=False):
        self.sock=socket.create_connection(('127.0.0.1',port),timeout=300)
        self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.rtt_ms=rtt_ms; self.blocked=blocked
        self.ops=[]; self.tx=self.rx=self.rounds=0; self.server_ms=0.; self.sketch_bytes=0
    def close(self): self.sock.close()
    def call(self,op,**kw):
        self.rounds+=1
        start=time.perf_counter(); before=self.tx+self.rx
        self.tx+=send(self.sock,{'op':op,'delay_ms':self.rtt_ms,'blocked':self.blocked,**kw})
        reply,n=receive(self.sock); self.rx+=n
        self.server_ms+=float(reply['server_ms'])
        self.ops.append(dict(op=op,ms=(time.perf_counter()-start)*1000,bytes=self.tx+self.rx-before,server_ms=float(reply['server_ms'])))
        if not reply['ok']: raise Refusal(reply['error'])
        if op=='meta' and 'sketch' in reply['data']: self.sketch_bytes+=len(base64.b64decode(reply['data']['sketch']))
        if op=='sketch': self.sketch_bytes+=len(base64.b64decode(reply['data']['sketch']))
        return reply['data']

class Authority:
    """Read-only SQLite snapshot on a real loopback TCP connection. No arbitrary SQL."""
    def __init__(self,path,official_bridge=None,mini=None):
        self.official_bridge=official_bridge
        self.mini=mini; self.setup_metrics={}
        self.bandwidth_mbps=None
        self.path=path; self.ready=threading.Event(); self.stop=threading.Event(); self.error=None
        self.listener=socket.socket(); self.listener.bind(('127.0.0.1',0)); self.listener.listen()
        self.listener.settimeout(.2); self.port=self.listener.getsockname()[1]
        self.thread=threading.Thread(target=self.serve,daemon=True); self.thread.start()
        if not self.ready.wait(30): raise RuntimeError('server startup timeout')
        if self.error: raise RuntimeError(self.error)
    def close(self):
        self.stop.set(); self.thread.join(5); self.listener.close()
        if self.thread.is_alive(): raise RuntimeError('server did not stop')
    def serve(self):
        try:
            db=sqlite3.connect(self.path)
            ep,side,cert=db.execute('SELECT epoch,side,cert FROM meta WHERE id=1').fetchone()
            keys=sorted(int(r[0]) for r in db.execute('SELECT key FROM current'))
            from merkle import Tree
            start_tree=time.perf_counter(); tree=Tree(keys)
            self.setup_metrics["merkle_build_ms"]=(time.perf_counter()-start_tree)*1000
            from cost_policy import count_sketch, difference_estimate, initial_size, choose_initial
            authority_sketch=count_sketch(keys)
            from deferred_policy import count_sketch as deferred_sketch, estimate as deferred_estimate, next_symbols, choose_prefix
            deferred_sketches={k:deferred_sketch(keys,k) for k in (32,128)}
            # Exact byte quotes for our own trusted, fixed-shape framing.
            # Compute at snapshot setup, report setup separately.
            def reply_size(data):
                return 4+len(encode({'ok':True,'data':data,'server_ms':'0'*20}))
            manifest_frame=reply_size([str(k) for k in keys])
            sketch_frames={str(m):reply_size({'sketch':'A'*(4*((16+16*m+2)//3))}) for m in LADDER}
            # fixed sidecar is committed and prebuilt, larger sketches rebuilt per request.
            # Warm snapshot read; excluded from per-recovery timing for all arms.
            for _ in db.execute('SELECT key,body FROM current'): pass
            self.ready.set()
            while not self.stop.is_set():
                try: sock,_=self.listener.accept()
                except socket.timeout: continue
                with sock:
                    sock.settimeout(300); sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                    slot_rows=None;stream=None
                    deferred_spent=0;deferred_cap=0;deferred_count=None;deferred_d=None;deferred_estimated=False;deferred_done=False
                    while True:
                        try: req,request_bytes=receive(sock)
                        except (EOFError,ConnectionResetError): break
                        start=time.perf_counter()
                        try:
                            op=req['op']
                            if req['blocked'] and op in ('fetch','full','index'): raise Refusal('authority payload reads blocked')
                            if op=='meta':
                                data={'epoch':ep,'cert':cert.hex(),'count':len(keys),'manifest_frame':manifest_frame,'sketch_frames':sketch_frames}
                                if req['fixed']: data['sketch']=b64(side)
                                if req.get('merkle'): data['merkle_root']=tree.nodes[1].hex()
                                if req.get('stream'):
                                    g=abs(len(keys)-req['valid_count'])
                                    mode=req.get('controller','')
                                    cost_aware=mode in ('cost','combined')
                                    d=g
                                    if mode in ('estimate','combined'):
                                        d=difference_estimate(authority_sketch,req['estimate_sketch'],g,len(keys)+req['valid_count'])
                                    n=initial_size(d)
                                    manifest_req={'op':'manifest','delay_ms':req['delay_ms'],'blocked':req['blocked']}
                                    mq=4+len(encode(manifest_req))+manifest_frame
                                    cap=2*mq if cost_aware or mode=='cap_only' else mq//2
                                    if mode:
                                        data.update(estimate=d,explore_cap=cap)
                                    data['prefix_n']=n
                                    data['prefix']='A'*(4*((CELL.size*n+2)//3))
                                    if cost_aware:
                                        n=choose_initial(d,mq,req['delay_ms'],self.bandwidth_mbps,request_bytes+reply_size(data))
                                    if not n or (req['capped'] and request_bytes+reply_size(data)>cap):
                                        data['prefix_n']=0;data['prefix']=''
                                    else:
                                        if req.get('official'):
                                            if self.official_bridge is None:raise ValueError('official bridge required')
                                            from official import OfficialEncoder
                                            stream=OfficialEncoder(keys,self.official_bridge)
                                        else:stream=Encoder(keys)
                                        data['prefix']=b64(stream.take(n))
                                    if mode=='cap_only':
                                        deferred_count=req['valid_count'];deferred_cap=cap
                                        deferred_d=g;deferred_estimated=False;deferred_done=False
                                        deferred_spent=request_bytes+reply_size(data) if data['prefix_n'] else 0
                            elif op=='deferred_next':
                                offset=req['offset']
                                if stream is None or stream.index!=offset or deferred_count is None or deferred_done:
                                    raise ValueError('invalid deferred stream')
                                if 'estimate_sketch' in req:
                                    width=req['buckets']
                                    if deferred_estimated or width not in deferred_sketches:raise ValueError('invalid repeated sketch')
                                    deferred_d=deferred_estimate(deferred_sketches[width],req['estimate_sketch'],abs(len(keys)-deferred_count),len(keys)+deferred_count)
                                    deferred_estimated=True
                                n=next_symbols(offset,deferred_d)
                                manifest_cost=request_bytes+manifest_frame+len(encode({'route':'manifest','estimate':deferred_d,'ids':[]}))-2
                                data={'route':'prefix','estimate':deferred_d,'symbols':n,'prefix':'A'*(4*((CELL.size*n+2)//3))}
                                quoted=request_bytes+reply_size(data)
                                if choose_prefix(quoted,manifest_cost,deferred_spent,deferred_cap,n,req['delay_ms'],self.bandwidth_mbps):
                                    data['prefix']=b64(stream.take(n))
                                    if request_bytes+reply_size(data)!=quoted:raise RuntimeError('deferred quote mismatch')
                                    deferred_spent+=quoted
                                else:
                                    data={'route':'manifest','estimate':deferred_d,'ids':[str(k) for k in keys]};deferred_done=True
                                    if request_bytes+reply_size(data)!=manifest_cost:raise RuntimeError('deferred manifest quote mismatch')
                            elif op=='extend':
                                n=req['symbols'];offset=req['offset']
                                if stream is None or stream.index!=offset: raise ValueError('prefix offset mismatch')
                                data={'prefix':b64(stream.take(n))}
                            elif op=='sketch':
                                m=req['cells']
                                if m not in LADDER: raise ValueError('invalid size')
                                data={'sketch':b64(side if m==58 else WideIBLT.from_keys(keys,m).serialize())}
                            elif op=='merkle_hashes':
                                indices=req['indices']
                                if not all(1<=i<len(tree.nodes) for i in indices):raise ValueError('invalid Merkle nodes')
                                data=tree.hashes(indices)
                            elif op=='merkle_leaves':
                                indices=req['indices']
                                if not all(0<=i<len(tree.buckets) for i in indices):raise ValueError('invalid Merkle leaves')
                                data=tree.leaves(indices)
                            elif op=='mini':
                                cap=req['capacity']
                                if cap not in (16,64,256,1024):raise ValueError('invalid capacity')
                                if self.mini is None:raise RuntimeError('missing native minisketch')
                                data={'sketch':b64(self.mini.sketch(keys,cap))}
                            elif op in ('slot_summary','slot_inventory'):
                                from slot import server,label
                                if req['w'] not in (16,32,64,128,256,512,1024,2048):raise ValueError('invalid width')
                                if slot_rows is None:
                                    slot_rows=[(label(x),int(k)) for x,k in db.execute('SELECT slot,key FROM current')]
                                data=server(slot_rows,req['w'],req['nodes'],req['mode'],op=='slot_inventory')
                            elif op=='manifest': data=[str(k) for k in keys]
                            elif op=='fetch':
                                ids=req['ids']
                                if len(ids)>len(keys): raise ValueError('too many ids')
                                out={}
                                # batch native ledger lookup; one frame, bounded SQL statements
                                for i in range(0,len(ids),500):
                                    part=ids[i:i+500]
                                    for k,b in db.execute('SELECT key,body FROM ledger WHERE key IN ('+','.join('?' for _ in part)+')',part):
                                        out[k]=b
                                data=out
                            elif op=='index': data=[list(r) for r in db.execute('SELECT key,body FROM current ORDER BY key')]
                            elif op=='full':
                                data=[list(r) for r in db.execute('SELECT slot,key,body FROM ledger ORDER BY seq')]
                            else: raise ValueError('unknown operation')
                            reply={'ok':True,'data':data}
                        except Refusal as e: reply={'ok':False,'error':str(e)}
                        reply['server_ms']=f'{(time.perf_counter()-start)*1000:020.6f}'
                        if len(reply['server_ms'])!=20: raise RuntimeError('timing field length exceeded')
                        # Actual elapsed delay; one additional configured RTT per RPC, not a WAN measurement.
                        delay=req['delay_ms']/1000
                        if self.bandwidth_mbps is not None:
                            delay+=(request_bytes+4+len(encode(reply)))*8/(self.bandwidth_mbps*1_000_000)
                        if delay:time.sleep(delay)
                        send(sock,reply)
            db.close()
        except Exception as e:
            self.error=repr(e); self.ready.set()

def fetch(ch,missing,batch):
    out={}
    for group in ([sorted(missing)] if batch else [[k] for k in sorted(missing)]):
        if not group: continue
        got={int(k):b for k,b in ch.call('fetch',ids=[str(k) for k in group]).items()}
        if set(got)!=set(group): raise Refusal('incomplete payload response')
        out.update(got)
    return out

def manifest(ch,base):
    ids=set(map(int,ch.call('manifest')))
    candidate={k:b for k,b in base.items() if k in ids}
    candidate.update(fetch(ch,ids-candidate.keys(),True))
    return candidate

def full(ch):
    latest={}
    for slot,k,b in ch.call('full'):
        if k is None: latest.pop(slot,None)
        elif DurableStore.valid(int(k),b) and json.loads(b)['slot']==slot: latest[slot]=(int(k),b)
        else: raise Refusal('invalid ledger body')
    return dict(latest.values())

def hybrid_next(n,gap,rtt,attempted):
    """Preregistered rule, no ground-truth difference or workload label.
    Count gap is a lower bound, not an estimate of same-cardinality replacement.
    20 B per decimal ID + quotes/comma ~ conservative manifest size proxy.
    Only retry once after a failed peel at <=20ms. Never buy a sketch larger than
    the manifest proxy; choose smallest ladder tier >= 3*gap when possible."""
    remaining=[m for m in LADDER if m not in attempted and (not attempted or m>attempted[-1])]
    if attempted and (rtt>20 or len(attempted)>=2): return None
    for m in remaining:
        if (m==58 and gap<=32 or m>=3*gap) and (m==58 or (16+16*m)*4/3 < 20*n):
            return m
    return None

def recover(ch,observed,method,hybrid_policy=hybrid_next):
    stats={'path':'','attempted_cells':[],'decode_failures':0,'fallback':False,'reason':''}
    try:
        sparse=method in ('fixed_native','fixed_batch','adaptive_iblt','adaptive_manifest')
        meta=ch.call('meta',fixed=sparse); cert=meta['cert']
        base={k:b for k,b in observed.items() if DurableStore.valid(k,b)}
        # shared clean-cache short-circuit after protected metadata read
        if valid_map(base,cert): stats['path']='already_exact'; return base,stats
        if method=='manifest_batch':
            candidate=manifest(ch,base); stats['path']='manifest'
        elif method=='verified_full':
            candidate=full(ch); stats['path']='full'
        else:
            candidate=None
            gap=abs(meta['count']-len(base))
            while True:
                used=stats['attempted_cells']
                if method=='adaptive_manifest': m=hybrid_policy(meta['count'],gap,ch.rtt_ms,used)
                elif method=='adaptive_iblt': m=LADDER[len(used)] if len(used)<len(LADDER) else None
                else: m=58 if not used else None
                if m is None: break
                used.append(m)
                sketch=meta['sketch'] if m==58 else ch.call('sketch',cells=m)['sketch']
                dec=decode(sketch,base)
                if not dec['success']:
                    stats['decode_failures']+=1; continue
                try:
                    extra=set(dec['extra']); trial={k:b for k,b in base.items() if k not in extra}
                    trial.update(fetch(ch,dec['missing'],method!='fixed_native'))
                except Refusal: break
                if valid_map(trial,cert):
                    stats['path']='sparse'; return trial,stats
                # decoded but invalid proposal: do not publish or continue fetching guessed IDs
                stats['decode_failures']+=1; break
            stats['fallback']=True
            if method=='adaptive_manifest':
                stats['path']='manifest_fallback'; candidate=manifest(ch,base)
            else:
                stats['path']='full_fallback'; candidate=full(ch)
        if not valid_map(candidate,cert): raise Refusal('release gate rejected candidate')
        return candidate,stats
    except Refusal as e:
        stats['reason']=str(e); return None,stats

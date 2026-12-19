"""Framed TCP benchmark protocol. Trusted isolated lab only; not production security."""
import base64,json,socket,struct,time,hashlib,platform,uuid,statistics
MAX_FRAME=256*1024*1024
CHUNK=65536

def host_id():
    return hashlib.sha256(f'{platform.node()}|{uuid.getnode()}'.encode()).hexdigest()[:20]

def enc(x):
    if isinstance(x,(bytes,bytearray,memoryview)):return {'__blob__':base64.b64encode(x).decode('ascii')}
    raise TypeError(type(x).__name__)

def dec(x):
    if set(x)=={'__blob__'}:return base64.b64decode(x['__blob__'],validate=True)
    return x

class Channel:
    def __init__(self,sock):
        self.sock=sock;self.reset();self.profile={'rtt_ms':0,'mbps':0}
        self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
    def reset(self):self.tx=0;self.rx=0;self.rounds=0;self.server_ms=0.0
    def send(self,obj):
        payload=json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False,default=enc).encode()
        if len(payload)>MAX_FRAME:raise ValueError('frame exceeds cap')
        data=struct.pack('!I',len(payload))+payload
        delay=self.profile['rtt_ms']/2000
        if delay:time.sleep(delay)
        rate=self.profile['mbps']*1_000_000/8
        start=time.perf_counter()
        for i in range(0,len(data),CHUNK):
            chunk=memoryview(data)[i:i+CHUNK]
            if rate:
                wait=start+(i+len(chunk))/rate-time.perf_counter()
                if wait>0:time.sleep(wait)
            while chunk:
                n=self.sock.send(chunk)
                if n<=0:raise ConnectionError('socket closed during send')
                self.tx+=n;chunk=chunk[n:]
    def read_exact(self,n):
        out=bytearray()
        while len(out)<n:
            b=self.sock.recv(min(CHUNK,n-len(out)))
            if not b:raise EOFError('connection closed during receive')
            self.rx+=len(b);out.extend(b)
        return bytes(out)
    def recv(self):
        n=struct.unpack('!I',self.read_exact(4))[0]
        if n>MAX_FRAME:raise ValueError('frame exceeds cap')
        return json.loads(self.read_exact(n).decode(),object_hook=dec)
    def call(self,op,**args):
        self.rounds+=1;self.send({'op':op,**args});r=self.recv()
        if not isinstance(r,dict) or not r.get('ok'):raise RuntimeError(f'remote {r.get("error","invalid response") if isinstance(r,dict) else "invalid response"}')
        self.server_ms+=float(r.get('server_ms',0));return r['data']

# No arbitrary SQL travels over the network.
QUERIES={
 'SELECT epoch,side,cert FROM meta WHERE id=1':'meta',
 'SELECT slot,key,body FROM ledger ORDER BY seq':'ledger',
 'SELECT key,body FROM current':'index',
 'SELECT body FROM ledger WHERE key=? LIMIT 1':'lookup_ledger',
 'SELECT epoch,cert FROM meta WHERE id=1':'meta_cert',
 'SELECT key FROM current':'manifest',
 'SELECT body FROM current WHERE key=?':'lookup_current',
}
class Cursor:
    def __init__(self,rows):self.rows=iter(rows)
    def fetchone(self):return next(self.rows,None)
    def fetchall(self):return list(self.rows)
    def fetchmany(self,n=1):
        import itertools
        return list(itertools.islice(self.rows,n))
    def __iter__(self):return self.rows

class RemoteDB:
    def __init__(self,ch):self.ch=ch
    def execute(self,sql,args=()):
        key=' '.join(sql.split())
        if key not in QUERIES:raise ValueError(f'unsupported native SQL query: {key}')
        return Cursor([tuple(r) for r in self.ch.call('query',query=QUERIES[key],params=list(args))])

METHODS=('synmem_native','verified_full_native','verified_index_native','manifest_seq','manifest_batch','inventory_batch')

def scenarios(cfg):
    profiles=cfg['profiles'];out=set()
    for w in cfg['workloads']:
        for n in w['records']:
            for p in w['payload_bytes']:
                if n*(p+100)>125_000_000:raise ValueError('snapshot exceeds configured safety limit')
                for d in w['differences']:
                    if d<0 or d>n:raise ValueError('invalid difference')
                    for prof in w['profiles']:
                        if prof not in profiles:raise ValueError('unknown profile')
                        out.add((n,p,d,prof))
    return sorted(out)

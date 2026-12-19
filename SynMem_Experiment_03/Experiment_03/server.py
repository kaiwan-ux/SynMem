"""Original SQLite authority served through a fixed-operation TCP bridge."""
import argparse,json,os,platform,socketserver,tempfile,time,traceback,hmac
from pathlib import Path
from protocol import Channel,QUERIES,scenarios,host_id
from native import load_engine
from workload import make_values,make_target,certificate

SQL={v:k for k,v in QUERIES.items()}

class Authority:
    def __init__(self,Store,allowed,base):
        self.Store=Store;self.allowed=allowed;self.base=base;self.store=None;self.tmp=None;self.key=None;self.details={}
    def close(self):
        if self.store:self.store.close()
        self.store=None
        if self.tmp:self.tmp.cleanup()
        self.tmp=None;self.key=None
    def setup(self,n,p):
        if (n,p) not in self.allowed:raise ValueError('snapshot not permitted by server config')
        if self.key==(n,p):return self.details
        self.close()
        self.tmp=tempfile.TemporaryDirectory(prefix='e03_authority_',dir=self.base)
        self.store=self.Store(str(Path(self.tmp.name)/'authority.sqlite'))
        start=time.perf_counter();vals=make_values(n,p);target=make_target(vals);self.store.update('init',vals)
        db=self.store.db
        plan=db.execute('EXPLAIN QUERY PLAN SELECT body FROM current WHERE key=?',('0',)).fetchall()
        added=not any('SEARCH' in str(r[-1]).upper() for r in plan)
        if added:
            db.execute('CREATE INDEX e03_current_key_lookup ON current(key)');db.commit()
            plan=db.execute('EXPLAIN QUERY PLAN SELECT body FROM current WHERE key=?',('0',)).fetchall()
        if not any('SEARCH' in str(r[-1]).upper() for r in plan):raise RuntimeError('manifest point lookup not indexed')
        actual={int(k):b for k,b in db.execute('SELECT key,body FROM current')}
        epoch,sketch,cert=db.execute(SQL['meta']).fetchone()
        if actual!=target or bytes(cert)!=certificate(target):raise RuntimeError('original state/commit mismatch')
        self.details={'records':n,'payload_bytes':p,'epoch':epoch,'certificate_hex':bytes(cert).hex(),'target_body_bytes':sum(len(b.encode()) for b in target.values()),'setup_ms':(time.perf_counter()-start)*1000,'manifest_index_added':added,'manifest_query_plan':plan}
        self.key=(n,p);return self.details
    def operation(self,op,req):
        if op=='setup':return self.setup(int(req['records']),int(req['payload_bytes']))
        if op=='ping':return 'pong'
        if op=='bulk_probe':return 'x'*262144
        if self.store is None:raise RuntimeError('setup required')
        db=self.store.db
        if op=='query':
            q=req['query'];params=req.get('params',[])
            if q not in SQL:raise ValueError('unknown query')
            if q in ('lookup_ledger','lookup_current'):
                if len(params)!=1 or not str(params[0]).isdigit():raise ValueError('invalid identifier parameter')
            elif params:raise ValueError('unexpected params')
            return db.execute(SQL[q],tuple(params)).fetchall()
        if op=='manifest_batch':
            epoch,cert=db.execute(SQL['meta_cert']).fetchone()
            return {'epoch':epoch,'cert':cert,'keys':[k for (k,) in db.execute(SQL['manifest'])]}
        if op=='fetch_batch':
            keys=req['keys']
            if not isinstance(keys,list) or len(keys)>4096 or len(set(keys))!=len(keys):raise ValueError('bad key batch')
            epoch,cert=db.execute(SQL['meta_cert']).fetchone()
            if epoch!=req['epoch'] or bytes(cert).hex()!=req['cert_hex']:raise RuntimeError('snapshot changed')
            rows=[]
            for k in keys:
                if not str(k).isdigit():raise ValueError('invalid key')
                row=db.execute(SQL['lookup_current'],(str(k),)).fetchone()
                if row is None:raise RuntimeError('missing batch key')
                rows.append([k,row[0]])
            return {'epoch':epoch,'cert':cert,'rows':rows}
        if op=='inventory_batch':
            epoch,cert=db.execute(SQL['meta_cert']).fetchone()
            return {'epoch':epoch,'cert':cert,'rows':db.execute(SQL['index']).fetchall()}
        raise ValueError('operation not permitted')

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        s=self.server;self.request.settimeout(300);ch=Channel(self.request)
        try:
            hello=ch.recv()
            if hello.get('op')!='hello' or not hmac.compare_digest(str(hello.get('token','')),s.token):
                ch.send({'ok':False,'error':'authentication failed'});return
            profile_name=hello['profile']
            if profile_name not in s.profiles:raise ValueError('unknown profile')
            ch.send({'ok':True,'data':{'server_host':host_id(),'server_platform':platform.platform(),'server_python':platform.python_version(),'server_sqlite':__import__('sqlite3').sqlite_version,'source_sha256':s.hashes,'profile':s.profiles[profile_name],'peer_ip':self.client_address[0]},'server_ms':0})
            ch.profile=s.profiles[profile_name]
            while True:
                req=ch.recv();start=time.perf_counter_ns()
                try:data=s.authority.operation(req['op'],req)
                except Exception as e:
                    ch.send({'ok':False,'error':f'{type(e).__name__}: {e}'});return
                ms=(time.perf_counter_ns()-start)/1e6
                ch.send({'ok':True,'data':data,'server_ms':ms})
        except (EOFError,ConnectionError,TimeoutError):return
        except Exception:
            traceback.print_exc()
            try:ch.send({'ok':False,'error':'server protocol error'})
            except Exception:pass

class Server(socketserver.TCPServer):
    allow_reuse_address=True

def main():
    p=argparse.ArgumentParser();p.add_argument('--project-root',required=True);p.add_argument('--config',required=True);p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8765);p.add_argument('--db-dir',default=None);p.add_argument('--allow-source-change',action='store_true');a=p.parse_args()
    token=os.environ.get('E03_TOKEN','')
    if len(token)<16:p.error('Set E03_TOKEN to a private shared random string (at least 16 characters). Trusted lab only.')
    cfg=json.loads(Path(a.config).read_text());Store,hashes,diffs=load_engine(a.project_root,a.allow_source_change)
    allowed={(n,p) for n,p,_,_ in scenarios(cfg)}
    au=Authority(Store,allowed,a.db_dir)
    try:
        with Server((a.host,a.port),Handler) as s:
            s.token=token;s.profiles=cfg['profiles'];s.hashes=hashes;s.authority=au
            print(f'E03 authority serving {a.host}:{a.port}; source changes: {diffs}; Ctrl+C to stop',flush=True)
            s.serve_forever()
    finally:au.close()
if __name__=='__main__':main()

"""Original SQLite engine integration, based on the E01 parity test API."""
import hashlib,importlib,sys,time
from pathlib import Path
from collections import Counter
from workload import valid,certificate

EXPECTED={
 'synmem_experiments/v2/engine.py':'d7568caccae1731bdbfcd2395f79874c95a6b64cf09374b215580277a8fbb423',
 'synmem_experiments/prototype.py':'c34bcf2a52d80c59049bdf11f4454fb01e25b4c27a11b31b61daef4ee7c872ff',
 'synmem_paper/evidence/implementation/syndrome.py':'7ef661ab5d6eaa5de735b8ba0841c240e7a2b16257408af7371ac8162de39e08'}
METHODS=('synmem','verified_full','verified_index','manifest_fetch')

def load_engine(root,allow_change=False):
    root=Path(root).resolve()
    actual={}
    for rel,want in EXPECTED.items():
        p=root/rel
        if not p.is_file(): raise FileNotFoundError(f'Required original source missing: {p}')
        actual[rel]=hashlib.sha256(p.read_bytes()).hexdigest()
    mismatches=[p for p,v in actual.items() if v!=EXPECTED[p]]
    if mismatches and not allow_change: raise RuntimeError(f'Source differs from E01: {mismatches}; inspect before using --allow-source-change')
    sys.path.insert(0,str(root/'synmem_experiments'))
    module=importlib.import_module('v2.engine')
    if Path(module.__file__).resolve()!=root/'synmem_experiments/v2/engine.py': raise RuntimeError('Unexpected imported engine')
    return module.DurableStore,actual,mismatches

class Meter:
    """Logical data delivered to Python, never physical disk/network bytes."""
    def __init__(self): self.c=Counter(); self.queries=Counter()
    def row(self,row,description):
        if row is None:return
        self.c['sql_rows']+=1
        for col,val in zip(description,row):
            name=col[0].lower()
            if val is None: continue
            if isinstance(val,str): size=len(val.encode('utf-8')); self.c['sql_text_bytes']+=size
            elif isinstance(val,(bytes,bytearray,memoryview)):size=len(val);self.c['sql_blob_bytes']+=size
            elif isinstance(val,(int,float)):size=len(str(val).encode());self.c['sql_scalar_decimal_bytes']+=size
            else: raise TypeError(f'Unexpected SQL type {type(val)}')
            self.c['sql_logical_bytes']+=size
            if name=='body': self.c['body_bytes']+=size
            elif name=='side': self.c['sketch_bytes']+=size
            elif name=='cert': self.c['certificate_bytes']+=size
            elif name=='key': self.c['identifier_bytes']+=size
            else:self.c['other_bytes']+=size

class Cursor:
    def __init__(self,c,m): self.c=c;self.m=m
    def __getattr__(self,n):return getattr(self.c,n)
    def execute(self,sql,args=()):
        self.m.queries[' '.join(sql.split())]+=1; self.m.c['sql_queries']+=1
        self.c.execute(sql,args); return self
    def fetchone(self):
        row=self.c.fetchone();self.m.row(row,self.c.description);return row
    def fetchmany(self,*args):
        rows=self.c.fetchmany(*args)
        for r in rows:self.m.row(r,self.c.description)
        return rows
    def fetchall(self):
        rows=self.c.fetchall()
        for r in rows:self.m.row(r,self.c.description)
        return rows
    def __iter__(self):return self
    def __next__(self):
        row=next(self.c);self.m.row(row,self.c.description);return row
    def __enter__(self):return self
    def __exit__(self,*args):self.c.close()

class Connection:
    def __init__(self,c,m):self.c=c;self.m=m
    def execute(self,sql,args=()):
        self.m.queries[' '.join(sql.split())]+=1; self.m.c['sql_queries']+=1
        return Cursor(self.c.execute(sql,args),self.m)
    def cursor(self,*args,**kwargs):return Cursor(self.c.cursor(*args,**kwargs),self.m)
    def __getattr__(self,n):return getattr(self.c,n)

def manifest_fetch(store,carried):
    """Additional exact baseline: full current-ID manifest + selective payloads.
    Independent explicit gate uses the same canonicalization & certificate definition.
    Authority is trusted, writer paused, and all reads use the same committed epoch.
    """
    epoch,cert=store.db.execute('SELECT epoch,cert FROM meta WHERE id=1').fetchone()
    cache={k:b for k,b in carried.items() if valid(k,b)}
    # Keep native key type for parameter binding.
    manifest={int(row[0]):row[0] for row in store.db.execute('SELECT key FROM current')}
    candidate={k:b for k,b in cache.items() if k in manifest}
    for k in sorted(manifest.keys()-candidate.keys()):
        row=store.db.execute('SELECT body FROM current WHERE key=?',(manifest[k],)).fetchone()
        if row is None: raise RuntimeError('Manifest entry disappeared')
        candidate[k]=row[0]
    if not all(valid(k,b) for k,b in candidate.items()) or certificate(candidate)!=bytes(cert):
        return None,{'path':'manifest_refusal','fallback':False,'decode_success':None}
    return candidate,{'path':'manifest','fallback':False,'decode_success':None}

def recover(store,method,observed):
    if method=='manifest_fetch':return manifest_fetch(store,observed)
    mode={'synmem':'verified','verified_full':'scan','verified_index':'indexed'}[method]
    return store.recover(observed,mode)

def measured(store,method,observed):
    original=store.db
    # Cache input copies and instrumentation are excluded from primary elapsed time.
    carried=dict(observed); start=time.perf_counter_ns()
    candidate,stats=recover(store,method,carried); elapsed=(time.perf_counter_ns()-start)/1e6
    meter=Meter()
    try:
        store.db=Connection(original,meter)
        metered,mstats=recover(store,method,dict(observed))
    finally: store.db=original
    if candidate!=metered or bool(stats.get('fallback'))!=bool(mstats.get('fallback')):
        raise RuntimeError('Timed and instrumented recovery disagree')
    return candidate,stats,elapsed,meter

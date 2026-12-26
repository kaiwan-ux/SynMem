"""Experimental v2: validated wire format and durable, content-checked state."""
import hashlib
import json
import sqlite3
import struct
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prototype import IBLT as OriginalIBLT, digest

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)

def record(slot,value):
    text=canonical({'slot':str(slot),'value':value})
    key=int.from_bytes(hashlib.blake2b(text.encode(),digest_size=8,person=b'SynMemV2').digest(),'big') or 1
    return key,text

class WideIBLT(OriginalIBLT):
    MAGIC=b'SYN2'
    def __init__(self,cells=58,hash_functions=3,seed=91027):
        if not 3<=cells<=65535 or not 1<=hash_functions<=min(cells,255):
            raise ValueError('Invalid cell/hash configuration')
        if not 0<=seed<2**64:
            raise ValueError('Invalid seed')
        super().__init__(cells,hash_functions,seed)
    def serialize(self):
        if any(not -(2**31)<=c.count<2**31 for c in self.cells):
            raise OverflowError('int32 cell count overflow')
        return struct.pack('>4sHBBQ',self.MAGIC,self.m,self.k,2,self.seed)+b''.join(
            struct.pack('>iQI',c.count,c.key_xor,c.hash_xor) for c in self.cells)
    @classmethod
    def deserialize(cls,data):
        if len(data)<16:
            raise ValueError('Truncated header')
        magic,m,k,version,seed=struct.unpack('>4sHBBQ',data[:16])
        if magic!=cls.MAGIC or version!=2 or len(data)!=16+16*m:
            raise ValueError('Invalid version or length')
        out=cls(m,k,seed)
        for c,values in zip(out.cells,struct.iter_unpack('>iQI',data[16:])):
            c.count,c.key_xor,c.hash_xor=values
        return out

class IntegrityError(RuntimeError):
    pass

class DurableStore:
    """Trusted single-writer store. Recovery never receives evaluator target state."""
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS events(epoch INTEGER PRIMARY KEY, event_id TEXT UNIQUE, changes TEXT);
        CREATE TABLE IF NOT EXISTS ledger(seq INTEGER PRIMARY KEY, epoch INTEGER, slot TEXT, key TEXT, body TEXT);
        CREATE INDEX IF NOT EXISTS ledger_key ON ledger(key);
        CREATE TABLE IF NOT EXISTS current(slot TEXT PRIMARY KEY,key TEXT,body TEXT);
        CREATE TABLE IF NOT EXISTS meta(id INTEGER PRIMARY KEY CHECK(id=1),epoch INTEGER,side BLOB,cert BLOB);
        """)
    def close(self):
        self.db.close()
    def update(self,event_id,changes,expected_epoch=None,hook=None):
        """changes is slot -> value; None deletes. Replays are idempotent, conflicting replay refused."""
        changes={str(k):v for k,v in changes.items()}
        encoded=canonical(changes)
        with self.db:
            old_event=self.db.execute('SELECT changes FROM events WHERE event_id=?',(event_id,)).fetchone()
            if old_event:
                if old_event[0]!=encoded:
                    raise IntegrityError('Conflicting event replay')
                return False
            meta=self.db.execute('SELECT epoch,side FROM meta WHERE id=1').fetchone()
            epoch,table=(meta[0],WideIBLT.deserialize(meta[1])) if meta else (0,WideIBLT())
            if expected_epoch is not None and epoch!=expected_epoch:
                raise IntegrityError('Stale writer epoch')
            for slot,value in sorted(changes.items()):
                old=self.db.execute('SELECT key FROM current WHERE slot=?',(slot,)).fetchone()
                if old:
                    table.add(int(old[0]),-1)
                if value is None:
                    self.db.execute('DELETE FROM current WHERE slot=?',(slot,))
                    self.db.execute('INSERT INTO ledger(epoch,slot,key,body) VALUES (?,?,NULL,NULL)',(epoch+1,slot))
                else:
                    key,body=record(slot,value)
                    same=self.db.execute('SELECT body FROM ledger WHERE key=? LIMIT 1',(str(key),)).fetchone()
                    if same and same[0]!=body:
                        raise IntegrityError('64-bit record identity collision')
                    table.add(key)
                    self.db.execute('INSERT OR REPLACE INTO current VALUES (?,?,?)',(slot,str(key),body))
                    self.db.execute('INSERT INTO ledger(epoch,slot,key,body) VALUES (?,?,?,?)',(epoch+1,slot,str(key),body))
            keys={int(r[0]) for r in self.db.execute('SELECT key FROM current')}
            self.db.execute('INSERT INTO events VALUES (?,?,?)',(epoch+1,event_id,encoded))
            self.db.execute('INSERT OR REPLACE INTO meta VALUES (1,?,?,?)',(epoch+1,table.serialize(),digest(keys)))
            if hook:
                hook('before_commit')
        if hook:
            hook('after_commit')
        return True
    @staticmethod
    def valid(key,body):
        try:
            obj=json.loads(body)
            return set(obj)=={'slot','value'} and record(obj['slot'],obj['value'])==(key,body)
        except (ValueError,TypeError,KeyError,OverflowError):
            return False
    def recover(self,observed,mode='verified'):
        if mode not in ('raw','verified','scan','indexed'):
            raise ValueError(mode)
        meta=self.db.execute('SELECT epoch,side,cert FROM meta WHERE id=1').fetchone()
        if meta is None:
            raise IntegrityError('Uninitialized store')
        epoch,side,cert=meta
        stats=dict(epoch=epoch,sql_queries=1,rows_returned=1,payload_bytes=0,
                   fallback=False,decode_success=False,invalid_payloads=0,verified=False)
        # Drop corrupt carried records before reconciliation; do not trust their claimed IDs.
        candidate={}
        for key,body in observed.items():
            if self.valid(key,body):
                candidate[key]=body
            else:
                stats['invalid_payloads']+=1
        def read(query,args=()):
            stats['sql_queries']+=1
            for row in self.db.execute(query,args):
                stats['rows_returned']+=1
                stats['payload_bytes']+=sum(len(x.encode()) for x in row if isinstance(x,str))
                yield row
        if mode in ('raw','verified'):
            table=WideIBLT.deserialize(side)
            observed_table=WideIBLT.from_keys(candidate,table.m,table.k,table.seed)
            dec=table.subtract(observed_table).list_entries()
            stats['decode_success']=dec['success']
            if dec['success']:
                tentative=dict(candidate)
                for key in dec['extra']:
                    tentative.pop(key,None)
                for key in dec['missing']:
                    got=list(read('SELECT body FROM ledger WHERE key=? LIMIT 1',(str(key),)))
                    if not got or not self.valid(key,got[0][0]):
                        break
                    tentative[key]=got[0][0]
                else:
                    candidate=tentative
        elif mode=='indexed':
            candidate={}
            for key,body in read('SELECT key,body FROM current'):
                if not self.valid(int(key),body):
                    raise IntegrityError('Corrupt current index payload')
                candidate[int(key)]=body
        stats['verified']=digest(candidate)==cert
        if mode!='raw' and not stats['verified']:
            stats['fallback']=True
            latest={}
            for slot,key,body in read('SELECT slot,key,body FROM ledger ORDER BY seq'):
                if key is None:
                    latest.pop(slot,None)
                elif self.valid(int(key),body) and json.loads(body)['slot']==slot:
                    latest[slot]=(int(key),body)
                else:
                    raise IntegrityError('Corrupt authoritative ledger payload')
            candidate={key:body for key,body in latest.values()}
            stats['verified']=digest(candidate)==cert
            if not stats['verified']:
                raise IntegrityError('Ledger/certificate mismatch')
        return candidate,stats


import json, sqlite3, unittest
from pathlib import Path
from workload import *
from native import Meter,Connection,manifest_fetch,measured

class Fixture:
    # Test-only standard SQLite fixture. Not the real SynMem engine.
    def __init__(self):
        self.db=sqlite3.connect(':memory:')
        self.target=make_target(make_values(20,32))
        self.db.executescript('CREATE TABLE current(key TEXT PRIMARY KEY,body TEXT); CREATE TABLE meta(epoch INT,side BLOB,cert BLOB,id INT);')
        self.db.executemany('INSERT INTO current VALUES (?,?)',[(str(k),b) for k,b in self.target.items()])
        self.db.execute('INSERT INTO meta VALUES (?,?,?,1)',(1,b'abc',certificate(self.target)))
    def close(self):self.db.close()

class Tests(unittest.TestCase):
    def test_exact_faults(self):
        t=make_target(make_values(160,256))
        for fault in ('delete','body','stale','mixed','extra'):
            o=fault_state(t,fault,8,0)
            self.assertEqual(len(set(t)^{k for k,b in o.items() if valid(k,b)}),8)
    def test_manifest_correct(self):
        s=Fixture();self.addCleanup(s.close)
        for fault in ('delete','body','stale','mixed','extra'):
            o=fault_state(s.target,fault,8,0)
            c,stats,ms,m=measured(s,'manifest_fetch',o)
            self.assertEqual(c,s.target);self.assertGreater(m.c['identifier_bytes'],0)
            self.assertEqual(m.c['sql_logical_bytes'],sum(m.c[k] for k in ('body_bytes','sketch_bytes','certificate_bytes','identifier_bytes','other_bytes')))
    def test_bad_certificate_refused(self):
        s=Fixture();self.addCleanup(s.close)
        s.db.execute('UPDATE meta SET cert=?',(bytes(32),))
        self.assertIsNone(manifest_fetch(s,s.target)[0])
    def test_meter(self):
        s=Fixture();self.addCleanup(s.close)
        m=Meter();c=Connection(s.db,m)
        c.execute('SELECT epoch,side,cert FROM meta').fetchone()
        self.assertEqual(m.c['sketch_bytes'],3);self.assertEqual(m.c['certificate_bytes'],32)
        self.assertEqual(m.c['sql_logical_bytes'],36)
    def test_counts(self):
        base=Path(__file__).resolve().parents[1]
        for name,count in [('pilot',96),('main',1400),('stress_optional',24)]:
            cfg=json.loads((base/'configs'/f'{name}.json').read_text())
            self.assertEqual(len(cases(cfg))*cfg['repeats']*4,count)

if __name__=='__main__':unittest.main()

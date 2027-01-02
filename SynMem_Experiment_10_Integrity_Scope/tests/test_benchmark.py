import sqlite3,unittest
from benchmark import *

class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.cd=sqlite3.connect(':memory:')
        self.a=Authority(self.db,{'job00:route:base':value(10,'old',64)},True)
        self.c=Cache(self.a.rows,self.cd)
    def tearDown(self): self.db.close();self.cd.close()
    def add(self,slot,v):
        return self.a.update({'slot':slot,'value':v},self.a.epoch)
    def test_identity(self):
        k,b=record('x',value(10,'y',64));self.assertTrue(valid(k,b));self.assertFalse(valid(k,b+' '))
        self.assertTrue(check({k:b},digest([k])));self.assertFalse(check({},digest([k])))
    def test_clean_whole_no_manifest(self):
        link=Link(False,1);ok,why=repair(self.a,self.c,link)
        self.assertTrue(ok);self.assertEqual(link.calls,1);self.assertEqual(why,'cache match')
    def test_selected_current_misses_unseen_override(self):
        self.add('job00:route:override',value(20,'new',64))
        r,reason,refused=decision('Selected versions',self.a,self.c,Link(False,1),'job00:route',1,{})
        self.assertEqual(reason,'current');self.assertFalse(refused);self.assertEqual(r[2]['destination'],'old')
        self.assertEqual(self.a.query('job00:route')[2]['destination'],'new')
        r,reason,refused=decision('Whole state',self.a,self.c,Link(False,1),'job00:route',1,{})
        self.assertEqual(r[2]['destination'],'new');self.assertFalse(refused);self.assertTrue(self.a.exact(self.c.rows))
    def test_selected_recovers_replaced_record(self):
        self.add('job00:route:base',value(10,'updated',64))
        r,reason,refused=decision('Selected versions',self.a,self.c,Link(False,1),'job00:route',1,{})
        self.assertEqual(reason,'refresh');self.assertEqual(r[2]['destination'],'updated');self.assertEqual(self.c.query('job00:route'),r)
    def test_direct_and_whole_refuse_on_outage(self):
        for m in ('Direct','Whole state','Selected versions'):
            r,reason,refused=decision(m,self.a,self.c,Link(True,40),'job00:route',1,{})
            self.assertTrue(refused);self.assertIsNone(r)
    def test_crash_restore_and_order(self):
        m1=self.add('job00:route:base',value(10,'new1',64));m2=self.add('job00:route:base',value(10,'new2',64))
        self.c.apply(m2);self.c.apply(m1);self.assertEqual(self.c.query('job00:route')[2]['destination'],'new2')
        self.c.restore();self.assertEqual(self.c.query('job00:route')[2]['destination'],'old')
        self.c.apply(m2);self.c.save();self.c.restore();self.c.apply(m1)
        self.assertEqual(self.c.query('job00:route')[2]['destination'],'new2')
    def test_tombstone_restore_and_reorder(self):
        s='job00:route:override';m1=self.add(s,value(20,'new',64));m2=self.add(s,None)
        self.c.apply(m2);self.c.save();self.c.restore();self.c.apply(m1);self.assertNotIn(s,self.c.rows)
    def test_periodic_catches_dropped_message(self):
        self.add('job00:route:override',value(20,'new',64))
        r,_,_=decision('Periodic',self.a,self.c,Link(False,1),'job00:route',PERIOD,{})
        self.assertEqual(r[2]['destination'],'new');self.assertTrue(self.a.exact(self.c.rows))
    def test_conflict_retries(self):
        self.add('job00:route:base',value(10,'new',64))
        self.assertIsNone(self.a.update({'slot':'x','value':value(10,'y',64)},0))
        self.assertEqual(self.a.conflicts,1)
    def test_ttl_hits_expires_and_refuses(self):
        ttl={}
        q='job00:route'
        decision('TTL',self.a,None,Link(False,1),q,1,ttl)
        self.add(q+':base',value(10,'new',64))
        r,why,_=decision('TTL',self.a,None,Link(False,1),q,2,ttl)
        self.assertEqual(why,'TTL hit');self.assertEqual(r[2]['destination'],'old')
        r,why,refused=decision('TTL',self.a,None,Link(True,1),q,1+TTL,ttl)
        self.assertTrue(refused)
    def test_matched_smoke(self):
        ev=schedule(256,1001,'mixed',6)
        self.assertEqual(ev,schedule(256,1001,'mixed',6))
        a=scenario(256,1001,'mixed',20,6,'Whole state')
        b=scenario(256,1001,'mixed',20,6,'Direct')
        self.assertEqual(a['schedule_hash'],b['schedule_hash'])
        self.assertEqual([s['expected_id'] for s in a['steps']],[s['expected_id'] for s in b['steps']])
        self.assertFalse(any(s['outcome']=='wrong' for s in a['steps']))
if __name__=='__main__':unittest.main()

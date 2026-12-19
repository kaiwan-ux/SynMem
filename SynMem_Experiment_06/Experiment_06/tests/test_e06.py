import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import *
from run import setup,damage
class E06Tests(unittest.TestCase):
    def test_native_parity_and_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=str(Path(tmp)/'test.db');target=setup(160,64,p);server=Authority(p)
            original=DurableStore(p)
            try:
                for fault,d in [('delete',0),('delete',8),('delete',128),('stale',8),('body',8),('extra',8)]:
                    observed,*_=damage(target,d,fault,17)
                    native,nstats=original.recover(observed,'verified')
                    c=Client(server.port,0)
                    try: got,s=recover(c,observed,'fixed_native')
                    finally:c.close()
                    self.assertEqual(got,native);self.assertEqual(got,target)
                    self.assertEqual(s['fallback'],nstats['fallback'])
                for m in METHODS:
                    observed,*_=damage(target,8,'delete',17)
                    c=Client(server.port,0,True)
                    try: got,s=recover(c,observed,m)
                    finally:c.close()
                    self.assertIsNone(got);self.assertTrue(s['reason'])
            finally:original.close();server.close()
    def test_gate(self):
        k,b=record('a','valid');good={k:b}
        self.assertTrue(valid_map(good,digest(good).hex()))
        self.assertFalse(valid_map({k:b+' '},digest(good).hex()))
        self.assertFalse(valid_map({},digest(good).hex()))
    def test_rule(self):
        self.assertEqual(hybrid_next(10000,8,80,[]),58)
        self.assertIsNone(hybrid_next(10000,0,80,[58]))
        self.assertEqual(hybrid_next(10000,128,0,[]),928)
        self.assertIsNone(hybrid_next(1000,512,0,[]))
        self.assertIsNone(hybrid_next(10000,0,0,[58,232]))
    def test_reject_bad_authority_body(self):
        k,b=record('a','ok')
        class Fake:
            def call(self,op,**kw):
                if op=='meta':return {'epoch':1,'cert':digest({k:b}).hex(),'count':1}
                if op=='full':return [['a',str(k),b+' ']]
        got,stats=recover(Fake(),{},'verified_full')
        self.assertIsNone(got);self.assertIn('invalid',stats['reason'])
if __name__=='__main__':unittest.main()

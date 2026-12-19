import unittest
from experiment import *
from adapters import demo
class TestHarness(unittest.TestCase):
    def test_accepted(self):
        s=make_state(10); a=Authority(s,0,True); self.assertTrue(a.accept(s)); self.assertFalse(a.accept({})); self.assertFalse(a.accept(inject(s,s,'body',1,0)))
    def test_faults(self):
        s=make_state(160)
        for fault,expected in [('delete',8),('extra',8),('body',8),('stale',16)]:
            o=inject(s,s,fault,8,42); self.assertEqual(meta('x',0,0,fault,8,s,o)['actual_difference'],expected)
    def test_refusal_unavailable(self):
        s=make_state(20); o=inject(s,s,'delete',1,2); r,_=evaluate(demo,'synmem',s,o,0,False,meta('x',0,0,'delete',1,s,o)); self.assertEqual(r['outcome'],'refused')
    def test_demo_fallback(self):
        s=make_state(160); o=inject(s,s,'delete',64,2); r,_=evaluate(demo,'synmem',s,o,0,True,meta('x',0,0,'delete',64,s,o)); self.assertEqual(r['outcome'],'correct_release'); self.assertTrue(r['fallback_attempted'])
    def test_oracle_catches_invalid_release(self):
        class Bad:
            @staticmethod
            def recover(method,observed,authority): return {'released':observed,'path':'bad','fallback_attempted':False}
        s=make_state(10); o=inject(s,s,'body',1,2); r,_=evaluate(Bad,'synmem',s,o,0,True,meta('x',0,0,'body',1,s,o)); self.assertEqual(r['outcome'],'incorrect_release')
if __name__=='__main__': unittest.main()

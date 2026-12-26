import unittest,tempfile
from study import *
from slot import *
class Tests(unittest.TestCase):
    def test_math(self):
        for old,new in ((0,19),(19,0),(23,91),(91,23)):
            for x in (0,77,MAX-1):
                d=diff(moments([(x,new)]),moments([(x,old)]))
                self.assertEqual(singleton(d),x)
                self.assertEqual(old+d[0],new)
        self.assertIsNone(singleton(moments([(1,3),(2,4)])))
    def test_wire(self):
        v=[moments([(MAX-1,2**64-1)]*100000)]
        self.assertEqual(unpack(base64.b64encode(pack(v,'residual')),'residual'),v)
    def test_ambiguous(self):
        # Different support can cancel in all three moments.
        self.assertEqual(moments([(0,1),(2,3)]),moments([(1,3),(3,1)]))
        self.assertFalse(valid_map({},digest([1]).hex()))
    def test_cases(self):
        plan=list(cases(config('FULL')))
        self.assertEqual(len(set(plan)),350)
        self.assertEqual(len(plan),350)
    def test_repair(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'test.db');target=setup(4096,32,path);a=Authority(path)
            try:
                for fault,count in [('stale',96),('stride',768),('duplicate',1),('mixed',96),('burst',96),('extra',8),('body',8)]:
                    obs,*_=damage(target,count,fault,53)
                    ch=Client(a.port,0)
                    try:
                        got,stats=recover_slot(ch,obs,'residual')
                        self.assertEqual(got,target)
                        if fault=='duplicate':self.assertEqual(stats['path'],'manifest_fallback')
                    finally:ch.close()
            finally:a.close()

import unittest
from core import trial,make,digest,valid,index
class Checks(unittest.TestCase):
 def test_missing_override(self):
  for method in ['direct','scoped_reuse','whole_reuse','whole_every_query']:
   r=trial(0,256,10,'missing_override',method);self.assertEqual(r['correct'],10);self.assertEqual(r['wrong'],0)
  self.assertEqual(trial(0,256,10,'missing_override','selected')['wrong'],10)
 def test_corrupt(self):
  for method in ['direct','selected','scoped_reuse','whole_reuse','whole_every_query']:
   self.assertEqual(trial(2,256,10,'corrupt',method)['wrong'],0)
 def test_refuse(self):
  for m in ['direct','selected','scoped_reuse','whole_reuse','whole_every_query']:
   self.assertEqual(trial(1,256,10,'clean',m,available=False)['refused'],10)
 def test_wildcard_closure(self):
  a,c,_=make(0,256,'missing_override');ai=index(a);ci=index(c)
  self.assertTrue(all(digest(ai[k])!=digest(ci[k]) for k in ai))
 def test_reuse_calls(self):
  a=trial(0,256,100,'clean','whole_reuse');b=trial(0,256,100,'clean','whole_every_query')
  self.assertEqual(a['calls'],2);self.assertEqual(b['calls'],101)
 def test_scoped_repeated(self):
  r=trial(0,256,100,'clean','scoped_reuse','repeated');self.assertEqual(r['calls'],2)
 def test_epoch_changes(self):
  a,_,_=make(0,256,'clean');b=dict(a);k=next(iter(b));b.pop(k)
  self.assertNotEqual(digest(a),digest(b))
if __name__=='__main__':unittest.main()

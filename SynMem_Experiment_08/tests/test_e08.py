import random,unittest,tempfile
from pathlib import Path
from core import Authority,Client,hybrid_next,valid_map,digest,record
from e06_runner_reference import setup
from merkle import Tree,reconcile
from study import variant_policy,ablations,cases,METHODS,methods_for,ROOT
import json
class TestE08(unittest.TestCase):
    def test_merkle_tree_updates(self):
        rng=random.Random(7);keys=set(rng.sample(range(1,1000000000),100))
        t=Tree(keys)
        for i in range(10):
            old=min(keys);new=2**63+i
            t.replace(old,new);keys.remove(old);keys.add(new)
            self.assertEqual(t.nodes[1],Tree(keys).nodes[1])
    def test_merkle_over_tcp(self):
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/'test.db');target=setup(100,32,p);a=Authority(p)
            try:
                ch=Client(a.port,0)
                try:
                    meta=ch.call('meta',fixed=False,merkle=True)
                    keys=set(target);keys.remove(min(keys));keys.add(42)
                    self.assertEqual(reconcile(ch,keys,meta['merkle_root']),set(target))
                    self.assertEqual(ch.rounds,5)
                finally:ch.close()
            finally:a.close()
    def test_ablation(self):
        target=dict(record(str(i),i) for i in range(100))
        rows=list(ablations(target,100,7))
        self.assertEqual(len(rows),18)
        self.assertTrue(all(r['outcome']!='wrong_release' for r in rows if r['policy']=='both'))
        self.assertIn('wrong_release',[r['outcome'] for r in rows if r['policy']=='id_only'])
        self.assertIn('wrong_release',[r['outcome'] for r in rows if r['policy']=='body_only'])
    def test_original_policy_parity(self):
        p=variant_policy((32,3,20,20))
        for n in [200,1000,10000]:
            for gap in [0,16,32,33,100,512,2000]:
                for rtt in [0,20,40]:
                    for attempted in [[],[58],[232],[58,232]]:
                        self.assertEqual(p(n,gap,rtt,attempted),hybrid_next(n,gap,rtt,attempted))
    def test_plan(self):
        c=json.loads((ROOT/'config.json').read_text())
        runs=list(cases(c))
        self.assertEqual(len(runs),123);self.assertEqual(len(set(runs)),123)
        self.assertEqual(sum(len(methods_for(r,METHODS)) for r in runs),1326)
if __name__=='__main__':unittest.main()

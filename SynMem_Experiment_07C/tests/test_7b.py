"""Mock only; tests cannot establish actual codec latency or throughput."""
import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_adapter import FakeBridge
from cost_policy import count_sketch,encode_sketch,difference_estimate,choose_initial,allow_extension
from run_7b import run_trials,make_cases,METHODS,file_hashes
from audit_7b import audit
class Tests(unittest.TestCase):
    def test_estimation_clean_and_equal_count(self):
        a={1,2,3};b={1,2,4}
        self.assertEqual(difference_estimate(count_sketch(a),encode_sketch(a),0,6),0)
        self.assertEqual(difference_estimate(count_sketch(a),encode_sketch(b),0,6),2)
    def test_estimator_gap_lower_bound(self):
        self.assertGreaterEqual(difference_estimate(count_sketch({1,129}),encode_sketch(set()),2,2),2)
    def test_cost_responds_to_network(self):
        self.assertEqual(choose_initial(500,22500,0,10,28000),0)
        self.assertGreater(choose_initial(500,22500,80,10,28000),0)
        self.assertFalse(allow_extension(30000,1024,100,50000,22500,80,10,True))
        self.assertTrue(allow_extension(30000,1024,100,50000,22500,80,10,False))
    def test_design_coverage(self):
        c=json.loads((Path(__file__).resolve().parents[1]/'study_config.json').read_text());cases=make_cases(c)
        self.assertEqual(len(cases),80);self.assertEqual(len(cases)*len(METHODS),720)
    def test_fake_end_to_end_and_audit_rejection(self):
        cfg=dict(scope='SMOKE ONLY; not evaluation',records=[100],payload_bytes=32,seeds=[77],
                 faults=['delete','stale'],difference_fractions=[.1,.5],rtt_ms=[0],bandwidth_mbps=[1000],
                 controls=[['delete',0,False],['delete',8,True],['extra',8,True],['body',8,False]],control_rtt_ms=0,control_bandwidth_mbps=1000)
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'test'
            fake={'mode':'mock_validation','harness_sha256':file_hashes(),'upstream_tests':'NOT RUN','bridge_selftest':'NOT RUN'}
            run_trials(cfg,out,FakeBridge(),FakeBridge(),fake)
            rows=[json.loads(x) for x in (out/'raw_trials.jsonl').read_text().splitlines()]
            self.assertEqual(len(rows),72)
            self.assertTrue(all(r['outcome']==r['expected'] for r in rows))
            with self.assertRaises(RuntimeError):audit(out)
            # Test audit structure with isolated mock metadata in temporary storage only;
            # production CLI cannot emit this provenance without compiled codec.
            p=out/'run_metadata.json';m=json.loads(p.read_text());m['provenance'].update(mode='official_upstream_go',upstream_tests='PASS',bridge_selftest='PASS');p.write_text(json.dumps(m))
            self.assertEqual(audit(out)['audit'],'PASS')
            # Corrupt a recorded outcome; audit must reject.
            q=out/'raw_trials.jsonl';rows[0]['bytes']+=1;q.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            with self.assertRaises(RuntimeError):audit(out)
if __name__=='__main__':unittest.main()

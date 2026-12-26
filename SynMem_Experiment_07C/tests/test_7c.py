"""Local tests use a Python test double, never report Go-codec performance."""
import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_adapter import FakeBridge
from deferred_policy import count_sketch,encode_sketch,estimate,request_estimate,next_symbols
from run_7c import METHODS,make_cases,run_trials,file_hashes
from audit_7c import audit
from workloads_7c import damage
from e06_runner_reference import target_values
class Tests(unittest.TestCase):
    def test_conditional_activation(self):
        self.assertFalse(request_estimate(100,216,False,32))
        self.assertTrue(request_estimate(0,32,False,32))
        self.assertFalse(request_estimate(0,32,True,32))
        self.assertFalse(request_estimate(0,32,False,0))
        self.assertEqual(len(encode_sketch({1,2},32)),172)
        self.assertEqual(len(encode_sketch({1,2},128)),684)
        self.assertEqual(estimate(count_sketch({1,2,3},32),encode_sketch({1,2,4},32),0,6),2)
        self.assertEqual(next_symbols(32,100),184)
    def test_mixed(self):
        target=target_values(200,32)[1]
        _,d,m,e=damage(target,80,'mixed',811)
        self.assertEqual((d,m,e),(80,60,20))
    def test_coverage(self):
        c=json.loads((Path(__file__).resolve().parents[1]/'study_config_7c.json').read_text())
        cases=make_cases(c)
        self.assertEqual(len(cases),112);self.assertEqual(len(cases)*len(METHODS),1008)
    def test_mock_benchmark_audit(self):
        cfg=dict(scope='SMOKE ONLY; not evaluation',records=[200],payload_bytes=32,seeds=[811],
                 faults=['delete','stale','mixed'],difference_fractions=[.1,.5],rtt_ms=[0],bandwidth_mbps=[1000],
                 controls=[['delete',0,False],['delete',8,True],['extra',8,True],['body',8,False]],control_rtt_ms=0,control_bandwidth_mbps=1000)
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'test';fake={'mode':'mock_validation','harness_sha256':file_hashes(),'upstream_tests':'NOT RUN','bridge_selftest':'NOT RUN'}
            run_trials(cfg,out,FakeBridge(),FakeBridge(),fake)
            rows=[json.loads(x) for x in (out/'raw_trials.jsonl').read_text().splitlines()]
            self.assertEqual(len(rows),90)
            self.assertTrue(all(r['outcome']==r['expected'] for r in rows))
            self.assertTrue(any(r['method']=='synmem_7c' and r['estimate_sent'] for r in rows))
            self.assertTrue(all(not r['estimate_sent'] for r in rows if r['method']=='synmem_7c' and r['path']=='already_exact'))
            with self.assertRaises(RuntimeError):audit(out)
            # Isolated temporary mock metadata exercises structural audit only.
            p=out/'run_metadata.json';m=json.loads(p.read_text());m['provenance'].update(mode='official_upstream_go',upstream_tests='PASS',bridge_selftest='PASS');p.write_text(json.dumps(m))
            a=audit(out);self.assertEqual(a['audit'],'PASS');self.assertIsNone(a['specialized_screen']['pass_all'])
            from report_7c import report
            import xml.etree.ElementTree as ET
            report(out);self.assertTrue((out/'summary.md').exists());ET.parse(out/'paired_reductions.svg')
            q=out/'raw_trials.jsonl';rows[0]['bytes']+=1;q.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            with self.assertRaises(RuntimeError):audit(out)
if __name__=='__main__':unittest.main()

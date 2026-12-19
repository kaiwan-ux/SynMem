import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run
from workload import make_values,make_target,fault_state

class E04Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):run.load_engine(run.ROOT/'engine_source')
    def scenario(self,method,policy,schedule,d=128):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'test.db'
            vals=make_values(160,64);run.base_db(path,vals)
            changes,new=run.change_values(vals,0,64);target=make_target(vals)
            return run.trial(path,fault_state(target,'delete',d,0),{1:target,2:make_target(new)},changes,method,policy,schedule)
    def test_unpinned_scan_refuses(self):
        x=self.scenario('full','native_unpinned','after_meta')
        self.assertEqual(x['outcome'],'refused')
    def test_pinned_scan_old_but_exact(self):
        x=self.scenario('full','snapshot_pinned','after_meta')
        self.assertEqual(x['outcome'],'exact_release');self.assertTrue(x['stale_release'])
    def test_recheck_scan_retries(self):
        x=self.scenario('full','snapshot_recheck','after_meta')
        self.assertTrue(x['latest_exact_release']);self.assertEqual(x['attempts'],2)
    def test_rollback(self):
        x=self.scenario('synmem','native_unpinned','rollback_after_meta',8)
        self.assertTrue(x['latest_exact_release']);self.assertTrue(x['writer_rolled_back'])
    def test_uncommitted_snapshot(self):
        x=self.scenario('indexed','snapshot_pinned','uncommitted_then_commit')
        self.assertEqual(x['selected_epoch'],1);self.assertEqual(x['decision_epoch'],2);self.assertTrue(x['stale_release'])
    def test_writer_conflict(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'test.db';vals=make_values(160,64);run.base_db(path,vals)
            self.assertTrue(run.conflict_trial(path,vals,64,0)['pass_check'])
if __name__=='__main__':unittest.main()

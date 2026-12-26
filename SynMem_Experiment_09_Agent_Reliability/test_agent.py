import tempfile,unittest
from pathlib import Path
from agent import session_db,save_cache,retrieve,execute,act,Offline
from workload import setup,damaged,scenarios,request
from commitment import collision_fixture,root,digest
class Tests(unittest.TestCase):
    def test_sessions_and_tools(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);s=next(scenarios());old,target=setup(s,p/'auth.db',p/'session.db')
            with session_db(p/'session.db') as db:
                self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],2)
                save_cache(db,target);db.commit()
                hits=retrieve(db,request(s))
                self.assertTrue(any(r['slot']==s['item'] for r in hits))
                self.assertFalse(execute(db,'s','unknown',{})['executed'])
                result,_=act(db,'s',request(s),hits,Offline())
                self.assertTrue(result['executed'])
                self.assertEqual(result['destination'],s['new'])
                self.assertEqual(db.execute('SELECT count(*) FROM actions').fetchone()[0],1)
                save_cache(db,damaged(s,old,target,'stale'))
                result,_=act(db,'s',request(s),retrieve(db,request(s)),Offline())
                self.assertEqual(result['destination'],s['old'])
            db.close()
    def test_toy_collision(self):
        a,b=collision_fixture();self.assertEqual(digest(a),digest(b));self.assertNotEqual(root(a),root(b))
if __name__=='__main__':unittest.main()

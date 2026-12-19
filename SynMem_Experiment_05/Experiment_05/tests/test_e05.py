import json,sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare_benchmark as p
import run
import analyze
import fixture
class E05Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):run.load_engine(run.ROOT/'engine_source')
    def test_source_mapping_disjoint(self):
        with tempfile.TemporaryDirectory() as t:
            data=Path(t)/'data';fixture.make(data,32)
            tasks,m=p.build(data,55,20,4,set(),set(),36000)
            self.assertEqual(len(tasks),24)
            self.assertFalse({s for a in tasks if a['split']=='pilot' for s in a['session_ids']}&{s for a in tasks if a['split']=='main' for s in a['session_ids']})
            self.assertEqual(m['dataset_kind'],'fixture')
    def test_real_native_sparse_and_clean_prompts(self):
        with tempfile.TemporaryDirectory() as t:
            data=Path(t)/'data';fixture.make(data,8);ts,_=p.build(data,55,4,2,set(),set(),36000)
            task=ts[0];r=run.prepare_task(task,77)
            self.assertEqual(r['prompt_ids']['clean'],r['prompt_ids']['synmem']);self.assertNotEqual(r['prompt_ids']['lossy'],r['prompt_ids']['clean'])
            self.assertEqual(r['erased_blocks'],4);self.assertTrue(r['memory']['synmem']['verified'])
            for msgs in r['prompts'].values():
                payload=json.loads(msgs[1]['content'])
                self.assertEqual(set(payload),{'available_tools','history','request'})
                self.assertNotIn('expected',payload)
    def test_dense_fallback(self):
        task={'task_id':'dense','cluster':'x','level':'fixture','session_ids':['s'],'history':[[{'role':'user','content':f'turn-{i}'}] for i in range(500)],'expected':{'name':'a','arguments':{}},'tools':[{'name':x} for x in 'abcd'],'query':'test'}
        r=run.prepare_task(task,77)
        self.assertTrue(r['memory']['synmem']['fallback']);self.assertTrue(r['memory']['synmem']['exact']);self.assertFalse(r['memory']['raw']['exact'])
    def test_exact_and_wrong(self):
        e={'name':'a','arguments':{'b':1,'d':['x']}}
        def score(s,finish='stop'):return analyze.score(s,finish,e,{'a','c'})[0]
        self.assertEqual(score('{"arguments":{"d":["x"],"b":1},"name":"a"}'),'exact')
        self.assertEqual(score('{"name":"a","arguments":{"b":true,"d":["x"]}}'),'wrong_arguments')
        self.assertEqual(score('{"name":"a","arguments":{"b":1,"b":1,"d":["x"]}}'),'invalid_json')
        self.assertEqual(score('{"name":"ABSTAIN","arguments":{}}'),'abstain')
        self.assertEqual(score('{"name":"a","arguments":{}}','length'),'truncated')
        self.assertEqual(score('{"name":"bad","arguments":{}}'),'unknown_tool')
        self.assertEqual(score('preface {"name":"a","arguments":{}}'),'invalid_json')
        self.assertEqual(score('{"name":"c","arguments":{}}'),'wrong_tool')
    def test_schema_property_names(self):
        x={'type':'object','properties':{'example':{'type':'string','example':'x'},'answer':{'type':'string'}}}
        y=p.schema_clean(x)
        self.assertEqual(set(y['properties']),{'answer','example'});self.assertNotIn('example',y['properties']['example'])
    def test_cluster(self):
        t=[{'session_ids':['a']},{'session_ids':['b']},{'session_ids':['a','b']},{'session_ids':['c']}];p.components(t)
        self.assertEqual(t[0]['cluster'],t[1]['cluster']);self.assertNotEqual(t[1]['cluster'],t[3]['cluster'])
    def test_statistics(self):
        self.assertAlmostEqual(analyze.mcnemar(3,0),.25)
        lo,hi,n=analyze.ci_cluster([(str(i),1) for i in range(12)])
        self.assertEqual((lo,hi,n),(100.,100.,12))
if __name__=='__main__':unittest.main()

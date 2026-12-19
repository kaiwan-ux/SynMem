import json,socket,threading,unittest
from pathlib import Path
from protocol import Channel,scenarios,METHODS,RemoteDB
from workload import make_values,make_target,fault_state,certificate
from client import batch_recover

class Tests(unittest.TestCase):
    def test_frames(self):
        listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen()
        out=socket.create_connection(listener.getsockname());inc,_=listener.accept();listener.close()
        self.addCleanup(out.close);self.addCleanup(inc.close)
        x,y=Channel(out),Channel(inc)
        payload={'blob':bytes(range(256)),'body':'unicode π "quoted"'}
        x.send(payload);self.assertEqual(y.recv(),payload);self.assertGreater(x.tx,256);self.assertEqual(x.tx,y.rx)
        y.send({'ok':True,'data':'pong'});self.assertEqual(x.recv()['data'],'pong');self.assertEqual(x.rx,y.tx)
    def test_batch(self):
        target=make_target(make_values(160,256));obs=fault_state(target,'delete',8,0)
        class Fake:
            def __init__(self):self.ops=[]
            def call(self,op,**args):
                self.ops.append(op)
                if op=='inventory_batch':return {'epoch':1,'cert':certificate(target),'rows':list(target.items())}
                if op=='manifest_batch':return {'epoch':1,'cert':certificate(target),'keys':list(target)}
                return {'epoch':1,'cert':certificate(target),'rows':[(k,target[int(k)]) for k in args['keys']]}
        f=Fake();self.assertEqual(batch_recover(f,'manifest_batch',obs)[0],target);self.assertEqual(f.ops,['manifest_batch','fetch_batch'])
        f=Fake();self.assertEqual(batch_recover(f,'inventory_batch',obs)[0],target);self.assertEqual(f.ops,['inventory_batch'])
    def test_gate(self):
        class Fake:
            def call(self,*args,**kwargs):return {'epoch':1,'cert':bytes(32),'rows':[]}
        self.assertIsNone(batch_recover(Fake(),'inventory_batch',{})[0])
    def test_sql_whitelist(self):
        with self.assertRaises(ValueError):RemoteDB(None).execute('DROP TABLE current')
    def test_counts(self):
        root=Path(__file__).resolve().parents[1]
        for f,n in [('pilot',36),('main',468),('large_optional',36)]:
            cfg=json.loads((root/'configs'/f'{f}.json').read_text())
            self.assertEqual(len(scenarios(cfg))*cfg['repeats']*len(METHODS),n)

if __name__=='__main__':unittest.main()

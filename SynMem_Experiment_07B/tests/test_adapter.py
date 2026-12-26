"""Python-side adapter/harness tests only; fake transport never used by run.py CLI."""
import struct,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from official import OfficialEncoder,OfficialDecoder
from prefix import Encoder,Decoder
from run_7a_reference import run_trials
from core import Authority,Client
from progressive import recover_progressive
from e06_runner_reference import setup,damage
class FakeBridge:
    # Test double for framing; deliberately NOT the Go codec.
    def init(self,op,keys):
        if op==b'e':self.enc=Encoder(keys)
        else:self.dec=Decoder(keys)
    def call(self,op,data):
        if op==b'p':return self.enc.take(struct.unpack('!I',data)[0])
        if op==b'a':
            self.dec.append(data);p=self.dec.proposal()
            if p is None:return b'\0'
            x,y=p;return b'\1'+struct.pack('!II',len(x),len(y))+b''.join(struct.pack('!Q',k) for k in sorted(x))+b''.join(struct.pack('!Q',k) for k in sorted(y))
        raise RuntimeError('wrong mock op')
class Tests(unittest.TestCase):
    def test_fake_adapter_difference(self):
        a={0,2,3,2**64-1};b={0,3,4,2**63}
        enc=OfficialEncoder(a,FakeBridge());dec=OfficialDecoder(b,FakeBridge())
        for _ in range(16):
            dec.append(enc.take(16))
            if dec.proposal()==(a-b,b-a):break
        self.assertEqual(dec.proposal(),(a-b,b-a))
    def test_tcp_official_path_mock(self):
        with tempfile.TemporaryDirectory() as t:
            p=str(Path(t)/'state.db');target=setup(400,64,p);server=Authority(p,official_bridge=FakeBridge())
            try:
                for fault,d,blocked in [('delete',8,False),('stale',128,False),('delete',32,True),('extra',128,True)]:
                    obs,*_=damage(target,d,fault,31)
                    for cap in (True,False):
                        c=Client(server.port,0,blocked)
                        try:got,s=recover_progressive(c,obs,cap,FakeBridge())
                        finally:c.close()
                        if blocked and fault=='delete':self.assertIsNone(got)
                        else:self.assertEqual(got,target)
                        if cap:self.assertLessEqual(s['discovery_bytes'],s['cap']+s['manifest_quote']*s['manifest_used'])
            finally:server.close()
    def test_mock_pilot_does_not_pass_official_audit(self):
        from audit_7a_reference import audit
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'mock'
            c={'scope':'MOCK ONLY','records':[100],'payload_bytes':32,'seeds':[113],'scenarios':[['delete',8,0,False],['delete',8,0,True],['extra',8,0,True]]}
            run_trials(c,out,FakeBridge(),FakeBridge(),{'mode':'mock_validation'})
            with self.assertRaises(RuntimeError):audit(out)
if __name__=='__main__':unittest.main()

"""Persistent official-Go bridge; subprocess IPC is included in elapsed recovery."""
import os,struct,subprocess
from pathlib import Path
from prefix import CELL,MAX_SYMBOLS
ROOT=Path(__file__).resolve().parent
EXE=ROOT/'bin'/('synmembridge.exe' if os.name=='nt' else 'synmembridge')
class Bridge:
    def __init__(self,exe=EXE):
        if not Path(exe).is_file():raise RuntimeError('official bridge missing: run prepare.py')
        self.p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def call(self,op,data=b''):
        msg=op+data
        try:
            self.p.stdin.write(struct.pack('!I',len(msg))+msg);self.p.stdin.flush()
            h=self.read(4);n=struct.unpack('!I',h)[0]
            if not 1<=n<=32*1024*1024:raise RuntimeError('official IPC bad length')
            r=self.read(n)
        except (OSError,BrokenPipeError) as e:raise RuntimeError('official IPC failed') from e
        if r[0]:raise RuntimeError('official codec: '+r[1:].decode(errors='replace'))
        return r[1:]
    def read(self,n):
        out=bytearray()
        while len(out)<n:
            p=self.p.stdout.read(n-len(out))
            if not p:raise RuntimeError('official bridge ended before response')
            out.extend(p)
        return out
    def close(self):
        if self.p.stdin and not self.p.stdin.closed:self.p.stdin.close()
        try:self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
        self.p.stdout.close()
    def init(self,op,keys):
        self.call(op,b''.join(struct.pack('!Q',k) for k in sorted(keys)))
class OfficialEncoder:
    def __init__(self,keys,bridge):
        self.bridge=bridge;self.index=0;bridge.init(b'e',keys)
    def take(self,n):
        if not 1<=n<=MAX_SYMBOLS-self.index:raise ValueError('official prefix range')
        data=self.bridge.call(b'p',struct.pack('!I',n))
        if len(data)!=CELL.size*n:raise RuntimeError('official symbol length mismatch')
        self.index+=n;return data
class OfficialDecoder:
    def __init__(self,keys,bridge):
        self.bridge=bridge;self.bad=False;self.peel_steps=0;self._proposal=None;self.index=0
        bridge.init(b'd',keys)
    def append(self,data):
        if not data or len(data)%CELL.size or self.index+len(data)//CELL.size>MAX_SYMBOLS:raise ValueError('official decode size')
        self.index+=len(data)//CELL.size
        raw=self.bridge.call(b'a',data)
        if raw==b'\0':self._proposal=None;return
        if len(raw)<9 or raw[0]!=1:raise RuntimeError('official decoded reply malformed')
        nr,nl=struct.unpack('!II',raw[1:9])
        if len(raw)!=9+8*(nr+nl):raise RuntimeError('official decoded reply length')
        keys=[x[0] for x in struct.iter_unpack('!Q',raw[9:])]
        missing=set(keys[:nr]);extra=set(keys[nr:])
        if len(missing)!=nr or len(extra)!=nl or missing&extra:
            self.bad=True;self._proposal=None;return
        self._proposal=(missing,extra);self.peel_steps=len(missing)+len(extra)
    def proposal(self):return self._proposal

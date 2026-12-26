"""Independent educational rateless mapping/decoder inspired by Yang et al. 2024.
Not the authors' implementation, no claimed wire compatibility or SOTA speed.
Mapping rho(i)=2/(i+2), index zero always included.
"""
import hashlib,heapq,math,struct
MASK=(1<<64)-1
CELL=struct.Struct('!iQQ')
MAX_SYMBOLS=8192

def hashkey(k):
    return int.from_bytes(hashlib.blake2b(k.to_bytes(8,'big'),digest_size=8,person=b'SynAIR-check').digest(),'big')

def init(k):
    return int.from_bytes(hashlib.blake2b(k.to_bytes(8,'big'),digest_size=8,person=b'SynAIR-map').digest(),'big')

def advance(i,state):
    # SplitMix64, independently seeded by each key; deterministic PRNG.
    state=(state+0x9E3779B97F4A7C15)&MASK
    z=state;z=((z^(z>>30))*0xBF58476D1CE4E5B9)&MASK
    z=((z^(z>>27))*0x94D049BB133111EB)&MASK;z^=z>>31
    u=((z>>11)+0.5)/(1<<53)
    # Inverse survival: P(J>j | previous=i)=(i+1)(i+2)/((j+1)(j+2)).
    j=max(i+1,math.ceil((math.sqrt(1+4*(i+1)*(i+2)/u)-3)/2))
    return j,state

class Encoder:
    def __init__(self,keys):
        self.heap=[(0,k,init(k),hashkey(k)) for k in keys]
        heapq.heapify(self.heap);self.index=0
    def next(self):
        i=self.index;c=x=h=0
        while self.heap and self.heap[0][0]==i:
            _,k,s,ck=heapq.heappop(self.heap)
            c+=1;x^=k;h^=ck
            j,s=advance(i,s)
            if j<MAX_SYMBOLS:heapq.heappush(self.heap,(j,k,s,ck))
        self.index+=1
        return c,x,h
    def take(self,n):
        if n<1 or self.index+n>MAX_SYMBOLS:raise ValueError('prefix range')
        return b''.join(CELL.pack(*self.next()) for _ in range(n))

class Decoder:
    def __init__(self,keys):
        self.local=Encoder(keys);self.cells=[];self.pending=[];self.decoded={};self.bad=False
        self.nonzero=0;self.peel_steps=0
    @staticmethod
    def pure(cell):
        c,x,h=cell
        return abs(c)==1 and hashkey(x)==h
    def append(self,data):
        if len(data)%CELL.size:raise ValueError('truncated symbol')
        for c,x,h in CELL.iter_unpack(data):
            i=len(self.cells);lc,lx,lh=self.local.next()
            cell=[c-lc,x^lx,h^lh]
            while self.pending and self.pending[0][0]==i:
                _,k,s,sign,ck=heapq.heappop(self.pending)
                cell[0]-=sign;cell[1]^=k;cell[2]^=ck
                j,s=advance(i,s)
                if j<MAX_SYMBOLS:heapq.heappush(self.pending,(j,k,s,sign,ck))
            self.cells.append(cell)
            self.nonzero+=bool(any(cell))
            if self.pure(cell) and not self.bad:self.peel([i])
    def peel(self,queue):
        while queue and not self.bad:
            i=queue.pop();cell=self.cells[i]
            if not self.pure(cell):continue
            sign,k,ck=cell
            if k in self.decoded:
                self.bad=True;break
            self.decoded[k]=sign;self.peel_steps+=1
            pos=0;s=init(k)
            while pos<len(self.cells):
                c=self.cells[pos];was=bool(any(c));c[0]-=sign;c[1]^=k;c[2]^=ck
                self.nonzero+=int(bool(any(c)))-int(was)
                if self.pure(c):queue.append(pos)
                pos,s=advance(pos,s)
            if pos<MAX_SYMBOLS:heapq.heappush(self.pending,(pos,k,s,sign,ck))
    def proposal(self):
        if self.bad or self.nonzero:return None
        return ({k for k,s in self.decoded.items() if s==1},{k for k,s in self.decoded.items() if s==-1})

"""Fixed prefix Merkle synchronization on 64-bit IDs; batched level RPCs.
Leaf = SHA256(domain, sorted IDs); internal = SHA256(domain, children).
The independent original complete-state gate is still required.
"""
import hashlib,struct
DEPTH=12
def leaf_hash(keys):
    return hashlib.sha256(b'L'+b''.join(struct.pack('!Q',k) for k in sorted(keys))).digest()
def parent(a,b):return hashlib.sha256(b'I'+a+b).digest()
class Tree:
    def __init__(self,keys):
        self.buckets=[set() for _ in range(1<<DEPTH)]
        for k in keys:self.buckets[k>>(64-DEPTH)].add(k)
        self.nodes=[None]*(2<<DEPTH)
        for i,b in enumerate(self.buckets):self.nodes[(1<<DEPTH)+i]=leaf_hash(b)
        for i in range((1<<DEPTH)-1,0,-1):self.nodes[i]=parent(self.nodes[2*i],self.nodes[2*i+1])
    def replace(self,old,new):
        dirty=set()
        if old is not None:
            i=old>>(64-DEPTH);self.buckets[i].remove(old);dirty.add(i)
        if new is not None:
            i=new>>(64-DEPTH);self.buckets[i].add(new);dirty.add(i)
        for i in dirty:
            j=(1<<DEPTH)+i;self.nodes[j]=leaf_hash(self.buckets[i])
            while j>1:
                j//=2;self.nodes[j]=parent(self.nodes[2*j],self.nodes[2*j+1])
    def hashes(self,indices):return [self.nodes[i].hex() for i in indices]
    def leaves(self,indices):return [[str(k) for k in sorted(self.buckets[i])] for i in indices]
def reconcile(ch,keys,root):
    t=Tree(keys)
    if t.nodes[1].hex()==root:return set(keys)
    nodes=[1]
    for _ in range(DEPTH//4):
        children=[j for i in nodes for j in range(16*i,16*i+16)]
        expected=ch.call('merkle_hashes',indices=children)
        if len(children)!=len(expected):raise RuntimeError('wrong Merkle reply size')
        nodes=[i for i,h in zip(children,expected) if t.nodes[i].hex()!=h]
        if not nodes:break
    leaves=[i-(1<<DEPTH) for i in nodes]
    if not leaves:return set(keys)
    reply=ch.call('merkle_leaves',indices=leaves)
    if len(reply)!=len(leaves):raise RuntimeError('wrong leaf reply size')
    result=set(keys)
    for i,ids in zip(leaves,reply):
        result.difference_update(t.buckets[i]);result.update(map(int,ids))
    return result

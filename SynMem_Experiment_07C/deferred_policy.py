"""Conditional signed-bucket estimate after decoding failure; not a new codec."""
import base64,struct
from cost_policy import MAX_SYMBOLS,goal,ms_cost
def count_sketch(keys,buckets):
    if buckets not in (32,128):raise ValueError('invalid sketch width')
    v=[0]*buckets
    for k in keys:v[k&(buckets-1)]+=1 if k>>63 else -1
    return v
def encode_sketch(keys,buckets):
    return base64.b64encode(struct.pack('!'+str(buckets)+'i',*count_sketch(keys,buckets))).decode('ascii')
def estimate(authority,encoded,gap,total):
    raw=base64.b64decode(encoded,validate=True)
    if len(raw)!=4*len(authority):raise ValueError('invalid sketch length')
    return min(total,max(gap,sum((a-b)**2 for a,b in zip(authority,struct.unpack('!'+str(len(authority))+'i',raw)))))
def request_estimate(gap,offset,used,buckets):
    # Only after an unsuccessful prefix and when the observed count gap
    # is small relative to that prefix; never a fault-label oracle.
    return bool(buckets and not used and 4*gap<=offset)
def next_symbols(offset,d):
    if goal(d)>MAX_SYMBOLS or offset>=MAX_SYMBOLS:return 0
    return min(MAX_SYMBOLS-offset,max(offset,goal(d)-offset))
def choose_prefix(quoted,manifest,spent,cap,count,rtt,bw):
    return count>0 and spent+quoted<=cap and ms_cost(quoted,1,count,rtt,bw)<=ms_cost(manifest,1,0,rtt,bw)

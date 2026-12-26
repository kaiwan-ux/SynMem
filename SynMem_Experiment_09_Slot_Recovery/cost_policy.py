"""Development controller: no true set difference, fault label or seed inputs."""
import base64,struct
BUCKETS=128
MAX_SYMBOLS=8192
CPU_MS_PER_SYMBOL=0.002  # fixed planning prior, not fitted to evaluation
def count_sketch(keys):
    v=[0]*BUCKETS
    for k in keys:v[k & (BUCKETS-1)]+=1 if k>>63 else -1
    return v
def encode_sketch(keys):
    return base64.b64encode(struct.pack('!128i',*count_sketch(keys))).decode('ascii')
def difference_estimate(authority,encoded,gap,total):
    raw=base64.b64decode(encoded,validate=True)
    if len(raw)!=512:raise ValueError('bad sketch length')
    return min(total,max(gap,sum((a-b)**2 for a,b in zip(authority,struct.unpack('!128i',raw)))))
def goal(d):return max(32,2*d+16)
def initial_size(d):return min(1024,goal(d))
def symbol_frame(n):return 4*((20*n+2)//3)
def ms_cost(wire_bytes,rounds,symbols,rtt,bw):
    return 8*wire_bytes/(bw*1000)+rounds*rtt+CPU_MS_PER_SYMBOL*symbols
def choose_initial(d,mq,rtt,bw,initial_rpc_cost):
    n=initial_size(d);need=goal(d)
    if need>MAX_SYMBOLS:return 0
    future=max(0,need-n)
    planned=initial_rpc_cost+(symbol_frame(future)+192 if future else 0)
    return n if ms_cost(planned,int(future>0),need,rtt,bw)<=ms_cost(mq,1,0,rtt,bw) else 0
def extension_size(n,d,cost_aware):
    return min(MAX_SYMBOLS-n,max(n,goal(d)-n) if cost_aware else n)
def allow_extension(cost,count,spent,cap,mq,rtt,bw,cost_aware):
    return spent+cost<=cap and (not cost_aware or ms_cost(cost,1,count,rtt,bw)<=ms_cost(mq,1,0,rtt,bw))

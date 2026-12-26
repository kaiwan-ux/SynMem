"""Predeclared independent scenario blocks and fault injection."""
import hashlib,random,json
from core import DurableStore,record
from agent import TOOLS,session_db,save_cache,event
FAULTS=('clean','stale','deletion','corruption','blocked_stale')
METHODS=('unchecked','checked_full','checked_rateless','synmem_deferred')
FAMILIES=list(TOOLS)
def scenarios(count=24):
    # 4 task families x 6 independent IDs; crossed size/delay assignment is a block,
    # not a full factorial. Use equal numbers for both sizes and delays.
    for i in range(count):
        f=i%4;rep=i//4
        seed=90210+i; rng=random.Random(seed)
        item=f'item{i:03d}x{rng.randrange(100000,999999)}'
        destinations=rng.sample(range(100000,999999),2)
        old,new=[f'{["wh","team","site","folder"][f]}-{v}' for v in destinations]
        yield dict(id=f'S{i:02d}',item=item,tool=FAMILIES[f],old=old,new=new,seed=seed,
                   records=160 if (rep+f)%2==0 else 1000,rtt_ms=0 if (rep+f//2)%2==0 else 40)
def map_of(values):
    m=dict(record(slot,value) for slot,value in values.items())
    if len(m)!=len(values):raise RuntimeError('compact ID collision in fixture')
    return m
def setup(s,authority_path,session_path):
    # Session 1: prior facts committed in authority and retained by client.
    rng=random.Random(s['seed'])
    values={}
    for j in range(s['records']-1):
        f=FAMILIES[j%4]; v={'item':f'distractor{j:05d}','tool':f,
                          'destination':f'dest-{rng.randrange(100000,999999)}',
                           'note':('background catalog entry ' * (3+j%17)).strip()}
        values[f'other-{j:05d}']=v
    v={'item':s['item'],'tool':s['tool'],'destination':s['old']}
    values[s['item']]=v
    store=DurableStore(str(authority_path))
    try:store.update('session-1',values,expected_epoch=0)
    finally:store.close()
    old=map_of(values);db=session_db(session_path)
    try:
        with db:
            db.execute('INSERT INTO sessions VALUES(?,?)',('learn','initial memory'))
            event(db,'learn','memory_write',v);save_cache(db,old)
    finally:db.close()
    # Session 2: trusted correction occurs independently of client.
    corrected={**v,'destination':s['new']}
    store=DurableStore(str(authority_path))
    try:
        store.update('session-2',{s['item']:corrected},expected_epoch=1)
        authoritative={int(k):b for k,b in store.db.execute('SELECT key,body FROM current')}
    finally:store.close()
    values[s['item']]=corrected;target=map_of(values)
    assert target==authoritative
    db=session_db(session_path)
    try:
        with db:
            db.execute('INSERT INTO sessions VALUES(?,?)',('correct','remote update'))
            # Note correction event occurred, but do not leak the corrected body into local history.
            event(db,'correct','sync_notice',{'epoch':2})
    finally:db.close()
    return old,target
def damaged(s,old,target,fault):
    new_key=next(k for k in target if k not in old)
    if fault=='clean':return dict(target)
    if fault in ('stale','blocked_stale'):return dict(old)
    m=dict(target)
    if fault=='deletion':del m[new_key]
    elif fault=='corruption':
        # Retain original ID but replace canonical body with wrong destination.
        old_body=next(b for k,b in old.items() if k not in target)
        m[new_key]=old_body
    else:raise ValueError(fault)
    return m
def request(s):
    verbs={'route_package':'Route the package','assign_ticket':'Assign the ticket',
           'schedule_visit':'Schedule the visit','store_document':'Store the document'}
    return f"{verbs[s['tool']]} {s['item']} using its current approved destination from memory."

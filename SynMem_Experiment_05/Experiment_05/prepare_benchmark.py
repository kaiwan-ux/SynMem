"""Create a frozen, source-conditioned benchmark adaptation without evaluating outputs."""
import argparse,collections,hashlib,json,random,subprocess
from pathlib import Path

def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def sha(x):return hashlib.sha256(x).hexdigest()
def order(seed,x):return sha(f'{seed}|{x}'.encode())
def lines(p):
    with p.open(encoding='utf-8-sig') as f:
        for i,line in enumerate(f,1):
            if line.strip():
                try:yield json.loads(line)
                except ValueError as e:raise ValueError(f'{p}:{i}') from e
def write_jsonl(p,rs):
    with p.open('w',encoding='utf-8') as f:
        for x in rs:f.write(canonical(x)+'\n')
def schema_clean(value):
    # Keep documented schema, not example calls, labels, or QA annotations.
    if isinstance(value,dict):
        out={}
        for k,v in value.items():
            if k in ('examples','example','grounding_info','tool_call'):continue
            if k in ('properties','$defs','definitions','patternProperties') and isinstance(v,dict):
                out[k]={name:schema_clean(spec) for name,spec in v.items()}
            else:out[k]=schema_clean(v)
        return out
    if isinstance(value,list):return [schema_clean(v) for v in value]
    return value
def schema(q):
    s=q['target_tool_schema']
    if isinstance(s,list) and len(s)==1:s=s[0]
    if isinstance(s,str):s=json.loads(s)
    if isinstance(s,dict) and 'function' in s and isinstance(s['function'],dict):s=s['function']
    if not isinstance(s,dict) or not isinstance(s.get('name'),str) or 'parameters' not in s:raise ValueError('unsupported_schema')
    if s['name']!=q['tool_call']['name']:raise ValueError('schema_name_mismatch')
    return schema_clean({k:s[k] for k in ('name','description','parameters') if k in s})
def normalize_args(x):
    if isinstance(x,str):x=json.loads(x)
    if not isinstance(x,dict):raise ValueError('arguments_not_object')
    canonical(x)
    return x
def groups(turns):
    # Entire user-led exchanges are one record (no orphan assistant/tool messages).
    out=[];cur=[];has_user=False
    for t in turns:
        if not isinstance(t,dict) or 'role' not in t:raise ValueError('invalid_turn')
        role=t['role']
        if role=='user':
            if has_user and cur:out.append(cur);cur=[]
            has_user=True
        clean={k:t[k] for k in ('role','content','name','tool_calls','tool_call_id','function_call') if k in t}
        cur.append(clean)
    if cur:out.append(cur)
    return out
def available_schema_pool(qa):
    result={}
    for q in qa:
        try:
            s=schema(q)
            result.setdefault(s['name'],s)
        except (ValueError,KeyError,TypeError):pass
    return result
def components(tasks):
    # Connected components of any shared included session. Avoid independent-task CI assumption.
    parent=list(range(len(tasks)));seen={}
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,t in enumerate(tasks):
        for src in ['session:'+x for x in t['session_ids']]+['source:'+x for x in t.get('context_source_ids',[])]:
            if src in seen:parent[find(i)]=find(seen[src])
            else:seen[src]=i
    for i,t in enumerate(tasks):t['cluster']=f'cluster-{find(i):04d}'
def build(data,seed,main_n,pilot_n,excluded_q,excluded_src,max_chars):
    qp=data/'qa_dataset.jsonl';cp=data/'Mem2ACT_conversation.jsonl'
    qa=list(lines(qp));sessions=list(lines(cp));pool=available_schema_pool(qa)
    if len(pool)<4:raise ValueError('Need at least 4 different valid tool schemas')
    by_src=collections.defaultdict(set);by_session={}
    for idx,s in enumerate(sessions):
        si=str(s['session_id'])
        if si in by_session:raise ValueError('Duplicate session_id')
        by_session[si]=(idx,s)
        for src in s['original_conversation_ids']:by_src[str(src)].add(si)
    seen=set();rejected=collections.Counter();eligible=[]
    for q in sorted(qa,key=lambda q:order(seed,str(q['qa_id']))):
        try:
            qi=str(q['qa_id'])
            if qi in seen:raise ValueError('duplicate_qa_id')
            seen.add(qi)
            srcs={str(x) for x in q['source_conversation_ids']}
            if qi in excluded_q or srcs&excluded_src:raise ValueError('earlier_exclusion')
            if not srcs or not all(x in by_src for x in srcs):raise ValueError('missing_source_mapping')
            sess=set().union(*(by_src[x] for x in srcs))
            if sess&excluded_src:raise ValueError('earlier_exclusion')
            ranked=sorted(sess,key=lambda s:by_session[s][0])
            if any(set(map(str,by_session[s][1]['original_conversation_ids']))&excluded_src for s in ranked):raise ValueError('earlier_exclusion')
            blocks=[]
            for s in ranked:blocks.extend(groups(by_session[s][1]['turns']))
            if len(blocks)<4:raise ValueError('history_too_short')
            expected={'name':q['tool_call']['name'],'arguments':normalize_args(q['tool_call']['arguments'])}
            target=schema(q)
            alternatives=sorted((n for n in pool if n!=target['name']),key=lambda n:order(seed,qi+'|'+n))[:3]
            tools=[target]+[pool[n] for n in alternatives]
            tools.sort(key=lambda s:order(seed,qi+'|tool|'+s['name']))
            query=q['query']
            if not isinstance(query,str) or not query.strip():raise ValueError('empty_query')
            # Conservative character cap applied to unaltered complete prompt; no label-dependent filtering.
            if len(canonical({'history':blocks,'tools':tools,'query':query}))>max_chars:raise ValueError('history_schema_char_cap')
            context_sources=sorted(set().union(*(set(map(str,by_session[s][1]['original_conversation_ids'])) for s in ranked)))
            eligible.append(dict(task_id=qi,source_ids=sorted(srcs),context_source_ids=context_sources,session_ids=ranked,history=blocks,
                query=query,tools=tools,expected=expected,level=q.get('complexity_metadata',{}).get('level','unknown')))
        except (KeyError,TypeError,ValueError) as e:rejected[str(e) if isinstance(e,ValueError) else type(e).__name__]+=1
    if rejected.get('duplicate_qa_id'):raise ValueError('Duplicate QA identifiers in source')
    pilot=eligible[:pilot_n]
    pilot_sessions=set(s for t in pilot for s in t['session_ids'])
    pilot_sources=set(s for t in pilot for s in t['context_source_ids'])
    remainder=[t for t in eligible[pilot_n:] if not set(t['session_ids'])&pilot_sessions and not set(t['context_source_ids'])&pilot_sources]
    main=remainder[:main_n]
    if len(pilot)!=pilot_n or len(main)!=main_n:raise ValueError(f'Only {len(eligible)} eligible; {len(pilot)} pilot and {len(remainder)} disjoint main available. Rejected: {dict(rejected)}. Inspect source and report; do not quietly shrink.')
    for name,ts in [('pilot',pilot),('main',main)]:
        components(ts)
        for t in ts:t['split']=name
    try:revision=subprocess.check_output(['git','-C',str(data),'rev-parse','HEAD'],stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.CalledProcessError):revision=None
    meta=dict(dataset_kind='fixture' if all(str(q['qa_id']).startswith('qa_fixture_') for q in qa) else 'external_adaptation',benchmark='Mem2ActBench source-conditioned adaptation',source_url='https://github.com/Cantaloupe-M/Mem2ActBench',
              source_revision=revision,source_hashes={p.name:sha(p.read_bytes()) for p in (qp,cp)},seed=seed,
              total_qa=len(qa),eligible=len(eligible),rejected=dict(rejected),main_available_disjoint=len(remainder),
              main_n=main_n,pilot_n=pilot_n,max_chars=max_chars,excluded_qa=sorted(excluded_q),excluded_sources=sorted(excluded_src),
              old_overlap_status='exclusion lists supplied; completeness must be verified by researcher' if excluded_q or excluded_src else 'unknown; earlier task overlap not excluded',
              scope='Uses complete sessions containing annotated source IDs, plus target schema and three fixed distractor schemas; not an end-to-end retriever benchmark.')
    return pilot+main,meta
def load_ids(path):
    return set(x.strip() for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.startswith('#')) if path else set()
def main():
    p=argparse.ArgumentParser();p.add_argument('--data-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--main-n',type=int,default=200);p.add_argument('--pilot-n',type=int,default=12)
    p.add_argument('--seed',type=int,default=521217);p.add_argument('--max-chars',type=int,default=36000)
    p.add_argument('--exclude-qa',type=Path);p.add_argument('--exclude-sources',type=Path);a=p.parse_args()
    if a.main_n<1 or a.pilot_n<1:raise ValueError('Invalid group sizes')
    tasks,meta=build(a.data_dir,a.seed,a.main_n,a.pilot_n,load_ids(a.exclude_qa),load_ids(a.exclude_sources),a.max_chars)
    a.out.mkdir(parents=True,exist_ok=False)
    write_jsonl(a.out/'tasks.jsonl',tasks)
    meta['tasks_sha256']=sha((a.out/'tasks.jsonl').read_bytes())
    (a.out/'dataset_metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(meta,indent=2,ensure_ascii=False));print(f'Frozen {len(tasks)} tasks in {a.out}')
if __name__=='__main__':main()

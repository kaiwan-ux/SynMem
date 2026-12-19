"""Offline deterministic scoring, paired analysis and publication-friendly plots."""
import argparse,collections,csv,json,math,random,re,statistics
from pathlib import Path
from prepare_benchmark import canonical,sha,lines
from run import ARMS,load_records,EXPECTED

def require(x,msg):
    if not x:raise ValueError(msg)
def export(p,rs):
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def unique_pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate key')
        out[k]=v
    return out
def score(content,finish,expected,allowed):
    if finish=='length':return 'truncated',False,False,None
    if not isinstance(content,str):return 'invalid_json',False,False,None
    s=content.strip()
    m=re.fullmatch(r'```(?:json)?\s*\n(.*?)\n```',s,flags=re.S|re.I)
    if m:s=m.group(1).strip()
    try:
        data=json.loads(s,object_pairs_hook=unique_pairs,parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
        if not isinstance(data,dict) or set(data)!=set(('name','arguments')) or not isinstance(data['name'],str) or not isinstance(data['arguments'],dict):raise ValueError('shape')
        canonical(data)
    except (ValueError,TypeError,OverflowError):return 'invalid_json',False,False,None
    if data=={'name':'ABSTAIN','arguments':{}}:return 'abstain',False,False,data
    if data['name'] not in allowed:return 'unknown_tool',False,False,data
    tool=data['name']==expected['name']
    args=canonical(data['arguments'])==canonical(expected['arguments'])
    return ('exact' if tool and args else 'wrong_arguments' if tool else 'wrong_tool'),tool,args,data
def ci_cluster(values,seed=52121,B=5000):
    # Paired task difference resampled by connected components of shared sessions.
    groups=collections.defaultdict(list)
    for cl,val in values:groups[cl].append(val)
    gs=list(groups.values());n=len(gs)
    if n<10:return None,None,n
    summary=[(sum(g),len(g)) for g in gs];rng=random.Random(seed);dist=[]
    for _ in range(B):
        sample=rng.choices(summary,k=n)
        dist.append(100*sum(x[0] for x in sample)/sum(x[1] for x in sample))
    dist.sort();return dist[int(.025*B)],dist[min(B-1,int(.975*B))],n
def mcnemar(b,c):
    n=b+c
    if not n:return 1.
    return min(1.,2*sum(math.comb(n,k) for k in range(min(b,c)+1))/2**n)
def analyze(p):
    meta=json.loads((p/'run_metadata.json').read_text(encoding='utf-8'));frozen=meta['frozen']
    require(meta['status']=='COMPLETE','Run not complete; resume rather than dropping unsuccessful requests')
    require(frozen['source_sha256']==EXPECTED,'Source lineage mismatch')
    require(sha((p/'plan.jsonl').read_bytes())==meta['plan_sha256'],'Plan hash mismatch')
    plan=list(lines(p/'plan.jsonl'));responses=load_records(p/'responses.jsonl')
    require(len(plan)==meta['planned_tasks'] and len({t['task_id'] for t in plan})==len(plan),'Task count')
    require(len(responses)==meta['planned_unique_calls']==meta['completed_unique_calls'],'Response count')
    used=set();raw=[]
    for t in plan:
        require(t['prompt_ids']['clean']==t['prompt_ids']['synmem'],'Clean/SynMem prompt mismatch')
        require(all(t['memory'][a]['exact'] and t['memory'][a]['verified'] for a in ('synmem','full','indexed')),'Authority state mismatch')
        require(t['erased_blocks']==len(t['erased_slots']),'Fault size')
        require(set(t['prompt_ids'])==set(ARMS) and set(t['prompt_ids'].values())==set(t['prompts']),'Arm mapping')
        for ph,msgs in t['prompts'].items():require(sha(canonical(msgs).encode())==ph,'Prompt hash')
        for m in frozen['config']['models']:
            model=m['id']
            for arm in ARMS:
                ph=t['prompt_ids'][arm];key=sha(canonical([t['task_id'],model,ph]).encode())
                x=responses[key];require((x['task_id'],x['model'],x['prompt_id'])==(t['task_id'],model,ph),'Response identity')
                used.add(key);res=x['response']
                inp=json.loads(t['prompts'][ph][1]['content']);allowed={s['name'] for s in inp['available_tools']}
                require(len(allowed)==4 and t['expected']['name'] in allowed,'Candidate tool set')
                outcome,tool,args,pred=score(res['content'],res['finish_reason'],t['expected'],allowed)
                raw.append(dict(task_id=t['task_id'],cluster=t['cluster'],level=t['level'],model=model,returned_model=res.get('returned_model'),
                                arm=arm,request_key=key,prompt_id=ph,blocks=t['n_blocks'],erased_blocks=t['erased_blocks'],
                                exact_state=t['memory'][arm]['exact'],fallback=t['memory'][arm].get('fallback',''),
                                outcome=outcome,exact=outcome=='exact',tool_correct=tool,args_exact=args,
                                prediction=canonical(pred),finish_reason=res['finish_reason'],prompt_tokens=res.get('usage',{}).get('prompt_tokens',''),completion_tokens=res.get('usage',{}).get('completion_tokens','')))
    require(used==set(responses) and len(raw)==meta['planned_logical_rows'],'Unplanned/missing logical rows')
    export(p/'raw_scores.csv',raw)
    summaries=[]
    for model in [m['id'] for m in frozen['config']['models']]:
        for arm in ARMS:
            q=[x for x in raw if x['model']==model and x['arm']==arm]
            counts=collections.Counter(x['outcome'] for x in q)
            correct=sum(x['exact'] for x in q)
            summaries.append(dict(model=model,arm=arm,n=len(q),exact=correct,accuracy_pct=100*correct/len(q),tool_correct=sum(x['tool_correct'] for x in q),abstain=counts['abstain'],invalid_json=counts['invalid_json'],truncated=counts['truncated'],unknown_tool=counts['unknown_tool'],wrong_tool=counts['wrong_tool'],wrong_arguments=counts['wrong_arguments']))
    export(p/'model_summary.csv',summaries)
    paired=[]
    by=collections.defaultdict(dict)
    for x in raw:by[(x['model'],x['task_id'])][x['arm']]=x
    for model in [m['id'] for m in frozen['config']['models']]:
        for comparison in ('lossy','raw','no_memory'):
            vals=[];b=c=both=neither=0
            for (m,tid),v in by.items():
                if m!=model:continue
                require(v['synmem']['exact']==v['clean']['exact'],'Identical prompts not reused')
                a=int(v['synmem']['exact']);z=int(v[comparison]['exact'])
                vals.append((v['synmem']['cluster'],a-z))
                b+=a==1 and z==0;c+=a==0 and z==1;both+=a==z==1;neither+=a==z==0
            lo,hi,clusters=ci_cluster(vals);n=len(vals)
            paired.append(dict(model=model,comparison='synmem_minus_'+comparison,n=n,both_correct=both,synmem_only=b,comparison_only=c,both_wrong=neither,
                delta_pp=100*(b-c)/n,cluster_count=clusters,cluster_bootstrap_lo=lo,cluster_bootstrap_hi=hi,
                exact_mcnemar_p=mcnemar(b,c) if clusters==n else '',p_note='exploratory; independent-task assumption' if clusters==n else 'not calculated: shared source sessions'))
    export(p/'paired_comparison.csv',paired)
    levels=[]
    for (m,l,a),q in group(raw,('model','level','arm')).items():
        levels.append(dict(model=m,level=l,arm=a,n=len(q),exact=sum(x['exact'] for x in q),accuracy_pct=100*sum(x['exact'] for x in q)/len(q)))
    export(p/'level_summary.csv',levels)
    mem=[]
    for arm in ('clean','lossy','raw','synmem','full','indexed','no_memory'):
        data=[x['memory'][arm] for x in plan]
        mem.append(dict(arm=arm,n=len(data),exact=sum(x['exact'] for x in data),fallback=sum(x.get('fallback',False) for x in data),median_payload_bytes=statistics.median([x['payload_bytes'] for x in data]) if 'payload_bytes' in data[0] else ''))
    export(p/'memory_summary.csv',mem)
    cluster_sizes=collections.Counter(x['cluster'] for x in plan)
    returned=collections.Counter((x['model'],str(x['response'].get('returned_model'))) for x in responses.values())
    report=['# Experiment 05 — downstream evaluation','',('**MOCK FIXTURE: NOT RESEARCH EVIDENCE**' if frozen['mock'] else 'Actual configured provider responses.'),'',
            f'Tasks: {len(plan)}; models: {len(frozen["config"]["models"])}; logical rows: {len(raw)}; unique requests: {len(responses)}; source-session clusters: {len(cluster_sizes)} (largest: {max(cluster_sizes.values())}).',
            f'Provider-returned model IDs: {dict(returned)}.','',
            '| Model | Arm | Exact | Accuracy | Abstained | Invalid/truncated |','|---|---|---:|---:|---:|---:|']
    for x in summaries:report.append(f'| {x["model"]} | {x["arm"]} | {x["exact"]}/{x["n"]} | {x["accuracy_pct"]:.2f}% | {x["abstain"]} | {x["invalid_json"]+x["truncated"]} |')
    report+=['','Primary contrast is SynMem minus lossy within each model; other contrasts are diagnostic. Same prompt within task/model reuses response, so clean/SynMem equality is by construction, not model equivalence. Full/indexed state checks imply the same clean prompt; no extra model calls. Cluster bootstrap is descriptive, not a guarantee of sampling independence; no McNemar p for shared clusters. No claim of equivalence from nonsignificance. No actual tools executed.']
    (p/'analysis_report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print('\n'.join(report))
    return summaries,paired
def group(rows,keys):
    out=collections.defaultdict(list)
    for r in rows:out[tuple(r[k] for k in keys)].append(r)
    return out
def plot(p,summaries,paired):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    models=list(dict.fromkeys(x['model'] for x in summaries))
    arms=['no_memory','lossy','raw','synmem','clean'];names=['No memory','Lossy','Raw','SynMem','Clean']
    fig,axes=plt.subplots(1,len(models),figsize=(6*len(models),4.7),sharey=True,squeeze=False)
    for ax,model in zip(axes[0],models):
        s={x['arm']:x for x in summaries if x['model']==model}
        bars=ax.bar(names,[s[a]['accuracy_pct'] for a in arms],color=['#94a3b8','#b77938','#64748b','#198754','#77ae92'])
        for bar,a in zip(bars,arms):ax.text(bar.get_x()+bar.get_width()/2,bar.get_height()+1,f'{s[a]["exact"]}/{s[a]["n"]}',ha='center',fontsize=9)
        ax.set_ylim(0,110);ax.set_title(model);ax.tick_params(axis='x',rotation=25);ax.grid(axis='y',alpha=.2)
    axes[0][0].set_ylabel('Exact proposed tool calls (%)')
    fig.suptitle('Matched downstream task accuracy (clean and SynMem share identical prompts)')
    fig.tight_layout()
    for ext in ('png','svg'):fig.savefig(p/f'accuracy_by_model.{ext}',dpi=200)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.6));vals=[x for x in paired if x['comparison']=='synmem_minus_lossy']
    for i,x in enumerate(vals):
        d=x['delta_pp'];lo=x['cluster_bootstrap_lo'];hi=x['cluster_bootstrap_hi']
        if lo is not None:ax.hlines(i,lo,hi,color='#198754',lw=2)
        ax.plot(d,i,'o',color='#198754');ax.annotate(f'{d:+.1f} pp',(d,i),xytext=(7,7),textcoords='offset points')
    ax.axvline(0,color='#64748b',linestyle='--');ax.set_yticks(range(len(vals)),[x['model'] for x in vals]);ax.set_xlabel('SynMem minus lossy accuracy (percentage points)');ax.set_title('Primary paired contrast (source-cluster bootstrap where available)');ax.grid(axis='x',alpha=.2);fig.tight_layout()
    for ext in ('png','svg'):fig.savefig(p/f'paired_effect.{ext}',dpi=200)
    plt.close(fig)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('run_dir',type=Path);ap.add_argument('--plots',action='store_true');a=ap.parse_args()
    summary,paired=analyze(a.run_dir)
    if a.plots:plot(a.run_dir,summary,paired)

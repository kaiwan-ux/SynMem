"""Audit, summarize, and pack E10 outputs. No conclusions based on incomplete runs."""
import argparse,csv,json,math,random,statistics,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from benchmark import cases,key,METHODS,source_hash

def pct(x,n):return 100*x/n if n else None
def quantile(x,p):
    if not x:return None
    a=sorted(x);i=(len(a)-1)*p;lo=int(i);hi=math.ceil(i)
    return a[lo]+(a[hi]-a[lo])*(i-lo)
def mean(xs):return statistics.mean(xs) if xs else None
def summary(rows):
    steps=[s for r in rows for s in r['steps']];c=Counter(s['outcome'] for s in steps)
    tasks=success=0
    for r in rows:
        groups=defaultdict(list)
        for s in r['steps']:groups[s['job']].append(s)
        tasks+=len(groups)
        success+=sum(len(g)==3 and all(x['outcome']=='correct' for x in g) for g in groups.values())
    n=len(steps)
    return dict(runs=len(rows),opportunities=n,correct=c['correct'],wrong=c['wrong'],refused=c['refused'],no_action=c['no_action'],
        correct_pct=pct(c['correct'],n),wrong_pct=pct(c['wrong'],n),refusal_pct=pct(c['refused'],n),
        wrong_among_actions_pct=pct(c['wrong'],c['wrong']+c['correct']),
        workflows=tasks,successful_workflows=success,workflow_success_pct=pct(success,tasks),
        retrieved_current_but_wrong=sum(s['reason']=='current' and s['outcome']=='wrong' for s in steps),
        ttl_hits=sum(s['reason']=='TTL hit' for s in steps),
        repair_count=sum(s['reason']=='manifest repair' for s in steps),
        incomplete_cache_before=sum(s['cache_exact_before'] is False for s in steps),
        query_bytes_per_op=mean([s['query_bytes'] for s in steps]),push_bytes_per_op=mean([s['push_bytes'] for s in steps]),
        traffic_bytes_per_op=mean([s['query_bytes']+s['push_bytes'] for s in steps]),
        amortized_bytes_with_warm=(sum(r['warm_bytes'] for r in rows)+sum(s['query_bytes']+s['push_bytes'] for s in steps))/n,
        warm_bytes_per_run=mean([r['warm_bytes'] for r in rows]),warm_ms_per_run=mean([r['warm_ms'] for r in rows]),authority_setup_ms_per_run=mean([r['authority_setup_ms'] for r in rows]),
        calls_per_op=mean([s['calls'] for s in steps]),decision_median_ms=quantile([s['decision_ms'] for s in steps],.5),
        decision_p95_ms=quantile([s['decision_ms'] for s in steps],.95),
        modeled_median_ms=quantile([s['modeled_ms'] for s in steps],.5),modeled_p95_ms=quantile([s['modeled_ms'] for s in steps],.95),
        update_ms_per_op=mean([s['write_ms'] for s in steps]),commitment_ms_per_op=mean([s['digest_ms'] for s in steps]),
        checkpoint_ms_per_op=mean([s['checkpoint_ms']+s['restore_ms'] for s in steps]),
        online_opportunities=sum(not s['offline'] for s in steps),offline_opportunities=sum(s['offline'] for s in steps),
        writes=sum(s['writers'] for s in steps),conflicts=sum(s['conflicts'] for s in steps),crashes=sum(s['crash'] for s in steps))
def write_csv(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def bootstrap(vals):
    if len(vals)<2:return (None,None)
    rng=random.Random(48210);samples=[mean(rng.choices(vals,k=len(vals))) for _ in range(3000)]
    return quantile(samples,.025),quantile(samples,.975)
def paired(rows):
    blocks=defaultdict(dict)
    for r in rows:blocks[key(r)[:-1]][r['method']]=r
    output=[]
    for comp in METHODS:
        if comp=='Whole state':continue
        for profile in ['all']+sorted({r['profile'] for r in rows}):
            clusters=defaultdict(list);both=0;bytes_both=[];time_both=[]
            for k,m in blocks.items():
                if profile!='all' and k[2]!=profile:continue
                if 'Whole state' not in m or comp not in m:continue
                a,b=m['Whole state'],m[comp]
                x,y=summary([a]),summary([b])
                clusters[k[1]].append((x['wrong_pct']-y['wrong_pct'],x['correct_pct']-y['correct_pct'],x['workflow_success_pct']-y['workflow_success_pct'],x['traffic_bytes_per_op']-y['traffic_bytes_per_op']))
                for u,v in zip(a['steps'],b['steps']):
                    if u['outcome']==v['outcome']=='correct':
                        both+=1;bytes_both.append(u['query_bytes']+u['push_bytes']-v['query_bytes']-v['push_bytes'])
                        time_both.append(u['modeled_ms']-v['modeled_ms'])
            if not clusters:continue
            c=[[mean([v[i] for v in vs]) for i in range(4)] for vs in clusters.values()]
            result=dict(comparator=comp,profile=profile,seed_clusters=len(c),matched_blocks=sum(map(len,clusters.values())),both_correct_opportunities=both)
            for i,name in enumerate(('wrong_pp','correct_pp','workflow_pp','traffic_bytes')):
                x=[v[i] for v in c];lo,hi=bootstrap(x);result.update({name:mean(x),name+'_ci_low':lo,name+'_ci_high':hi})
            result.update(both_correct_traffic_delta=mean(bytes_both),both_correct_modeled_ms_delta=mean(time_both))
            output.append(result)
    return output
def audit(rows,meta):
    expected=set(cases(meta['mode']));seen=set();blocks=defaultdict(list)
    for r in rows:
        k=key(r)
        assert k in expected and k not in seen,'unexpected or duplicate key';seen.add(k)
        assert len(r['steps'])==r['tasks']*3
        assert [s['step'] for s in r['steps']]==list(range(1,len(r['steps'])+1))
        for s in r['steps']:
            if s['outcome']=='correct':assert s['selected']==s['expected']
            elif s['outcome']=='wrong':assert s['selected'] is not None and s['selected']!=s['expected']
            else:assert s['selected'] is None and s['outcome'] in ('refused','no_action')
            if r['method'] in ('Direct','Whole state'):assert s['outcome']!='wrong'
            if r['method']=='Whole state' and s['outcome']!='refused':assert s['cache_exact_after'] is True
        blocks[k[:-1]].append(r)
    for block in blocks.values():
        oracle=[(s['step'],s['expected_id'],s['epoch'],s['job'],s['stage'],s['offline'],s['crash']) for s in block[0]['steps']]
        for r in block:
            assert r['schedule_hash']==block[0]['schedule_hash']
            assert oracle==[(s['step'],s['expected_id'],s['epoch'],s['job'],s['stage'],s['offline'],s['crash']) for s in r['steps']]
    return dict(status='complete' if seen==expected else 'incomplete',expected_runs=len(expected),observed_runs=len(seen),
                matched_blocks=sum(len(x)==len(METHODS) for x in blocks.values()),missing_runs=len(expected-seen),
                source_matches=meta['source_hash']==source_hash(),mode=meta['mode'])
def figures(out,overall):
    try:import matplotlib.pyplot as plt
    except ImportError:return 'matplotlib unavailable; CSVs complete'
    labels=[r['method'] for r in overall];x=range(len(labels))
    fig,ax=plt.subplots(figsize=(10,4.3));bottom=[0]*len(labels)
    for name,color in [('correct','#287744'),('wrong','#b64148'),('refused','#607993'),('no_action','#999999')]:
        vals=[pct(r[name],r['opportunities']) for r in overall];ax.bar(x,vals,bottom=bottom,label=name.replace('_',' '),color=color)
        bottom=[a+b for a,b in zip(bottom,vals)]
    ax.set_xticks(list(x),labels,rotation=17,ha='right');ax.set_ylabel('All opportunities (%)');ax.legend(ncol=4,loc='upper center',bbox_to_anchor=(.5,1.16));fig.tight_layout();fig.savefig(out/'outcomes.pdf');plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4.5))
    for r in overall:ax.scatter(r['traffic_bytes_per_op'],r['modeled_median_ms'],s=54,label=r['method'])
    ax.set_xscale('symlog',linthresh=1);ax.set_xlabel('Mean request + push bytes / opportunity');ax.set_ylabel('Median modeled decision latency (ms)');ax.legend(fontsize=8);fig.tight_layout();fig.savefig(out/'cost_tradeoff.pdf');plt.close(fig)
    return 'PDF plots generated'
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--pack',action='store_true');a=p.parse_args();out=a.out
    meta=json.loads((out/'metadata.json').read_text());rows=[json.loads(s) for s in (out/'trials.jsonl').read_text().splitlines()]
    v=audit(rows,meta)
    if not v['source_matches']:raise SystemExit('Benchmark source differs from run source.')
    (out/'validation.json').write_text(json.dumps(v,indent=2))
    print(json.dumps(v,indent=2))
    if v['status']!='complete':raise SystemExit('Incomplete run: resume before interpreting results.')
    overall=[dict(method=m,**summary([r for r in rows if r['method']==m])) for m in METHODS]
    write_csv(out/'overall.csv',overall)
    groups=defaultdict(list)
    for r in rows:groups[(r['method'],r['profile'],r['n'],r['rtt'])].append(r)
    write_csv(out/'by_condition.csv',[dict(method=k[0],profile=k[1],n=k[2],rtt=k[3],**summary(rs)) for k,rs in sorted(groups.items())])
    groups=defaultdict(list)
    for r in rows:
        for online in (True,False):
            ss=[s for s in r['steps'] if (not s['offline'])==online]
            if ss:groups[(r['method'],online)].append(ss)
    write_csv(out/'by_availability.csv',[dict(method=k[0],online=k[1],opportunities=sum(map(len,ss)),**{o:sum(s['outcome']==o for group in ss for s in group) for o in ('correct','wrong','refused','no_action')}) for k,ss in sorted(groups.items())])
    write_csv(out/'paired.csv',paired(rows))
    print(figures(out,overall))
    if a.pack:
        files=['metadata.json','trials.jsonl','validation.json','overall.csv','by_condition.csv','by_availability.csv','paired.csv','outcomes.pdf','cost_tradeoff.pdf']
        dst=out.parent/(out.name+'_review.zip')
        with zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as z:
            for f in files:
                if (out/f).exists():z.write(out/f,f)
        print('Share this file:',dst.resolve())
if __name__=='__main__':main()

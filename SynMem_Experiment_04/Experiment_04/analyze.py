"""Audit complete raw files and generate descriptive, paper-friendly summaries."""
import argparse,csv,json,statistics as st,collections,itertools,math
from pathlib import Path
from run import METHODS,POLICIES,SCHEDULES,EXPECTED

def read(p):return list(csv.DictReader(p.open(encoding='utf-8',newline='')))
def yes(x):return x=='True'
def require(cond,msg):
    if not cond:raise ValueError(msg)
def export(p,rows):
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def category(r):
    if r['outcome']=='refused':return 'refused'
    if r['outcome']=='wrong_release':return 'wrong_release'
    if r['outcome']=='exact_release':return 'latest_exact' if yes(r['latest_exact_release']) else 'older_exact'
    raise ValueError('Unknown outcome '+r['outcome'])
def summarize(rows,keys):
    groups=collections.defaultdict(list)
    for r in rows:groups[tuple(r[k] for k in keys)].append(r)
    out=[]
    for k,v in sorted(groups.items()):
        counts=collections.Counter(map(category,v))
        times=[float(r['e2e_ms']) for r in v]
        out.append(dict(zip(keys,k))|dict(n=len(v),latest_exact=counts['latest_exact'],older_exact=counts['older_exact'],
            refused=counts['refused'],wrong_release=counts['wrong_release'],exact_total=counts['latest_exact']+counts['older_exact'],
            fresh_retry_trials=sum(int(r['freshness_retries'])>0 for r in v),median_ms=st.median(times),min_ms=min(times),max_ms=max(times),
            median_attempts=st.median(int(r['attempts']) for r in v)))
    return out
def audit(p,meta,r,c):
    cfg=meta['config'];require(meta['status']=='COMPLETE','Run incomplete')
    require(meta['source_sha256']==EXPECTED,'Source mismatch')
    keys=('records','difference','seed','schedule','method','policy')
    expected=set(itertools.product(map(str,cfg['records']),map(str,cfg['differences']),map(str,range(cfg['repeats'])),cfg['schedules'],METHODS,POLICIES))
    got=[tuple(x[k] for k in keys) for x in r]
    require(set(got)==expected and len(got)==len(expected)==meta['planned_rows']==meta['completed_rows'],'Missing/duplicate/unplanned trials')
    for x in r:
        a=json.loads(x['attempt_log']);last=a[-1]
        require(len(a)==int(x['attempts']) and 1<=len(a)<=2,'Invalid attempt count')
        require(int(x['selected_epoch'])==last['selected_epoch'],'Selected epoch mismatch')
        require(x['outcome'] in ('exact_release','wrong_release','refused'),'Invalid outcome')
        release=x['outcome']!='refused'
        require(yes(x['stale_release'])==(release and x['selected_epoch']!=x['decision_epoch']),'Staleness flag mismatch')
        require(yes(x['latest_exact_release'])==(x['outcome']=='exact_release' and x['selected_epoch']==x['decision_epoch']),'Latest flag mismatch')
        require((x['outcome']=='exact_release')==(release and last['oracle_match']),'Exact release mismatch')
        if release:require(last['candidate_returned'] and last['verified'] is True,'Release missing native gate')
        require(math.isfinite(float(x['e2e_ms'])) and float(x['e2e_ms'])>=0,'Invalid latency')
        commit=x['schedule'] not in ('quiescent','rollback_after_meta')
        require(yes(x['writer_committed'])==commit and int(x['decision_epoch'])==(2 if commit else 1),'Commit schedule mismatch')
        require(yes(x['writer_rolled_back'])==(x['schedule']=='rollback_after_meta'),'Rollback mismatch')
        require((x['trigger']=='none')==(x['schedule']=='quiescent'),'Trigger mismatch')
        if x['policy']=='snapshot_recheck' and release:require(last['recheck_epoch']==last['selected_epoch'],'Recheck release mismatch')
    require(len(c)==cfg['writer_conflict_repeats']==meta['planned_conflicts']==meta['completed_conflicts'],'Conflict count mismatch')
    require({int(x['seed']) for x in c}==set(range(len(c))),'Conflict seed coverage')
    for x in c:
        expected_pass=(sorted([x['writer0'],x['writer1']])==['committed','stale_refused'] and x['final_epoch']=='2' and yes(x['oracle_exact']) and yes(x['recovery_exact']))
        require(yes(x['pass_check'])==expected_pass,'Conflict pass flag mismatch')
    return len(expected)

def plots(p,r):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    names={'native_unpinned':'Native / unpinned','snapshot_pinned':'Pinned snapshot','snapshot_recheck':'Pinned + epoch recheck'}
    methods={'synmem':'SynMem','full':'Full scan','indexed':'Indexed'}
    colors={'latest_exact':'#198754','older_exact':'#e5a63d','refused':'#64748b','wrong_release':'#c83b45'}
    labels={'latest_exact':'Exact at decision epoch','older_exact':'Exact older epoch','refused':'Integrity refusal','wrong_release':'Incorrect release'}
    fig,axes=plt.subplots(3,1,figsize=(12,9),sharex=True)
    scheds=[s for s in SCHEDULES if any(x['schedule']==s for x in r)]
    for ax,m in zip(axes,METHODS):
        for i,pcy in enumerate(POLICIES):
            xs=[j*4+i for j in range(len(scheds))];bottom=[0]*len(xs)
            for cat in colors:
                vals=[]
                for s in scheds:
                    v=[x for x in r if x['method']==m and x['policy']==pcy and x['schedule']==s]
                    vals.append(sum(category(x)==cat for x in v)/len(v))
                ax.bar(xs,vals,bottom=bottom,color=colors[cat],width=.83,label=labels[cat] if i==0 else None)
                bottom=[a+b for a,b in zip(bottom,vals)]
        ax.set_title(methods[m],loc='left',fontweight='bold');ax.set_ylim(0,1.05);ax.yaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis='y',alpha=.18)
    tick=[j*4+i for j in range(len(scheds)) for i in range(3)]
    axes[-1].set_xticks(tick,['U','P','R']*len(scheds))
    ax=axes[-1]
    for j,s in enumerate(scheds):ax.text(j*4+1,-.19,s.replace('_','\n'),transform=ax.get_xaxis_transform(),ha='center',va='top',fontsize=9)
    handles,leg=axes[0].get_legend_handles_labels()
    fig.legend(handles,leg,loc='upper center',ncol=4,frameon=False,bbox_to_anchor=(.5,.97))
    fig.suptitle('Concurrent recovery outcome by schedule',y=.995)
    fig.text(.5,.03,'U: native unpinned   P: pinned snapshot   R: pinned + epoch recheck | equal-weight configured workload trials',ha='center',fontsize=10)
    fig.subplots_adjust(top=.90,bottom=.19,hspace=.28)
    for ext in ('png','svg'):fig.savefig(p/f'concurrency_outcomes.{ext}',dpi=200,bbox_inches='tight')
    plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(14,4.8),sharey=True)
    for ax,m in zip(axes,METHODS):
        for i,pcy in enumerate(POLICIES):
            vals=[]
            for n in sorted({int(x['records']) for x in r}):
                # Quiescent isolates transaction overhead; other schedules include writer waits.
                data=[float(x['e2e_ms']) for x in r if x['method']==m and x['policy']==pcy and x['schedule']=='quiescent' and int(x['records'])==n]
                if data:vals.append((n,st.median(data),min(data),max(data)))
            if vals:ax.errorbar([a[0]*(.96+0.04*i) for a in vals],[a[1] for a in vals],yerr=[[a[1]-a[2] for a in vals],[a[3]-a[1] for a in vals]],marker='o',capsize=3,label=names[pcy])
        ax.set_xscale('log');ax.set_yscale('log');ax.set_title(methods[m]);ax.set_xlabel('Records');ax.grid(alpha=.2)
    axes[0].set_ylabel('Recovery latency (ms)')
    handles,leg=axes[0].get_legend_handles_labels();fig.legend(handles,leg,loc='lower center',ncol=3,frameon=False)
    fig.suptitle('Quiescent transaction overhead (median and observed range)')
    fig.tight_layout(rect=(0,.09,1,.94))
    for ext in ('png','svg'):fig.savefig(p/f'quiescent_latency.{ext}',dpi=200)
    plt.close(fig)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('run_dir',type=Path);ap.add_argument('--plots',action='store_true');a=ap.parse_args();p=a.run_dir
    meta=json.loads((p/'run_metadata.json').read_text());r=read(p/'raw_trials.csv');c=read(p/'writer_conflicts.csv')
    n=audit(p,meta,r,c)
    summary=summarize(r,['method','policy']);export(p/'policy_summary.csv',summary)
    export(p/'stratum_summary.csv',summarize(r,['records','difference','schedule','method','policy']))
    export(p/'schedule_summary.csv',summarize(r,['schedule','method','policy']))
    lines=['# E04 concurrency analysis','',f'Complete and structurally audited: {n} reader trials.',f'Writer admission conflict checks passed: {sum(yes(x["pass_check"]) for x in c)}/{len(c)}.','',
        '| Method | Policy | Trials | Latest exact | Older exact | Refused | Wrong | Retried trials |','|---|---|---:|---:|---:|---:|---:|---:|']
    for x in summary:lines.append('| '+' | '.join(str(x[k]) for k in ('method','policy','n','latest_exact','older_exact','refused','wrong_release','fresh_retry_trials'))+' |')
    lines+=['','Older exact means equality to the selected protected epoch but not to the decision epoch. It is not an incorrect mixed release. Recheck tests freshness only at the recheck instant; not linearizable latest-at-return. Separate writer admission is an extension, not an existing native multiwriter guarantee. Timings include controlled synchronization and are descriptive.']
    (p/'analysis_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if a.plots:plots(p,r)
    print('\n'.join(lines))
if __name__=='__main__':main()

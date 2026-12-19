"""Descriptive analysis. No pool of trajectory cycles is treated as IID."""
import argparse,csv,json,statistics
from collections import defaultdict,Counter
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('run_dir');p.add_argument('--plots',action='store_true');a=p.parse_args()
    root=Path(a.run_dir); md=json.loads((root/'run_metadata.json').read_text())
    with (root/'raw_trials.csv').open(newline='') as f: rows=list(csv.DictReader(f))
    groups=defaultdict(list)
    for r in rows: groups[(r['suite'],r['authority_available'],r['method'])].append(r)
    out=[]
    for (suite,availability,method),rs in sorted(groups.items()):
        c=Counter(r['outcome'] for r in rs); n=len(rs); times=sorted(float(r['latency_ms']) for r in rs)
        out.append(dict(suite=suite,authority_available=availability,method=method,n=n,correct_release=c['correct_release'],incorrect_release=c['incorrect_release'],refused=c['refused'],execution_error=c['execution_error'],correct_pct=100*c['correct_release']/n,incorrect_pct=100*c['incorrect_release']/n,refused_pct=100*c['refused']/n,error_pct=100*c['execution_error']/n,median_ms=statistics.median(times),p95_ms=times[max(0,__import__('math').ceil(.95*n)-1)],returned_body_bytes=sum(int(r['returned_bytes']) for r in rs),fallback_attempts=sum(r['fallback_attempted']=='True' for r in rs)))
    def write(name,rs):
        if not rs:return
        with (root/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
    write('overall_summary.csv',out)
    # Actual post-filter identifier differences, not requested fault counts.
    groups2=defaultdict(list)
    for r in rows:
        if r['suite']=='independent': groups2[(r['authority_available'],r['method'],int(r['actual_difference']))].append(r)
    write('difference_summary.csv',[dict(authority_available=k[0],method=k[1],actual_difference=k[2],n=len(v),exact=sum(r['outcome']=='correct_release' for r in v),wrong=sum(r['outcome']=='incorrect_release' for r in v),refused=sum(r['outcome']=='refused' for r in v),errors=sum(r['outcome']=='execution_error' for r in v)) for k,v in sorted(groups2.items())])
    traj=defaultdict(list)
    for r in rows:
        if r['suite']=='trajectory':traj[(r['method'],int(r['seed']))].append(r)
    write('trajectory_summary.csv',[dict(method=k[0],seed=k[1],cycles=len(v),exact=sum(r['outcome']=='correct_release' for r in v),wrong=sum(r['outcome']=='incorrect_release' for r in v),refusal=sum(r['outcome']=='refused' for r in v),errors=sum(r['outcome']=='execution_error' for r in v),returned_body_bytes=sum(int(r['returned_bytes']) for r in v)) for k,v in sorted(traj.items())])
    lines=[f"# Experiment 01 analysis — {md['status']}",'', 'Descriptive results only. Demo outputs are not publication evidence. User-adapter runs require provenance and measurement validation.', '', '| Suite | Authority available | Method | Trials | Exact | Wrong | Refused | Error |','|---|---|---|---:|---:|---:|---:|---:|']
    for r in out:lines.append(f"| {r['suite']} | {r['authority_available']} | {r['method']} | {r['n']} | {r['correct_release']} | {r['incorrect_release']} | {r['refused']} | {r['execution_error']} |")
    lines+=['','Trajectories are dependent within seed. Summaries are descriptive, not confidence intervals or equivalence tests. The independent suite repeats identical clean states for controls; report matched fault cohorts rather than treating every case as a random production observation.','Body-byte counts exclude sketch, manifest, framing, SQL metadata and uninstrumented traffic. Do not call these network or original SQL-text bytes.']
    (root/'analysis_report.md').write_text('\n'.join(lines)+'\n')
    if a.plots:
        import matplotlib;matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        for suite,avail in sorted(set((r['suite'],r['authority_available']) for r in out)):
            subset=[r for r in out if r['suite']==suite and r['authority_available']==avail]
            fig,ax=plt.subplots(figsize=(8,3.8)); bottom=[0]*len(subset); names=[r['method'] for r in subset]
            for field,label,color in [('correct_pct','Exact release','#22845b'),('incorrect_pct','Incorrect release','#c44e52'),('refused_pct','Refusal','#dfab54'),('error_pct','Execution error','#777777')]:
                vals=[r[field] for r in subset];ax.bar(names,vals,bottom=bottom,label=label,color=color);bottom=[x+y for x,y in zip(bottom,vals)]
            ax.set_ylim(0,100);ax.set_ylabel('Trial outcomes (%)');ax.set_title(f'{suite} | authority available={avail} | {md["status"]}',fontsize=10);ax.tick_params(axis='x',labelrotation=20);ax.legend(fontsize=8,ncol=2);fig.tight_layout()
            for ext in ('png','svg'):fig.savefig(root/f'outcomes_{suite}_{avail}.{ext}',dpi=200)
            plt.close(fig)
    print('Analysis written to',root)
if __name__=='__main__':main()

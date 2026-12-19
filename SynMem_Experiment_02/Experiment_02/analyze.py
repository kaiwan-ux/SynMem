"""Group-specific descriptive analyses and paired latency ratios."""
import argparse,csv,json,math,statistics
from collections import defaultdict,Counter
from pathlib import Path

def write(path,rows):
    if not rows:return
    fields=list(rows[0])
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def quantile(x,q):
    x=sorted(x);return x[max(0,math.ceil(len(x)*q)-1)]

def main():
    p=argparse.ArgumentParser();p.add_argument('run_dir');p.add_argument('--plots',action='store_true');a=p.parse_args()
    root=Path(a.run_dir);md=json.loads((root/'run_metadata.json').read_text())
    with (root/'raw_trials.csv').open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
    groups=defaultdict(list);matched=defaultdict(dict)
    for r in rows:
        g=(int(r['records']),int(r['payload_bytes']),int(r['difference']),r['fault'],r['sweeps'],r['method']);groups[g].append(r)
        if r['method'] in matched[r['case_id']]:raise ValueError('Duplicate case-method')
        matched[r['case_id']][r['method']]=r
    if md['status']=='COMPLETE':
        if len(rows)!=md['planned_rows'] or any(set(x)!={'synmem','verified_full','verified_index','manifest_fetch'} for x in matched.values()):raise ValueError('Incomplete matched design')
    summary=[]
    for g,rs in sorted(groups.items()):
        c=Counter(r['outcome'] for r in rs);good=[r for r in rs if r['latency_ms']!='']
        def med(k):
            v=[float(r[k]) for r in good if r[k]!=''];return statistics.median(v) if v else ''
        times=[float(r['latency_ms']) for r in good]
        summary.append(dict(zip(('records','payload_bytes','difference','fault','sweeps','method'),g),n=len(rs),correct=c['correct_release'],incorrect=c['incorrect_release'],refused=c['refused'],errors=c['execution_error'],fallback_count=sum(r['fallback']=='True' for r in rs),median_ms=med('latency_ms'),min_ms=min(times) if times else '',max_ms=max(times) if times else '',p95_ms=quantile(times,.95) if times else '',median_body_bytes=med('body_bytes'),median_sql_text_bytes=med('sql_text_bytes'),median_sql_blob_bytes=med('sql_blob_bytes'),median_sql_logical_bytes=med('sql_logical_bytes'),median_identifier_bytes=med('identifier_bytes'),median_sketch_bytes=med('sketch_bytes'),median_queries=med('sql_queries'),python_peak_bytes_seed0=med('python_peak_bytes')))
    write(root/'stratum_summary.csv',summary)
    pairgroups=defaultdict(list)
    for m in matched.values():
        if 'synmem' not in m:continue
        s=m['synmem']
        for name,b in m.items():
            if name=='synmem' or s['outcome']!='correct_release' or b['outcome']!='correct_release':continue
            k=(int(s['records']),int(s['payload_bytes']),int(s['difference']),s['fault'],s['sweeps'],name)
            sl=float(s['latency_ms']);bl=float(b['latency_ms']);sb=int(s['sql_logical_bytes']);bb=int(b['sql_logical_bytes'])
            pairgroups[k].append((bl/sl if sl else None, 100*(1-sb/bb) if bb else None,bl-sl))
    pairs=[]
    for k,vals in sorted(pairgroups.items()):
        def median(i):
            x=[v[i] for v in vals if v[i] is not None];return statistics.median(x) if x else ''
        pairs.append(dict(zip(('records','payload_bytes','difference','fault','sweeps','baseline'),k),matched_correct_pairs=len(vals),median_baseline_over_synmem_latency_ratio=median(0),median_logical_byte_reduction_pct=median(1),median_baseline_minus_synmem_ms=median(2)))
    write(root/'paired_comparison.csv',pairs)
    lines=['# E02 analysis',f"Run status: {md['status']}",f"Rows: {len(rows)} / {md['planned_rows']}",'', '| Method | Correct | Incorrect | Refused | Execution error |','|---|---:|---:|---:|---:|']
    for method in sorted(set(r['method'] for r in rows)):
        c=Counter(r['outcome'] for r in rows if r['method']==method)
        lines.append(f"| {method} | {c['correct_release']} | {c['incorrect_release']} | {c['refused']} | {c['execution_error']} |")
    lines+=['','Use stratum_summary.csv and paired_comparison.csv for workload-specific comparisons, not pooled measurements. Ratios >1 favour SynMem in latency; positive byte reduction favours SynMem. Ratios use only matched correct-release pairs; all outcome counts remain in the summary. p95 with seven repeats is descriptive (nearest rank), not a stable tail estimate. No population confidence claim. Logical SQL bytes are not disk or network bytes.']
    (root/'analysis_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if a.plots:
        import matplotlib;matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        # Facets hold all non-swept variables fixed, avoiding misleading pooling.
        spec=[('state','records',['payload_bytes','difference','fault']),('payload','payload_bytes',['records','difference','fault']),('difference','difference',['records','payload_bytes','fault'])]
        colors={'synmem':'#16805c','verified_full':'#ad6a29','verified_index':'#4779ac','manifest_fetch':'#8053a0'}
        for sweep,xkey,fixed in spec:
            buckets=defaultdict(list)
            for s in summary:
                if sweep in s['sweeps'].split('+'):buckets[tuple(s[k] for k in fixed)].append(s)
            for condition,ss in buckets.items():
                if len(set(r[xkey] for r in ss))<2:continue
                fig,axs=plt.subplots(1,2,figsize=(9,3.6))
                for m,color in colors.items():
                    vals=sorted([r for r in ss if r['method']==m and r['correct']==r['n']],key=lambda r:r[xkey])
                    if not vals:continue
                    xs=[r[xkey] for r in vals]
                    axs[0].plot(xs,[r['median_ms'] for r in vals],marker='o',label=m,color=color)
                    axs[1].plot(xs,[r['median_sql_logical_bytes']/1e6 for r in vals],marker='o',label=m,color=color)
                for ax in axs:
                    ax.set_xlabel(xkey.replace('_',' '));ax.grid(alpha=.2)
                    if xkey!='difference':ax.set_xscale('log')
                axs[0].set_ylabel('Median recovery (ms)');axs[1].set_ylabel('Logical SQL output (MB)')
                axs[0].legend(fontsize=7)
                fig.suptitle(', '.join(f'{k}={v}' for k,v in zip(fixed,condition)),fontsize=10)
                fig.tight_layout(); name=sweep+'_'+'_'.join(str(v) for v in condition)
                for ext in ('png','svg'):fig.savefig(root/f'{name}.{ext}',dpi=200)
                plt.close(fig)
    print('Analysis written:',root)
if __name__=='__main__':main()

import argparse,csv,json,statistics,math
from pathlib import Path
from collections import Counter,defaultdict
from protocol import METHODS,scenarios

def write(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('run_dir');p.add_argument('--plots',action='store_true');a=p.parse_args()
    root=Path(a.run_dir);md=json.loads((root/'run_metadata.json').read_text())
    rows=list(csv.DictReader((root/'raw_trials.csv').open(newline='',encoding='utf-8')))
    groups=defaultdict(list);matched=defaultdict(dict)
    expected={(n,p,d,prof,seed,method) for n,p,d,prof in scenarios(md['config']) for seed in range(md['config']['repeats']) for method in METHODS}
    for r in rows:
        n,p,d,seed=map(int,(r['records'],r['payload_bytes'],r['difference'],r['seed']))
        key=(n,p,d,r['profile'],seed,r['method'])
        if key not in expected:raise ValueError('unexpected or duplicate configuration')
        expected.remove(key)
        if r['deployment']!=md['deployment']:raise ValueError('deployment label mismatch')
        if r['total_bytes'] and int(r['tx_bytes'])+int(r['rx_bytes'])!=int(r['total_bytes']):raise ValueError('byte sum mismatch')
        g=(n,p,d,r['profile'],r['method']);groups[g].append(r)
        if r['method'] in matched[r['case_id']]:raise ValueError('duplicate case')
        matched[r['case_id']][r['method']]=r
    if md['status']=='COMPLETE' and (expected or len(rows)!=md['planned_rows']):raise ValueError('complete status but incomplete results')
    if md['status']=='COMPLETE' and any(r['outcome']!='correct_release' for r in rows):raise ValueError('completed run contains wrong outcomes')
    summary=[]
    for k,rs in sorted(groups.items()):
        c=Counter(r['outcome'] for r in rs);ok=[r for r in rs if r['outcome']=='correct_release']
        def med(field):return statistics.median(float(r[field]) for r in ok) if ok else ''
        summary.append(dict(zip(('records','payload_bytes','difference','profile','method'),k),n=len(rs),correct=c['correct_release'],incorrect=c['incorrect_release'],refused=c['refused'],errors=c['execution_error'],fallback_count=sum(r['fallback']=='True' for r in rs),median_ms=med('e2e_ms'),min_ms=min((float(r['e2e_ms']) for r in ok),default=''),max_ms=max((float(r['e2e_ms']) for r in ok),default=''),median_tx=med('tx_bytes'),median_rx=med('rx_bytes'),median_total=med('total_bytes'),median_rounds=med('rpc_rounds'),median_server_work_ms=med('server_work_ms'),median_ping_ms=med('ping_median_ms')))
    write(root/'stratum_summary.csv',summary)
    pg=defaultdict(list)
    for case in matched.values():
        s=case.get('synmem_native')
        if not s or s['outcome']!='correct_release':continue
        for m,b in case.items():
            if m=='synmem_native' or b['outcome']!='correct_release':continue
            k=(int(s['records']),int(s['payload_bytes']),int(s['difference']),s['profile'],m)
            pg[k].append((float(b['e2e_ms'])/float(s['e2e_ms']),100*(1-int(s['total_bytes'])/int(b['total_bytes'])),int(b['rpc_rounds'])-int(s['rpc_rounds'])))
    write(root/'paired_comparison.csv',[dict(zip(('records','payload_bytes','difference','profile','baseline'),k),matched_pairs=len(v),median_latency_ratio_baseline_over_synmem=statistics.median(t[0] for t in v),median_byte_reduction_pct=statistics.median(t[1] for t in v),median_round_difference=statistics.median(t[2] for t in v)) for k,v in sorted(pg.items())])
    lines=['# E03 analysis',f'Deployment: {md["deployment"]}; status: {md["status"]}',f'Rows {len(rows)} / {md["planned_rows"]}', '', '| Method | Exact | Wrong | Refused | Error |','|---|---:|---:|---:|---:|']
    for m in METHODS:
        c=Counter(r['outcome'] for r in rows if r['method']==m)
        lines.append(f"| {m} | {c['correct_release']} | {c['incorrect_release']} | {c['refused']} | {c['execution_error']} |")
    lines+=['','Analyze matched workloads and profiles separately. TCP framed application bytes are actual socket bytes, not IP/link bytes. Added delay and pacing are application-level controls, not measured physical link properties. Native SynMem RPC is sequential; do not generalize to an optimized batched or original checkpoint protocol. Three repeats are descriptive. Lower traffic can coexist with higher latency due to extra round trips.']
    (root/'analysis_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if a.plots:
        import matplotlib;matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        buckets=defaultdict(list)
        for r in summary:buckets[(r['records'],r['payload_bytes'],r['difference'])].append(r)
        colors=['#16805c','#ad6a29','#4779ac','#8053a0','#a75c7a','#607d8b']
        for k,rs in buckets.items():
            profs=[name for name in md['config']['profiles'] if any(r['profile']==name for r in rs)]
            if not profs:continue
            fig,axs=plt.subplots(1,3,figsize=(13,4));width=.8/len(METHODS)
            for j,m in enumerate(METHODS):
                for i,prof in enumerate(profs):
                    record=next((r for r in rs if r['profile']==prof and r['method']==m and r['correct']==r['n']),None)
                    if not record:continue
                    x=i+(j-(len(METHODS)-1)/2)*width
                    for ax,y in zip(axs,[record['median_ms'],record['median_total']/1e6,record['median_rounds']]):ax.bar(x,y,width,label=m if i==0 else None,color=colors[j])
            for ax,y in zip(axs,['Median latency (ms)','Framed TCP bytes (MB)','RPC rounds']):
                ax.set_ylabel(y);ax.set_xticks(range(len(profs)),profs,rotation=30,ha='right');ax.grid(axis='y',alpha=.2)
            axs[0].legend(fontsize=6);fig.suptitle(f'{md["deployment"]} | N={k[0]} payload={k[1]} B difference={k[2]}');fig.tight_layout()
            for ext in ('png','svg'):fig.savefig(root/f'network_{k[0]}_{k[1]}_{k[2]}.{ext}',dpi=180)
            plt.close(fig)
    print('Analysis written:',root)
if __name__=='__main__':main()

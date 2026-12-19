"""Matched descriptive summaries. No pooling across fault/network strata."""
import argparse,collections,csv,json,statistics as st
from pathlib import Path
from core import METHODS
from audit import audit
KEYS=('records','payload_bytes','difference','rtt_ms','fault','payload_blocked')
def csvout(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def med(x):return st.median(x) if x else None
def analyze(out,plots=True):
    out=Path(out);rows,meta=audit(out);groups=collections.defaultdict(list)
    for r in rows: groups[tuple(r[k] for k in KEYS)].append(r)
    bymethod=[];paired=[]
    for key,group in sorted(groups.items()):
        base=dict(zip(KEYS,key)); bycase=collections.defaultdict(dict)
        for r in group: bycase[r['case_id']][r['method']]=r
        for method in METHODS:
            rr=[r for r in group if r['method']==method]; ok=[r for r in rr if r['outcome']=='exact']
            bymethod.append(dict(**base,method=method,n=len(rr),exact=len(ok),wrong=sum(r['outcome']=='wrong_release' for r in rr),refused=sum(r['outcome']=='refused' for r in rr),fallback=sum(r['fallback'] for r in rr),
              median_ms_all=med([r['ms'] for r in rr]),median_bytes_all=med([r['total_bytes'] for r in rr]),median_ms_exact=med([r['ms'] for r in ok]),median_bytes_exact=med([r['total_bytes'] for r in ok]),
              median_rounds=med([r['rounds'] for r in rr]),median_sketch_bytes=med([r['sketch_bytes'] for r in rr]),median_server_ms=med([r['server_ms'] for r in rr]),min_ms=min(r['ms'] for r in rr),max_ms=max(r['ms'] for r in rr)))
        for m in METHODS:
            if m=='adaptive_manifest':continue
            pairs=[(v['adaptive_manifest'],v[m]) for v in bycase.values()]
            both=[(a,b) for a,b in pairs if a['outcome']==b['outcome']=='exact']
            paired.append(dict(**base,baseline=m,n=len(pairs),both_exact=len(both),
               hybrid_exact=sum(a['outcome']=='exact' for a,b in pairs),baseline_exact=sum(b['outcome']=='exact' for a,b in pairs),
               median_paired_byte_reduction_pct=med([100*(1-a['total_bytes']/b['total_bytes']) for a,b in both]),
               median_paired_speedup=med([b['ms']/a['ms'] for a,b in both]),
               hybrid_faster=sum(a['ms']<b['ms'] for a,b in both),hybrid_fewer_bytes=sum(a['total_bytes']<b['total_bytes'] for a,b in both)))
    csvout(out/'stratum_summary.csv',bymethod);csvout(out/'paired_summary.csv',paired)
    csvout(out/'raw_trials.csv',[dict(r,attempted_cells=';'.join(map(str,r['attempted_cells']))) for r in rows])
    lines=['# E06 descriptive analysis','','Matched workload grid. Only both-exact pairs enter paired speedup/byte reduction; failures remain in outcome counts. No independent population inference.','',
           '| Method | Exact | Refused | Wrong releases | Fallback |','|---|---:|---:|---:|---:|']
    for m in METHODS:
        rr=[r for r in rows if r['method']==m]
        lines.append('| '+m+' | '+' | '.join(str(sum(r['outcome']==x for r in rr)) for x in ('exact','refused','wrong_release'))+' | '+str(sum(r['fallback'] for r in rr))+' |')
    lines+=['','See paired_summary.csv for all strata, including unfavorable results. Archive all rows, not only winning conditions.']
    (out/'analysis_report.md').write_text('\n'.join(lines))
    if plots:
        import matplotlib.pyplot as plt
        plt.rcParams.update({'font.size':9,'pdf.fonttype':42})
        for n,p,rtt,fault,blocked in sorted({(s['records'],s['payload_bytes'],s['rtt_ms'],s['fault'],s['payload_blocked']) for s in bymethod}):
            data=[s for s in bymethod if (s['records'],s['payload_bytes'],s['rtt_ms'],s['fault'],s['payload_blocked'])==(n,p,rtt,fault,blocked)]
            if blocked:continue
            fig,ax=plt.subplots(1,2,figsize=(9,3.5))
            for m in METHODS:
                rr=sorted((s for s in data if s['method']==m),key=lambda r:r['difference'])
                for a,col,label in zip(ax,('median_bytes_exact','median_ms_exact'),('Framed TCP bytes','Recovery time (ms)')):
                    a.plot([s['difference'] for s in rr],[s[col] for s in rr],marker='o',label=m);a.set_ylabel(label);a.set_xlabel('Symmetric identifier difference');a.set_yscale('log');a.grid(alpha=.2)
            fig.suptitle(f'{n:,} records, {p} B values, {rtt} ms added RTT, {fault}')
            h,l=ax[0].get_legend_handles_labels();fig.legend(h,l,loc='lower center',ncol=3,fontsize=8)
            fig.tight_layout(rect=[0,.15,1,.94]);stem=out/f'cost_N{n}_B{p}_RTT{rtt}_{fault}'
            fig.savefig(stem.with_suffix('.pdf'),bbox_inches='tight');plt.close(fig)
    print('Analysis written to',out)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out');ap.add_argument('--no-plots',action='store_true');a=ap.parse_args();analyze(a.out,not a.no_plots)

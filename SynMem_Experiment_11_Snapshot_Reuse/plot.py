"""Optional publication plots; install matplotlib first."""
import argparse,csv,pathlib,statistics
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();out=pathlib.Path(a.out)
rows=list(csv.DictReader((out/'metrics.csv').open()))
for n in sorted({r['n'] for r in rows},key=int):
 for profile in sorted({r['profile'] for r in rows}):
  fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
  for method in sorted({r['method'] for r in rows}):
   eligible=[r for r in rows if r['n']==n and r['profile']==profile and r['pattern']=='diverse' and r['rtt_ms']=='20' and r['available']=='True' and r['method']==method]
   qs=sorted({int(r['q']) for r in eligible})
   for ax,metric in zip(axes,['warm_ms_per_query','cold_bytes_per_query']):
    means=[statistics.mean(float(r[metric]) for r in eligible if int(r['q'])==q) for q in qs]
    ax.plot(qs,means,marker='o',label=method);ax.set_xscale('log');ax.set_yscale('log');ax.set_xlabel('Queries per pinned snapshot');ax.grid(alpha=.2)
  axes[0].set_ylabel('Modeled latency per query (ms)');axes[1].set_ylabel('Bytes per query including initial cache')
  fig.suptitle(f'N={n}, {profile}, diverse queries, modeled RTT=20 ms')
  handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside lower center',ncol=3,fontsize=8)
  fig.savefig(out/f'costs_{n}_{profile}.pdf');fig.savefig(out/f'costs_{n}_{profile}.png',dpi=200);plt.close(fig)

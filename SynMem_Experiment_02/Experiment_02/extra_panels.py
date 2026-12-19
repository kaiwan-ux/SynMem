"""Additional panels for fault and optional stress sweeps omitted by analyze.py."""
import csv, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

colors = dict(synmem="#16805c", verified_full="#ad6a29", verified_index="#4779ac", manifest_fetch="#8053a0")
for name in sys.argv[1:]:
    root = Path(name)
    with (root/"stratum_summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    for fault in sorted({r["fault"] for r in rows if r["sweeps"] in ("fault","stress")}):
        data = [r for r in rows if r["fault"]==fault and r["sweeps"] in ("fault","stress")]
        if len({r["difference"] for r in data})<2:
            continue
        fig, axes = plt.subplots(1,2,figsize=(10,4.4))
        for ax,key,label,scale in zip(axes,["median_ms","median_sql_logical_bytes"],["Median recovery (ms)","Median logical SQL output (kB)"],[1,1000]):
            for m,c in colors.items():
                subset = sorted([r for r in data if r["method"]==m],key=lambda r:int(r["difference"]))
                x = [int(r["difference"]) for r in subset]
                ax.plot(x,[float(r[key])/scale for r in subset],marker="o",color=c,label=m)
            ax.set_xticks(x)
            ax.set_xlabel("Identifier difference")
            ax.set_ylabel(label)
            ax.grid(alpha=.2)
        fig.suptitle(f"{fault.title()} fault  |  {int(data[0]['records']):,} records  |  {data[0]['payload_bytes']} B payload")
        fig.legend(*axes[0].get_legend_handles_labels(),loc="lower center",ncol=4,frameon=False)
        fig.tight_layout(rect=(0,.1,1,1))
        for ext in ("png","svg"):
            fig.savefig(root/f"additional_{fault}.{ext}",dpi=180)
        plt.close(fig)

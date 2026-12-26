"""Dependency-free descriptive report; no significance or SOTA claims."""
import argparse,json,html
from pathlib import Path
def report(root):
    root=Path(root);a=json.loads((root/'audit.json').read_text())
    ms=a['methods'];base='official_batched'
    lines=['# E07C feasibility report','',f"Scope: {a['scope']}",f"Cases: {a['cases']}; rows: {a['rows']}; primary: {a['primary']}",f"Outcomes: {a['outcomes']}",'','Median paired percentage reductions vs official batched RIBLT (positive = better)','',
           '| Method | Bytes % | Latency % | Both >=5% | Latency regressions >10% |','|---|---:|---:|---:|---:|']
    for m,v in ms.items():
        x=v['versus'][base]
        lines.append(f"| {m} | {x['median_byte_reduction_pct']:.2f} | {x['median_latency_reduction_pct']:.2f} | {x['both_at_least_5pct']}/{x['n']} | {x['latency_regressions_over_10pct']} |")
    lines+=['',f"Engineering feasibility screen: {a['feasibility_screen']}",'','Pilot only: inspect strata and all ablations, including losses. Two seeds and a batched loopback emulation cannot establish general superiority.']
    lines+=['','## Specialized screen',str(a['specialized_screen']),'','## Conditional estimator activation',str(a['activation']),
            '','## Prespecified fault subsets','| Subset | Method | Bytes % | Latency % | Both >=5% |','|---|---|---:|---:|---:|']
    for subset,methods in a['subsets'].items():
        for m,v in methods.items():
            lines.append(f"| {subset} | {m} | {v['median_byte_reduction_pct']:.2f} | {v['median_latency_reduction_pct']:.2f} | {v['both_at_least_5pct']}/{v['n']} |")
    lines+=['','Ablations: compare synmem_7c to deferred_gap, deferred_full, cap_only and air_7b in audit.json.']
    (root/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    vals=[(m,v['versus'][base]['median_byte_reduction_pct'],v['versus'][base]['median_latency_reduction_pct']) for m,v in ms.items()]
    lo=min(-10,min(min(b,t) for _,b,t in vals));hi=max(10,max(max(b,t) for _,b,t in vals));pad=(hi-lo)*.08;lo-=pad;hi+=pad
    X=lambda q: 235+(q-lo)/(hi-lo)*585
    h=114+len(vals)*44
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="920" height="{h}" viewBox="0 0 920 {h}"><rect width="100%" height="100%" fill="white"/>',
       '<g font-family="Arial,sans-serif" fill="#172033"><text x="20" y="25" font-size="18" font-weight="bold">Paired median reductions vs official batched RIBLT</text><text x="20" y="46" font-size="12">Positive = lower cost; negative = regression. Development pilot only.</text>',
       '<rect x="235" y="57" width="14" height="10" fill="#2563eb"/><text x="255" y="66" font-size="12">Transfer</text><rect x="345" y="57" width="14" height="10" fill="#db7c24"/><text x="365" y="66" font-size="12">Latency</text>',
       f'<line x1="{X(0):.2f}" x2="{X(0):.2f}" y1="78" y2="{h-25}" stroke="#666"/>']
    for i,(m,b,t) in enumerate(vals):
        y=84+i*44;s.append(f'<text x="20" y="{y+17}" font-size="13">{html.escape(m)}</text>')
        for j,(v,color) in enumerate([(b,'#2563eb'),(t,'#db7c24')]):
            yy=y+j*15;x=min(X(0),X(v));width=max(.5,abs(X(v)-X(0)))
            s.append(f'<rect x="{x:.2f}" y="{yy}" width="{width:.2f}" height="11" fill="{color}"/>')
            xx=X(v)+(4 if v>=0 else -4);anchor='start' if v>=0 else 'end'
            s.append(f'<text x="{xx:.2f}" y="{yy+10}" text-anchor="{anchor}" font-size="10">{v:.1f}%</text>')
    s.append('</g></svg>');(root/'paired_reductions.svg').write_text(''.join(s),encoding='utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');report(p.parse_args().root)

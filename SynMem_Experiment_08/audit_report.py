import argparse,csv,collections,html,json,math,statistics
from pathlib import Path
from study import cid,cases,METHODS,LOCAL,csvwrite,methods_for
def load(p):return [json.loads(l) for l in p.read_text().splitlines()]
def q95(x):return sorted(x)[math.ceil(.95*len(x))-1]
def main():
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);a=p.parse_args();out=a.out
    meta=json.loads((out/'metadata.json').read_text());raw=load(out/'recovery.jsonl')
    assert meta['status']=='COMPLETE'
    assert tuple(meta['methods'])==(LOCAL if meta['mode']=='LOCAL_SMOKE' else METHODS)
    plan={cid(c):c for c in cases(meta['config'])}
    assert len(plan)==len(list(cases(meta['config'])))
    expected={(k,m) for k,c in plan.items() for m in methods_for(c,meta['methods'])}
    assert len(raw)==len(expected)==meta['planned_rows']==meta['completed_rows']
    assert {(r['case_id'],r['method']) for r in raw}==expected
    for r in raw:
        c=plan[r['case_id']]
        assert tuple(r[k] for k in ('records','payload_bytes','fault','difference','rtt_ms','bandwidth_mbps','blocked','seed','group'))==c
        assert r['bytes']==r['tx']+r['rx']==sum(x['bytes'] for x in r['ops'])
        assert r['rounds']==len(r['ops']) and r['ms']>=0
        assert r['outcome'] in ('exact','refused')
        if r['outcome']=='exact':
            assert r['target_body_sha256']==r['returned_body_sha256'] and r['expected']=='recoverable'
        else:assert r['returned_body_sha256'] is None
    bycase=collections.defaultdict(list)
    for r in raw:bycase[r['case_id']].append(r)
    for v in bycase.values():
        assert len({r['observed_body_sha256'] for r in v})==len({r['target_body_sha256'] for r in v})==1
        assert sorted(r['order'] for r in v)==list(range(len(v)))
    ab=list(csv.DictReader((out/'ablation.csv').open()))
    assert len(ab)==len(meta['config']['records'])*len(meta['config']['seeds'])*6*3
    assert all(r['outcome']!='wrong_release' for r in ab if r['policy']=='both')
    for r in ab:
        clean=r['fault']=='delete' and r['difference']=='0'
        if clean:assert r['outcome']=='exact'
        elif r['policy']=='both':assert r['outcome']=='refused'
        elif r['policy']=='id_only' and r['fault']=='body':assert r['outcome']=='wrong_release'
        elif r['policy']=='body_only' and r['fault']!='body':assert r['outcome']=='wrong_release'
    wr=load(out/'writes.jsonl')
    c=meta['config'];assert len(wr)==len(c['records'])*len(c['write_batches'])*len(c['seeds'])*c['write_repetitions']
    assert all(r['parity'] and r['update_ms']>=0 for r in wr)
    summary=[];pairs=[];groups=collections.defaultdict(list)
    for r in raw:
        groups[(r['group'],r['records'],r['fault'],r['difference'],r['rtt_ms'],r['bandwidth_mbps'],r['blocked'],r['method'])].append(r)
    def aggregate(v):
        successful=[r for r in v if r['outcome']=='exact']
        return dict(runs=len(v),exact=len(successful),refused=len(v)-len(successful),recoverable_refusals=sum(r['outcome']=='refused' and r['expected']=='recoverable' for r in v),
                    median_bytes=statistics.median(r['bytes'] for r in v),median_ms=statistics.median(r['ms'] for r in v),
                    p95_ms=q95([r['ms'] for r in v]),median_rounds=statistics.median(r['rounds'] for r in v),
                    median_exact_ms=statistics.median(r['ms'] for r in successful) if successful else None,
                    median_exact_bytes=statistics.median(r['bytes'] for r in successful) if successful else None)
    for k,v in sorted(groups.items()):
        summary.append(dict(zip(('group','records','fault','difference','rtt_ms','bandwidth_mbps','blocked','method'),k),**aggregate(v)))
    csvwrite(out/'strata.csv',summary)
    for k,v in bycase.items():
        base=next(r for r in v if r['method']=='adaptive_manifest')
        for r in v:
            if r['method']==base['method']:continue
            both=r['outcome']==base['outcome']=='exact'
            pairs.append(dict(case_id=k,group=r['group'],records=r['records'],fault=r['fault'],difference=r['difference'],seed=r['seed'],rtt_ms=r['rtt_ms'],
                              bandwidth_mbps=r['bandwidth_mbps'],method=r['method'],synmem_outcome=base['outcome'],other_outcome=r['outcome'],
                              both_exact=both,synmem_bytes=base['bytes'],other_bytes=r['bytes'],synmem_ms=base['ms'],other_ms=r['ms'],
                              synmem_byte_reduction_pct=100*(1-base['bytes']/r['bytes']) if both else None,
                              synmem_latency_reduction_pct=100*(1-base['ms']/r['ms']) if both and r['ms'] else None))
    csvwrite(out/'paired.csv',pairs)
    write_groups=collections.defaultdict(list)
    for r in wr:write_groups[(r['records'],r['batch'])].append(r)
    wa=[dict(records=n,batch=b,runs=len(v),**{k+'_median':statistics.median(r[k] for r in v) for k in ('update_ms','commitment_ms','memory_sorted_digest_ms','memory_merkle_update_ms')}) for (n,b),v in sorted(write_groups.items())]
    csvwrite(out/'write_summary.csv',wa)
    overview=[dict(method=m,**aggregate([r for r in raw if r['method']==m and r['group']=='primary'])) for m in meta['methods']]
    csvwrite(out/'primary_summary.csv',overview)
    lines=['# E8 benchmark report',f"Mode: {meta['mode']} — {'not publication data' if meta['mode']!='FULL' else 'full registered matrix'}",f"Recovery rows: {len(raw)}; candidate ablations: {len(ab)}; write rows: {len(wr)}.",
           '', '## Primary workload (descriptive pooled results; use paired strata for claims)', '|Method|Exact/runs|Median bytes|Median ms|p95 ms|Median RPCs|','|---|---:|---:|---:|---:|---:|']
    for r in overview:lines.append(f"|{r['method']}|{r['exact']}/{r['runs']}|{r['median_bytes']:.0f}|{r['median_ms']:.3f}|{r['p95_ms']:.3f}|{r['median_rounds']:.1f}|")
    lines+=['','## Interpretation','Positive paired reduction means the original SynMem hybrid used less than the comparator. Pooled medians mix scales and RTTs; they are not a dominance claim. Refusals are retained, not counted as faster successful recovery. Separate write-root microbenchmark is not a durable Merkle store comparison.','',
            'Audit checks: planned coverage, matching input hashes, byte/RPC accounting, exact returned state digest, refusal constraints, gate ablation and write parity. No claim of adversarial security.']
    (out/'summary.md').write_text('\n'.join(lines),encoding='utf8')
    # Two readable vector charts; log axes to show disparate sizes; raw summary preserved.
    def chart(metric,label,filename):
        vals=[float(r[metric]) for r in overview];lo=min(math.log10(max(v,1e-6)) for v in vals);hi=max(math.log10(max(v,1e-6)) for v in vals)
        lo=math.floor(lo);hi=max(lo+1,math.ceil(hi))
        width=900;height=95+37*len(vals);x0=230;span=550
        svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/><g font-family="Arial" font-size="13" fill="#172b4d">',f'<text x="20" y="25" font-size="19">{html.escape(label)} — {meta["mode"]}</text>']
        for i,(r,v) in enumerate(zip(overview,vals)):
            y=55+i*37;x=x0+span*(math.log10(max(v,1e-6))-lo)/(hi-lo)
            svg.extend([f'<text x="20" y="{y+5}">{html.escape(r["method"])}</text>',f'<line x1="{x0}" x2="{x}" y1="{y}" y2="{y}" stroke="#94a3b8" stroke-width="2"/>',f'<circle cx="{x}" cy="{y}" r="5" fill="#2563eb"/>',f'<text x="{x+10}" y="{y+5}">{v:.3g}</text>'])
        for k in range(lo,hi+1):
            x=x0+span*(k-lo)/(hi-lo);svg.append(f'<text x="{x}" y="{height-15}" text-anchor="middle">10^{k}</text>')
        svg.append('</g></svg>');(out/filename).write_text(''.join(svg),encoding='utf8')
    chart('median_bytes','Median application-frame bytes (log scale)','bytes.svg')
    chart('median_ms','Median end-to-end recovery ms (log scale)','latency.svg')
    (out/'audit.json').write_text(json.dumps(dict(status='PASS',mode=meta['mode'],recovery_rows=len(raw),ablation_rows=len(ab),write_rows=len(wr),native=meta['mode']!='LOCAL_SMOKE'),indent=2))
    print('Audit PASS:',meta['mode'],len(raw),'rows')
if __name__=='__main__':main()

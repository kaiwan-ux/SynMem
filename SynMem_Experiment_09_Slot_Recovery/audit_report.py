import json,sys,collections,statistics,random,math
from pathlib import Path
from study import cases,cid,config,LOCAL,METHODS,csvwrite,dump
med=statistics.median
def audit(out):
    if not __debug__:raise RuntimeError('audit requires normal Python')
    meta=json.loads((out/'metadata.json').read_text())
    mode=meta['mode'];assert mode in ('FULL','LOCAL_SMOKE','NATIVE_SMOKE')
    methods=LOCAL if mode=='LOCAL_SMOKE' else METHODS
    assert meta['status']=='COMPLETE' and meta['config']==config(mode) and tuple(meta['methods'])==methods
    plan={cid(c):c for c in cases(config(mode))}
    rows=[json.loads(l) for l in (out/'recovery.jsonl').read_text().splitlines()]
    data=collections.defaultdict(dict)
    assert len(rows)==len(plan)*len(methods)==meta['planned_rows']==meta['completed_rows']
    for r in rows:
        k,m=r['case_id'],r['method'];v=data[k]
        assert m in methods and m not in v
        assert tuple(r[x] for x in ('records','payload_bytes','fault','difference','rtt_ms','bandwidth_mbps','blocked','seed','group'))==plan[k]
        assert r['missing']+r['extra']==r['difference']
        assert r['bytes']==r['tx']+r['rx']==sum(x['bytes'] for x in r['ops'])
        assert r['rounds']==len(r['ops']) and math.isfinite(r['ms']) and r['ms']>0
        assert r['outcome'] in ('exact','refused')
        if r['outcome']=='exact':
            assert r['returned_body_sha256']==r['target_body_sha256'] and not (r['blocked'] and r['missing'])
        else:assert r['returned_body_sha256'] is None
        v[m]=r
    assert set(data)==set(plan)
    for k,v in data.items():
        order=list(methods);random.Random(k).shuffle(order)
        assert all(v[m]['order']==i for i,m in enumerate(order))
        assert len({(r['target_body_sha256'],r['observed_body_sha256']) for r in v.values()})==1
    results=[];pairs=[];summary=[];detail=collections.defaultdict(list)
    for r in rows:detail[tuple(r[x] for x in ('group','records','fault','difference','rtt_ms','method'))].append(r)
    for key,group in sorted(detail.items()):
        a=dict(zip(('group','records','fault','difference','rtt_ms','method'),key))
        a.update(exact=sum(r['outcome']=='exact' for r in group),runs=len(group),median_ms=med(r['ms'] for r in group),median_bytes=med(r['bytes'] for r in group),median_rpc=med(r['rounds'] for r in group))
        summary.append(a)
    csvwrite(out/'strata.csv',summary)
    for k,v in data.items():
        a=v['residual']
        for m,b in v.items():
            if m=='residual':continue
            good=a['outcome']==b['outcome']=='exact'
            pairs.append(dict(case=k,group=a['group'],fault=a['fault'],n=a['records'],d=a['difference'],rtt=a['rtt_ms'],seed=a['seed'],baseline=m,exact_pair=good,
              byte_gain=100*(1-a['bytes']/b['bytes']) if good else None,time_gain=100*(1-a['ms']/b['ms']) if good else None))
    csvwrite(out/'paired.csv',pairs)
    for m in methods:
        if m=='residual':continue
        for g in ('primary','stress','stale','burst','delete','mixed'):
            p=[r for r in pairs if r['baseline']==m and (r['group']==g or (r['group']=='primary' and r['fault']==g))]
            q=[r for r in p if r['exact_pair']]
            if not q:continue
            b=med(r['byte_gain'] for r in q);t=med(r['time_gain'] for r in q)
            joint=sum(min(r['time_gain'],r['byte_gain'])>=5 for r in q)
            losses=sum(min(r['time_gain'],r['byte_gain'])< -10 for r in q)
            results.append(dict(baseline=m,group=g,planned=len(p),paired=len(q),median_byte_gain_pct=b,median_time_gain_pct=t,joint5=joint,loss10=losses,
                                passes=len(q)==len(p) and t>=5 and b>=0 and joint>=len(p)/4 and losses<=len(p)/4))
    csvwrite(out/'comparison.csv',results)
    counts=[dict(method=m,exact=sum(v[m]['outcome']=='exact' for v in data.values()),refused=sum(v[m]['outcome']=='refused' for v in data.values()),wrong=0,
        avoidable=sum(v[m]['outcome']=='refused' and v[m]['expected']=='recoverable' for v in data.values())) for m in methods]
    csvwrite(out/'outcomes.csv',counts)
    primary={r['baseline']:r for r in results if r['group']=='primary'}
    gate=all(v['residual']['outcome']==('refused' if v['residual']['blocked'] and v['residual']['missing'] else 'exact') for v in data.values())
    verdict='SMOKE ONLY'
    if mode=='FULL':
        passed=gate and all(primary.get(m,{}).get('passes') for m in ('official_batched','synmem_7c','minisketch','manifest_batch','merkle','adaptive_manifest','verified_index'))
        verdict='PROMISING ON THIS MATRIX' if passed else 'STOP AND RETAIN E1-E8'
    report=['# SynMem E09 | '+verdict,'','Audit passed. Mode '+mode+'. '+str(len(rows))+' recovery executions.','Positive paired median gains favor residual. Negative values favor comparator. Only exact pairs enter percentages.','',
        '|Comparator|Pairs|Bytes gain %|Time gain %|Joint >=5%|Either loss >10%|','|---|---:|---:|---:|---:|---:|']
    for m,r in primary.items():report.append(f"|{m}|{r['paired']}/{r['planned']}|{r['median_byte_gain_pct']:.2f}|{r['median_time_gain_pct']:.2f}|{r['joint5']}|{r['loss10']}|")
    report+=['','See comparison.csv for stress and fault slices. See outcomes.csv for refusals. Performance and novelty require separate interpretation.']
    (out/'summary.md').write_text('\n'.join(report),encoding='utf8')
    dump(out/'audit.json',dict(rows=len(rows),mode=mode,status='PASS',candidate_availability=gate,decision=verdict))
    print(verdict)
if __name__=='__main__':audit(Path(sys.argv[1]))

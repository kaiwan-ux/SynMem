"""Read-only independent metrics and estimator audit for a completed E07C run."""
import collections
import csv
import hashlib
import json
import math
import statistics
import sys
import zipfile
from pathlib import Path

from core import EXPECTED, DurableStore
from e06_runner_reference import target_values, body_digest
from workloads_7c import damage
from run_7c import METHODS, make_cases, case_id, order_for, file_hashes

ROOT=Path(__file__).resolve().parent
BASELINES=("official_batched","official_budget","e06_hybrid","manifest","cap_only","air_7b","deferred_gap","deferred_full")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def read_csv(path):
    with path.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))

def export(path,rows):
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def near(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-12,abs_tol=1e-12),(a,b)

def paired(groups,method,base):
    x=[g[method]["bytes"]/g[base]["bytes"] for g in groups]
    y=[g[method]["ms"]/g[base]["ms"] for g in groups]
    return dict(n=len(x),median_byte_reduction_pct=100*(1-statistics.median(x)),median_latency_reduction_pct=100*(1-statistics.median(y)),
        both_at_least_5pct=sum(a<=.95 and b<=.95 for a,b in zip(x,y)),latency_at_least_5pct=sum(b<=.95 for b in y),
        byte_regressions_over_10pct=sum(a>1.1 for a in x),latency_regressions_over_10pct=sum(b>1.1 for b in y))

def estimate(keys,observed,width):
    # Independently accumulate signed authority-minus-observed buckets.
    buckets=[0]*width
    for k in keys:
        buckets[k%width]+=1 if k >= 2**63 else -1
    for k in observed:
        buckets[k%width]-=1 if k >= 2**63 else -1
    gap=abs(len(keys)-len(observed))
    return min(len(keys)+len(observed),max(gap,sum(v*v for v in buckets)))

def audit(folder,archive):
    meta=json.loads((folder/"run_metadata.json").read_text())
    p=meta["provenance"]
    assert meta["status"]=="COMPLETE" and p["mode"]=="official_upstream_go"
    assert p["harness_sha256"]==file_hashes()
    assert p["upstream_tests"]==p["bridge_selftest"]=="PASS"
    for line in (ROOT/"SHA256SUMS").read_text().splitlines():
        expected,name=line.split("  ",1)
        assert sha((ROOT/name).read_bytes())==expected
    for rel,want in EXPECTED.items():
        assert sha((ROOT/"engine_source"/rel).read_bytes())==sha((ROOT.parents[1]/rel).read_bytes())==want
    for name,want in p["upstream_files"].items():
        assert sha((ROOT/"official_riblt"/name).read_bytes())==want
    for n in ("bridge_source_sha256","executable_sha256"):
        path=ROOT/("official_riblt/cmd/synmembridge/main.go" if n.startswith("bridge") else "bin/synmembridge.exe")
        assert sha(path.read_bytes())==p[n]
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        hashes=json.loads(z.read("SHA256SUMS.json"))
        assert all(sha(z.read(name))==h for name,h in hashes.items())
        assert sha(z.read("build/build.log"))==p["build_log_sha256"]
        assert json.loads(z.read("build/build_metadata.json"))["executable_sha256"]==p["executable_sha256"]
        assert z.read("results/raw_trials.jsonl")== (folder/"raw_trials.jsonl").read_bytes()
    rows=[json.loads(line) for line in (folder/"raw_trials.jsonl").read_text().splitlines()]
    csvrows=read_csv(folder/"raw_trials.csv")
    assert len(csvrows)==len(rows)
    for j,c in zip(rows,csvrows):
        assert all(c[k]==("" if j.get(k) is None else str(j[k])) for k in c)
    cases={case_id(c):c for c in make_cases(meta["config"])}
    actual=collections.defaultdict(dict)
    for row in rows:
        assert row["method"] not in actual[row["case_id"]]
        actual[row["case_id"]][row["method"]]=row
    assert set(actual)==set(cases) and len(rows)==len(cases)*len(METHODS)==meta["completed_rows"]==meta["planned_rows"]
    targets={}
    estimators=[]
    for cid,case in cases.items():
        n,size,f,d,rtt,bw,blocked,seed,group=case
        if (n,size) not in targets:
            targets[n,size]=target_values(n,size)[1]
        target=targets[n,size]
        observed,actual_d,missing,extra=damage(target,d,f,seed)
        filtered={k for k,v in observed.items() if DurableStore.valid(k,v)}
        gap=abs(len(target)-len(filtered))
        th=body_digest(target);oh=body_digest(observed)
        g=actual[cid]
        assert set(g)==set(METHODS)
        for index,method in enumerate(order_for(case)):
            r=g[method]
            assert (r["records"],r["payload_bytes"],r["fault"],r["difference"],r["rtt_ms"],r["bandwidth_mbps"],r["blocked"],r["seed"],r["group"])==case
            assert (r["order"],r["missing"],r["extra"],r["target_body_sha256"],r["observed_body_sha256"])==(index,missing,extra,th,oh)
            outcome="refused" if blocked and missing else "exact"
            assert r["outcome"]==r["expected"]==outcome
            assert r["returned_body_sha256"]==(th if outcome=="exact" else None)
            assert r["bytes"]==r["tx"]+r["rx"] and r["bytes"]>0 and r["rounds"]>=1 and r["ms"]>0 and math.isfinite(r["ms"])
            if method in ("official_budget","cap_only","air_7b"):
                cap=r["manifest_quote"]*2 if method in ("cap_only","air_7b") else r["manifest_quote"]//2
                assert r["cap"]==cap and 0<=r["discovery_bytes"]<=cap+r["manifest_quote"]*int(r["manifest_used"])
            if method in ("deferred_gap","deferred_full","synmem_7c"):
                width={"deferred_gap":0,"deferred_full":128,"synmem_7c":32}[method]
                assert r["count_gap"]==gap
                assert r["cap"]==2*r["manifest_quote"] and 0<=r["prefix_discovery_bytes"]<=r["cap"]
                assert r["manifest_bytes"]<=r["manifest_quote"]+2048
                assert r["discovery_bytes"]==r["prefix_discovery_bytes"]+r["manifest_bytes"]<=r["bytes"]
                assert r["manifest_used"]==bool(r["manifest_bytes"])
                assert r["initial_prefix"] in (0,min(1024,max(32,2*gap+16)))
                offset=r["initial_prefix"]
                assert r["initial_prefix"]==g["deferred_gap"]["initial_prefix"]
                sent=False;predicted=gap;prefix_bytes=r["initial_discovery_bytes"]
                trace=r["deferred_trace"]
                sketch_total=0;prefix_rpcs=int(offset>0)
                for j,t in enumerate(trace):
                    assert t["offset"]==offset and offset>0 and t["bytes"]>0
                    should_send=bool(width and not sent and 4*gap<=offset)
                    assert t["sketch_bytes"]==(4*((4*width+2)//3) if should_send else 0)
                    if should_send:
                        predicted=estimate(set(target),filtered,width)
                        sent=True
                    assert t["estimate"]==predicted
                    sketch_total+=t["sketch_bytes"]
                    if t["route"]=="prefix":
                        assert t["symbols"]>0
                        offset+=t["symbols"];prefix_bytes+=t["bytes"];prefix_rpcs+=1
                    else:
                        assert t["route"]=="manifest" and j==len(trace)-1 and t["symbols"]==0 and t["bytes"]==r["manifest_bytes"]
                assert offset==r["symbol_count"]<=8192
                assert r["prefix_discovery_bytes"]==prefix_bytes and r["prefix_rpcs"]==prefix_rpcs
                assert r["estimate_sent"]==sent and r["estimator_bytes"]==sketch_total
                assert r["decode_failures"]>=len(trace)
                assert r["estimate"]==(predicted if trace else None)
        if group=="primary":
            for m in ("deferred_gap","deferred_full","synmem_7c"):
                r=g[m]
                estimators.append(dict(case_id=cid,records=n,fault=f,difference=d,count_gap=gap,method=m,
                    first_prefix=r["initial_prefix"],activated=r["estimate_sent"],estimate=r["estimate"],estimator_bytes=r["estimator_bytes"],
                    prefix_rpcs=r["prefix_rpcs"],rounds=r["rounds"],path=r["path"],deferred_exchanges=len(r["deferred_trace"])))
    primary=[actual[cid] for cid,c in cases.items() if c[-1]=="primary"]
    previous=json.loads((folder/"audit.json").read_text())
    assert previous["audit"]=="PASS" and previous["primary"]==len(primary)
    for m in METHODS:
        for b in BASELINES:
            wanted=paired(primary,m,b)
            for k,v in wanted.items():near(previous["methods"][m]["versus"][b][k],v)
    raw_pairs=read_csv(folder/"matched_pairs.csv")
    expected_pairs={(g[m]["case_id"],m,b):(g[m]["bytes"]/g[b]["bytes"],g[m]["ms"]/g[b]["ms"]) for g in primary for m in METHODS for b in BASELINES}
    assert len(raw_pairs)==len(expected_pairs)
    for row in raw_pairs:
        x,y=expected_pairs.pop((row["case_id"],row["method"],row["baseline"]))
        near(row["byte_ratio_candidate_over_baseline"],x);near(row["latency_ratio_candidate_over_baseline"],y)
    assert not expected_pairs
    strata=collections.defaultdict(list)
    for g in primary:
        r=g["synmem_7c"]
        strata[tuple(str(r[k]) for k in ("records","fault","difference","rtt_ms","bandwidth_mbps"))].append(g)
    stratrows=read_csv(folder/"strata.csv")
    assert len(stratrows)==len(strata)*len(METHODS)
    for row in stratrows:
        key=tuple(row[k] for k in ("records","fault","difference","rtt_ms","bandwidth_mbps"))
        for k,v in paired(strata[key],row["method"],"official_batched").items():near(row[k],v)
    wide=paired(primary,"synmem_7c","official_batched")
    def union(groups):
        return sum(g["synmem_7c"]["bytes"]/g["official_batched"]["bytes"]>1.1 or g["synmem_7c"]["ms"]/g["official_batched"]["ms"]>1.1 for g in groups)
    all_union=union(primary)
    criteria={"latency":wide["median_latency_reduction_pct"]>=5,"bytes":wide["median_byte_reduction_pct"]>=0,
              "joint":wide["both_at_least_5pct"]>=.25*len(primary),"regressions":all_union<=.25*len(primary)}
    assert previous["feasibility_screen"]["criteria"]==criteria and previous["feasibility_screen"]["union_regressions_over_10pct"]==all_union
    smoke=meta["scope"]=="SMOKE ONLY; not evaluation"
    assert previous["feasibility_screen"]["pass_all"]==(None if smoke else all(criteria.values()))
    subsets={"stale_mixed":[g for g in primary if g["synmem_7c"]["fault"] in ("stale","mixed")],
             "deletion":[g for g in primary if g["synmem_7c"]["fault"]=="delete"]}
    for name,groups in subsets.items():
        for m in METHODS:
            for k,v in paired(groups,m,"official_batched").items():near(previous["subsets"][name][m][k],v)
    st=subsets["stale_mixed"];de=subsets["deletion"]
    sm=paired(st,"synmem_7c","official_batched");dm=paired(de,"synmem_7c","official_batched")
    special={"stale_mixed_latency":sm["median_latency_reduction_pct"]>=10,"stale_mixed_bytes":sm["median_byte_reduction_pct"]>=0,
         "stale_mixed_joint":sm["both_at_least_5pct"]>=.25*len(st),"stale_mixed_regressions":union(st)<=.25*len(st),
         "deletion_latency":dm["median_latency_reduction_pct"]>=-5,"deletion_bytes":dm["median_byte_reduction_pct"]>=-2,
         "deletion_regressions":union(de)<=.25*len(de)}
    sp=previous["specialized_screen"]
    assert sp["criteria"]==special and sp["stale_mixed_union"]==union(st) and sp["deletion_union"]==union(de)
    assert sp["pass_all"]==(None if smoke else all(special.values()))
    for method in ("deferred_gap","deferred_full","synmem_7c"):
        a=previous["activation"][method]
        assert a["cases"]==len(primary)
        assert a["activated"]==sum(g[method]["estimate_sent"] for g in primary)
        assert a["sketch_bytes"]==sum(g[method]["estimator_bytes"] for g in primary)
    trace_csv=read_csv(folder/"controller_trace.csv")
    fields=("case_id","method","fault","records","difference","count_gap","initial_prefix","estimator_bytes","estimate","prefix_rpcs","rounds","path","prefix_discovery_bytes","manifest_bytes","bytes","ms")
    expected_trace={(g[m]["case_id"],m):g[m] for g in primary for m in ("deferred_gap","deferred_full","synmem_7c")}
    assert len(trace_csv)==len(expected_trace)
    for c in trace_csv:
        raw=expected_trace.pop((c["case_id"],c["method"]))
        for key in fields:
            csv_key="gap" if key=="count_gap" else key
            assert c[csv_key]==("" if raw[key] is None else str(raw[key]))
    assert not expected_trace
    assert not (folder/"execution_errors.jsonl").exists()
    factors=[]
    for factor in ("records","fault","density","rtt_ms","bandwidth_mbps"):
        sub=collections.defaultdict(list)
        for g in primary:
            r=g["synmem_7c"]
            val=r["difference"]/r["records"] if factor=="density" else r[factor]
            sub[val].append(g)
        for v,groups in sorted(sub.items()):
            for m,b in (("synmem_7c","official_batched"),("synmem_7c","deferred_gap"),("synmem_7c","deferred_full"),("synmem_7c","air_7b"),("synmem_7c","cap_only")):
                factors.append(dict(factor=factor,value=v,method=m,baseline=b,**paired(groups,m,b)))
    export(folder/"factor_analysis.csv",factors)
    export(folder/"estimator_audit.csv",estimators)
    report={"audit":"PASS","scope":meta["scope"],"rows":len(rows),"cases":len(cases),"primary":len(primary),"outcomes":dict(collections.Counter(r["outcome"] for r in rows)),
        "matched_pair_rows_verified":len(raw_pairs),"stratum_rows_verified":len(stratrows),"deferred_controller_traces_verified":3*len(cases),"primary_trace_csv_rows_verified":len(trace_csv),"wrong_releases":0,"budget_violations":0,
        "feasibility_criteria":criteria,"union_regressions_over_10pct":all_union,"feasibility_screen":previous["feasibility_screen"]["pass_all"],"specialized_criteria":special,"specialized_screen":sp["pass_all"]}
    (folder/"independent_audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(json.dumps(report,indent=2))
    return report

if __name__=="__main__":
    audit(Path(sys.argv[1]),Path(sys.argv[2]))

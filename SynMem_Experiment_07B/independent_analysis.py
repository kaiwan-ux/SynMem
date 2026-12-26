"""Read-only independent metrics and estimator audit for a completed E07B run."""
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
from e06_runner_reference import target_values, damage, body_digest
from run_7b import METHODS, make_cases, case_id, order_for, file_hashes

ROOT=Path(__file__).resolve().parent
BASELINES=("official_batched","official_budget","e06_hybrid","manifest","adaptive_rebuild","cap_only","estimate_only","cost_only")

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

def estimate(keys,observed):
    # Independently accumulate signed authority-minus-observed buckets.
    buckets=[0]*128
    for k in keys:
        buckets[k%128]+=1 if k >= 2**63 else -1
    for k in observed:
        buckets[k%128]-=1 if k >= 2**63 else -1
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
        predicted=estimate(set(target),filtered)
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
            if method in ("official_budget","cap_only","estimate_only","cost_only","synmem_air"):
                cap=r["manifest_quote"]*(2 if method in ("cap_only","cost_only","synmem_air") else 1)//(1 if method in ("cap_only","cost_only","synmem_air") else 2)
                assert r["cap"]==cap and 0<=r["discovery_bytes"]<=cap+r["manifest_quote"]*int(r["manifest_used"])
            if method in ("cap_only","estimate_only","cost_only","synmem_air"):
                assert r["estimate"]==(predicted if method in ("estimate_only","synmem_air") else gap)
                assert r["estimator_bytes"]==(684 if method in ("estimate_only","synmem_air") else 0)
        if group=="primary":
            estimators.append(dict(case_id=cid,records=n,fault=f,difference=d,count_gap=gap,signed_bucket_estimate=predicted,
                 estimate_only_prefix_rpcs=g["estimate_only"]["prefix_rpcs"],budget_prefix_rpcs=g["official_budget"]["prefix_rpcs"],
                 air_prefix_rpcs=g["synmem_air"]["prefix_rpcs"],batched_prefix_rpcs=g["official_batched"]["prefix_rpcs"],
                 estimate_only_path=g["estimate_only"]["path"],budget_path=g["official_budget"]["path"],air_path=g["synmem_air"]["path"],batched_path=g["official_batched"]["path"]))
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
        r=g["synmem_air"]
        strata[tuple(str(r[k]) for k in ("records","fault","difference","rtt_ms","bandwidth_mbps"))].append(g)
    stratrows=read_csv(folder/"strata.csv")
    assert len(stratrows)==len(strata)*len(METHODS)
    for row in stratrows:
        key=tuple(row[k] for k in ("records","fault","difference","rtt_ms","bandwidth_mbps"))
        for k,v in paired(strata[key],row["method"],"official_batched").items():near(row[k],v)
    wide=paired(primary,"synmem_air","official_batched")
    union=sum(g["synmem_air"]["bytes"]/g["official_batched"]["bytes"]>1.1 or g["synmem_air"]["ms"]/g["official_batched"]["ms"]>1.1 for g in primary)
    criteria={"latency":wide["median_latency_reduction_pct"]>=5,"bytes":wide["median_byte_reduction_pct"]>=0,
              "joint":wide["both_at_least_5pct"]>=.25*len(primary),"regressions":union<=.25*len(primary)}
    assert previous["feasibility_screen"]["criteria"]==criteria and previous["feasibility_screen"]["union_regressions_over_10pct"]==union
    assert previous["feasibility_screen"]["pass_all"]==(None if meta["scope"]=="SMOKE ONLY; not evaluation" else all(criteria.values()))
    assert not (folder/"execution_errors.jsonl").exists()
    factors=[]
    for factor in ("records","fault","density","rtt_ms","bandwidth_mbps"):
        sub=collections.defaultdict(list)
        for g in primary:
            r=g["synmem_air"]
            val=r["difference"]/r["records"] if factor=="density" else r[factor]
            sub[val].append(g)
        for v,groups in sorted(sub.items()):
            for m,b in (("synmem_air","official_batched"),("estimate_only","official_budget"),("cost_only","cap_only"),("synmem_air","cost_only")):
                factors.append(dict(factor=factor,value=v,method=m,baseline=b,**paired(groups,m,b)))
    export(folder/"factor_analysis.csv",factors)
    export(folder/"estimator_audit.csv",estimators)
    report={"audit":"PASS","scope":meta["scope"],"rows":len(rows),"cases":len(cases),"primary":len(primary),"outcomes":dict(collections.Counter(r["outcome"] for r in rows)),
        "matched_pair_rows_verified":len(raw_pairs),"stratum_rows_verified":len(stratrows),"controller_estimates_verified":4*len(cases),"wrong_releases":0,"budget_violations":0,
        "feasibility_criteria":criteria,"union_regressions_over_10pct":union,"feasibility_screen":previous["feasibility_screen"]["pass_all"]}
    (folder/"independent_audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(json.dumps(report,indent=2))
    return report

if __name__=="__main__":
    audit(Path(sys.argv[1]),Path(sys.argv[2]))

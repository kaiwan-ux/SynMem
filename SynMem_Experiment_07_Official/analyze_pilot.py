"""Independent audit and descriptive analysis of the completed official E07 pilot."""
import collections
import csv
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

from core import EXPECTED
from e06_runner_reference import target_values, damage, body_digest
from run import METHODS, make_cases

ROOT=Path(__file__).resolve().parent

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def export(path, rows):
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main(folder):
    folder=Path(folder)
    meta=json.loads((folder/"run_metadata.json").read_text())
    official=json.loads((ROOT/"bin/build_metadata.json").read_text())
    recorded=meta["provenance"]
    assert meta["status"]=="COMPLETE" and recorded["mode"]=="official_upstream_go"
    for k,v in official.items():
        assert recorded[k]==v,k
    for file,want in recorded["harness_sha256"].items():
        assert sha(ROOT/file)==want,file
    assert sha(ROOT/"bin/synmembridge.exe")==official["executable_sha256"]
    assert sha(ROOT/"bin/build.log")==official["build_log_sha256"]
    assert sha(ROOT/"official_riblt/cmd/synmembridge/main.go")==official["bridge_source_sha256"]
    assert official["upstream_tests"]==official["bridge_selftest"]=="PASS"
    for name,want in official["upstream_files"].items():
        assert sha(ROOT/"official_riblt"/name)==want
    for rel,want in EXPECTED.items():
        assert sha(ROOT/"engine_source"/rel)==want
        assert sha(ROOT.parents[1]/rel)==want
    for line in (ROOT/"SHA256SUMS").read_text().splitlines():
        digest,rel=line.split(maxsplit=1)
        assert sha(ROOT/rel.strip())==digest,rel
    assert meta["config"]==json.loads((ROOT/"pilot_config.json").read_text())
    expected={hashlib.sha256(json.dumps(c).encode()).hexdigest()[:20]:c for c in make_cases(meta["config"])}
    rows=[json.loads(l) for l in (folder/"raw_trials.jsonl").read_text().splitlines()]
    data=collections.defaultdict(dict)
    for r in rows:
        assert r["method"] not in data[r["case_id"]]
        data[r["case_id"]][r["method"]]=r
    assert len(rows)==meta["planned_rows"]==meta["completed_rows"]==160
    assert len(data)==32 and set(data)==set(expected)
    targets={}
    for cid,case in expected.items():
        n,p,fault,d,rtt,blocked,seed=case
        if (n,p) not in targets:
            targets[n,p]=target_values(n,p)[1]
        target=targets[n,p]
        _,actual,missing,extra=damage(target,d,fault,seed)
        target_hash=body_digest(target)
        order=list(METHODS);random.Random(cid).shuffle(order)
        assert set(data[cid])==set(METHODS)
        for m,row in data[cid].items():
            assert (row["records"],row["payload_bytes"],row["fault"],row["difference"],row["rtt_ms"],row["blocked"],row["seed"])==case
            assert (row["difference"],row["missing"],row["extra"])==(actual,missing,extra)
            assert row["target_body_sha256"]==target_hash
            expected_outcome="refused" if blocked and missing else "exact"
            assert row["outcome"]==row["expected"]==expected_outcome
            assert row["returned_body_sha256"]==(target_hash if expected_outcome=="exact" else None)
            assert row["order"]==order.index(m)
            assert math.isfinite(row["ms"]) and row["ms"]>=0 and row["bytes"]>0 and row["rounds"]>=1
            if m.startswith("official"):
                assert 0<=row["symbol_count"]<=8192
                assert row["cap"]==row["manifest_quote"]//2
                assert 0<=row["discovery_bytes"]<=row["bytes"]
                if m=="official_budget":
                    assert row["discovery_bytes"]<=row["cap"]+row["manifest_quote"]*int(row["manifest_used"])
    with (folder/"raw_trials.csv").open(encoding="utf8",newline="") as f:
        csvrows=list(csv.DictReader(f))
    assert len(csvrows)==len(rows)
    for raw,c in zip(rows,csvrows):
        assert all(c[k]==("" if raw.get(k) is None else str(raw[k])) for k in c)
    primary=[g for g in data.values() if g["official_budget"]["difference"]>0 and not g["official_budget"]["blocked"]]
    assert len(primary)==20
    summary=json.loads((folder/"audit.json").read_text())
    for method in METHODS:
        group=[g[method] for g in data.values()]
        s=summary["methods"][method]
        assert s["exact"]==sum(r["outcome"]=="exact" for r in group)
        assert s["refused"]==sum(r["outcome"]=="refused" for r in group)
        for baseline in ("e06_hybrid","official_batched"):
            paired=[(g[baseline],g[method]) for g in primary]
            a=s["comparisons"][baseline]
            assert a["matched_damaged_unblocked"]==len(paired)
            assert math.isclose(a["median_paired_byte_ratio"],statistics.median(x["bytes"]/y["bytes"] for x,y in paired))
            assert math.isclose(a["median_paired_speed_ratio"],statistics.median(x["ms"]/y["ms"] for x,y in paired))
            assert a["both_improved"]==sum(x["bytes"]>y["bytes"] and x["ms"]>y["ms"] for x,y in paired)
    groups=collections.defaultdict(list)
    for g in data.values():
        r=g["official_budget"]
        groups[(r["records"],r["fault"],r["difference"],r["rtt_ms"],r["blocked"])].append(g)
    strata=[]
    for key,gs in sorted(groups.items()):
        for m in METHODS:
            rs=[g[m] for g in gs]
            strata.append(dict(zip(("records","fault","difference","rtt_ms","blocked"),key),method=m,n=len(rs),
                exact=sum(r["outcome"]=="exact" for r in rs),refused=sum(r["outcome"]=="refused" for r in rs),
                median_bytes=statistics.median(r["bytes"] for r in rs),median_ms=statistics.median(r["ms"] for r in rs),
                median_rounds=statistics.median(r["rounds"] for r in rs),
                manifest_fallback=sum(bool(r.get("manifest_used")) for r in rs)))
    export(folder/"stratum_summary.csv",strata)
    pairs=[]
    for g in primary:
        b=g["official_budget"];a=g["official_batched"];e=g["e06_hybrid"]
        pairs.append(dict(case_id=b["case_id"],records=b["records"],fault=b["fault"],difference=b["difference"],rtt_ms=b["rtt_ms"],seed=b["seed"],
            budget_bytes=b["bytes"],batched_bytes=a["bytes"],e06_bytes=e["bytes"],
            budget_ms=b["ms"],batched_ms=a["ms"],e06_ms=e["ms"],
            batched_over_budget_byte_ratio=a["bytes"]/b["bytes"],batched_over_budget_speed_ratio=a["ms"]/b["ms"],
            e06_over_budget_byte_ratio=e["bytes"]/b["bytes"],e06_over_budget_speed_ratio=e["ms"]/b["ms"],
            budget_path=b["path"],batched_path=a["path"],budget_cap=b["cap"],budget_discovery_bytes=b["discovery_bytes"],
            budget_manifest_used=b["manifest_used"]))
    export(folder/"primary_matched_pairs.csv",pairs)
    report={"audit":"PASS","supplied_manifest_entries":len((ROOT/"SHA256SUMS").read_text().splitlines()),"upstream_files_verified":len(official["upstream_files"]),"rows":len(rows),"cases":len(data),"primary_pairs":len(primary),"exact":sum(r["outcome"]=="exact" for r in rows),"refused":sum(r["outcome"]=="refused" for r in rows),"wrong":0,"budget_violations":0,
        "budget_paths":dict(collections.Counter(r["path"] for r in rows if r["method"]=="official_budget")),
        "uncapped_paths":dict(collections.Counter(r["path"] for r in rows if r["method"]=="official_batched")),
        "scope":"Reconstructed deterministic targets, fault differences, order, full case coverage, source/executable/config hashes, CSV parity and matched metrics. Runtime full map equality and socket timing are independently checked by recorded evaluator hashes and counters, not re-measured."}
    (folder/"independent_audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,2,figsize=(12,5.5),sharey=True)
    labels=[]; xs=[]
    for i,r in enumerate(pairs):
        labels.append(f"{r['records']:,} / {r['fault']} {r['difference']} / {r['rtt_ms']} ms / {r['seed']}")
        xs.append(i)
    for ax,y1,y2,label in [(axs[0],"batched_over_budget_byte_ratio","e06_over_budget_byte_ratio","Baseline / budget bytes"),(axs[1],"batched_over_budget_speed_ratio","e06_over_budget_speed_ratio","Baseline / budget time")]:
        ax.axvline(1,color="#64748b",linestyle="--",linewidth=1)
        ax.scatter([r[y1] for r in pairs],xs,label="Official batched",color="#356cb0",s=27)
        ax.scatter([r[y2] for r in pairs],xs,label="E06 hybrid",color="#16805c",s=27)
        ax.set_xscale("log");ax.set_xlabel(label);ax.grid(axis="x",alpha=.2)
    axs[0].set_yticks(xs,labels,fontsize=7)
    axs[0].invert_yaxis()
    axs[1].legend(fontsize=8)
    fig.suptitle("E07 pilot: matched damaged, unblocked cases (ratios > 1 favor budgeted recovery)")
    fig.tight_layout()
    for ext in ("png","svg","pdf"):fig.savefig(folder/f"primary_matched_ratios.{ext}",dpi=180,bbox_inches="tight")
    plt.close(fig)
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main(sys.argv[1])

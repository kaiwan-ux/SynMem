"""Cross-check matched descriptive statistics against complete E06 raw rows."""
import collections
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path
from core import EXPECTED, METHODS
from run import config_cases

KEYS=("records","payload_bytes","difference","rtt_ms","fault","payload_blocked")
RUNS=("smoke","pilot","main","large")

def read_csv(path):
    with path.open(newline="",encoding="utf8") as stream:
        return list(csv.DictReader(stream))

def approx(actual, expected):
    if expected is None:
        assert actual==""
    else:
        assert math.isclose(float(actual),expected,rel_tol=1e-12,abs_tol=1e-12),(actual,expected)

def check(folder):
    meta=json.loads((folder/"run_metadata.json").read_text())
    assert meta["status"]=="COMPLETE" and meta["source_sha256"]==EXPECTED
    assert meta["config"]==json.loads((Path("configs")/(folder.name+".json")).read_text())
    rows=[json.loads(line) for line in (folder/"raw_trials.jsonl").read_text().splitlines()]
    groups=collections.defaultdict(dict)
    for r in rows:
        key=tuple(str(r[k]) for k in KEYS)
        assert r["method"] not in groups[key].setdefault(r["case_id"],{})
        groups[key][r["case_id"]][r["method"]]=r
        assert set(r["attempted_cells"])<=set(meta["ladder"])
    case_count=sum(len(x) for x in groups.values())
    assert case_count==len(config_cases(meta["config"])) and len(rows)==case_count*len(METHODS)
    pairs=read_csv(folder/"paired_summary.csv")
    strata=read_csv(folder/"stratum_summary.csv")
    assert len(pairs)==len(groups)*(len(METHODS)-1)
    assert len(strata)==len(groups)*len(METHODS)
    seen=set()
    for record in pairs:
        key=tuple(record[k] for k in KEYS)
        baseline=record["baseline"]
        assert (key,baseline) not in seen
        seen.add((key,baseline))
        cases=groups[key]
        comparisons=[(v["adaptive_manifest"],v[baseline]) for v in cases.values()]
        both=[(a,b) for a,b in comparisons if a["outcome"]==b["outcome"]=="exact"]
        assert int(record["n"])==len(comparisons) and int(record["both_exact"])==len(both)
        assert int(record["hybrid_exact"])==sum(a["outcome"]=="exact" for a,b in comparisons)
        assert int(record["baseline_exact"])==sum(b["outcome"]=="exact" for a,b in comparisons)
        approx(record["median_paired_byte_reduction_pct"],statistics.median(100*(1-a["total_bytes"]/b["total_bytes"]) for a,b in both) if both else None)
        approx(record["median_paired_speedup"],statistics.median(b["ms"]/a["ms"] for a,b in both) if both else None)
        assert int(record["hybrid_faster"])==sum(a["ms"]<b["ms"] for a,b in both)
        assert int(record["hybrid_fewer_bytes"])==sum(a["total_bytes"]<b["total_bytes"] for a,b in both)
    counts=collections.Counter(r["outcome"] for r in rows)
    for record in strata:
        key=tuple(record[k] for k in KEYS)
        trials=[v[record["method"]] for v in groups[key].values()]
        exact=[r for r in trials if r["outcome"]=="exact"]
        assert int(record["n"])==len(trials)
        assert int(record["exact"])==len(exact)
        assert int(record["refused"])==sum(r["outcome"]=="refused" for r in trials)
        assert int(record["wrong"])==sum(r["outcome"]=="wrong_release" for r in trials)
        assert int(record["fallback"])==sum(r["fallback"] for r in trials)
        approx(record["median_ms_exact"],statistics.median(r["ms"] for r in exact) if exact else None)
        approx(record["median_bytes_exact"],statistics.median(r["total_bytes"] for r in exact) if exact else None)
        approx(record["median_ms_all"],statistics.median(r["ms"] for r in trials))
        approx(record["median_bytes_all"],statistics.median(r["total_bytes"] for r in trials))
        approx(record["median_rounds"],statistics.median(r["rounds"] for r in trials))
    assert not counts["wrong_release"]
    audit=json.loads((folder/"audit.json").read_text())
    assert audit["status"]=="PASS" and audit["outcomes"]==dict(counts)
    assert audit["execution_error_events"]==0
    return f"{folder.name}: {case_count} matched cases, {len(rows)} raw rows, {len(strata)} method-stratum summaries, {len(pairs)} paired summaries verified; outcomes {dict(counts)}"


if __name__=="__main__":
    for rel,wanted in EXPECTED.items():
        for root in (Path("engine_source"),Path("../..")):
            assert hashlib.sha256((root/rel).read_bytes()).hexdigest()==wanted,rel
    lines=[check(Path("results")/name) for name in RUNS]
    lines.append("All three source hashes match the original workspace and bundled engine. All frozen configs match. Median calculations and matched outcome denominators independently recomputed from saved raw rows. Socket timing and full map equality rely on the original runtime instrumentation and evaluator.")
    Path("independent_audit.txt").write_text("\n".join(lines)+"\n",encoding="utf8")
    print("\n".join(lines))

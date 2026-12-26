"""Independently check the E08 results and summarize matched comparisons."""
import collections
import csv
import hashlib
import json
import math
import statistics
import sys
import zipfile
from pathlib import Path


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def check_archive(path):
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("SHA256SUMS.json"))
        assert archive.testzip() is None
        assert len(set(archive.namelist())) == len(archive.namelist())
        assert set(manifest) == set(archive.namelist()) - {"SHA256SUMS.json"}
        for name, expected in manifest.items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == expected, name
        return len(manifest)


def check_csv(rows, path):
    table = read_csv(path)
    assert len(table) == len(rows)
    for raw, line in zip(rows, table):
        assert set(raw) == set(line)
        for key, value in raw.items():
            if isinstance(value, (dict, list)):
                assert json.loads(line[key]) == value
            else:
                assert line[key] == ("" if value is None else str(value)), key


def main():
    archive = Path(sys.argv[1]).resolve()
    root = archive.parent
    out = root / "results" / archive.name.removeprefix("e08_review_").removesuffix("_complete.zip")
    out = out.with_name("e08_" + out.name)
    meta = json.loads((out / "metadata.json").read_text())
    assert meta["mode"] == "FULL" and meta["status"] == "COMPLETE"
    recovery = read_jsonl(out / "recovery.jsonl")
    writes = read_jsonl(out / "writes.jsonl")
    ablations = read_csv(out / "ablation.csv")
    assert len(recovery) == 1326 and len(writes) == 216 and len(ablations) == 162
    check_csv(recovery, out / "recovery.csv")
    check_csv(writes, out / "writes.csv")
    cases = collections.defaultdict(list)
    for row in recovery:
        cases[row["case_id"]].append(row)
        assert row["bytes"] == row["tx"] + row["rx"]
        assert row["bytes"] == sum(op["bytes"] for op in row["ops"])
        assert row["rounds"] == len(row["ops"])
        assert math.isclose(row["rpc_ms"], sum(op["ms"] for op in row["ops"]))
        assert math.isclose(row["server_ms"], sum(op["server_ms"] for op in row["ops"]))
        assert row["expected"] == ("must_refuse" if row["blocked"] and row["missing"] else "recoverable")
        assert row["outcome"] != "wrong_release"
        if row["outcome"] == "exact":
            assert row["expected"] == "recoverable"
            assert row["target_body_sha256"] == row["returned_body_sha256"]
        else:
            assert row["outcome"] == "refused" and row["returned_body_sha256"] is None
    assert len(cases) == 123
    for group in cases.values():
        assert len(group) == (14 if group[0]["records"] == 10000 and group[0]["group"] == "primary" else 10)
        assert len({r["method"] for r in group}) == len(group)
        assert len({r["target_body_sha256"] for r in group}) == 1
        assert len({r["observed_body_sha256"] for r in group}) == 1
    assert len({(r["records"], r["batch"], r["seed"], r["rep"]) for r in writes}) == 216
    assert all(r["parity"] for r in writes)
    gate_counts = {p: dict(collections.Counter(r["outcome"] for r in ablations if r["policy"] == p))
                   for p in ("body_only", "id_only", "both")}
    assert gate_counts["both"] == {"exact": 9, "refused": 45}
    methods = meta["methods"]
    comparison = []
    for size in (1000, 10000, 100000):
        for method in methods:
            selected = [r for r in recovery if r["records"] == size and r["group"] == "primary" and r["method"] == method]
            assert len(selected) == 24
            exact = [r for r in selected if r["outcome"] == "exact"]
            pairs = [(r, next(x for x in cases[r["case_id"]] if x["method"] == "adaptive_manifest")) for r in exact]
            pairs = [(r, b) for r, b in pairs if b["outcome"] == "exact"]
            comparison.append({
                "records": size, "method": method, "exact": len(exact), "runs": len(selected),
                "both_exact": len(pairs),
                "hybrid_median_byte_reduction_pct": statistics.median(100 * (1-b["bytes"]/r["bytes"]) for r,b in pairs) if pairs else None,
                "hybrid_median_latency_reduction_pct": statistics.median(100 * (1-b["ms"]/r["ms"]) for r,b in pairs) if pairs else None,
                "median_bytes": statistics.median(r["bytes"] for r in selected),
                "median_ms": statistics.median(r["ms"] for r in selected),
            })
    primary = read_csv(out / "primary_summary.csv")
    for row in primary:
        selected = [r for r in recovery if r["group"] == "primary" and r["method"] == row["method"]]
        assert len(selected) == int(row["runs"]) == 72
        assert sum(r["outcome"] == "exact" for r in selected) == int(row["exact"])
        assert statistics.median(r["bytes"] for r in selected) == float(row["median_bytes"])
        assert statistics.median(r["ms"] for r in selected) == float(row["median_ms"])
    for filename in ("paired.csv", "strata.csv"):
        assert (out / filename).stat().st_size > 0
    source_files = 0
    for line in (root / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == expected
        source_files += 1
    entries = check_archive(archive)
    report = {
        "status": "PASS",
        "archive": archive.name,
        "verified_archive_entries": entries,
        "frozen_source_files": source_files,
        "recovery_rows": len(recovery),
        "matched_cases": len(cases),
        "outcome_counts": dict(collections.Counter(r["outcome"] for r in recovery)),
        "recoverable_refusals": sum(r["outcome"] == "refused" and r["expected"] == "recoverable" for r in recovery),
        "required_refusals": sum(r["expected"] == "must_refuse" for r in recovery),
        "ablation_counts": gate_counts,
        "durable_write_rows": len(writes),
        "checks": ["raw CSV parity", "count and matched coverage", "frame accounting", "returned body digests",
                   "refusal safety", "write parity", "primary median recomputation", "source and archive SHA-256"],
        "limitations": "Independent verification of stored records and aggregates. No independent replay of all timed trials."
    }
    (out / "independent_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (out / "matched_by_size.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(comparison[0]))
        writer.writeheader()
        writer.writerows(comparison)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

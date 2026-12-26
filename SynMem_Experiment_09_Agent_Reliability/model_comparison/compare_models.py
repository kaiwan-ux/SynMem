"""Compare separate, audited E9-Agent model runs on their matched case matrix."""
import collections
import argparse
import csv
import json
import math
from pathlib import Path
import random
import statistics

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent


def read_run(name, partial=False):
    directory = ROOT / name
    meta = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
    audit = json.loads((directory / "independent_audit.json").read_text(encoding="utf-8"))
    assert meta["status"] == "COMPLETE" or (partial and meta["status"] == "INCOMPLETE")
    assert audit["status"] == "PASS" and audit["verified_trials"] == meta["completed"]
    raw = [json.loads(line) for line in (directory / "trials.jsonl").read_text(encoding="utf-8").splitlines()]
    keyed = {(r["method"], r["fault"], r["scenario"]): r for r in raw}
    assert len(keyed) == len(raw) == meta["completed"] <= 480
    return meta["identity"], keyed, meta["status"]


def cluster_interval(rows, metric):
    by_scenario = collections.defaultdict(list)
    for gpt, qwen in rows:
        by_scenario[gpt["scenario"]].append(int(qwen[metric]) - int(gpt[metric]))
    clusters = [by_scenario[k] for k in sorted(by_scenario)]
    rng = random.Random(91029)
    samples = []
    for _ in range(2000):
        chosen = rng.choices(clusters, k=len(clusters))
        samples.append(100 * statistics.mean(x for cluster in chosen for x in cluster))
    samples.sort()
    return samples[math.ceil(0.025 * len(samples)) - 1], samples[math.ceil(0.975 * len(samples)) - 1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--partial", action="store_true")
    opts = parser.parse_args()
    gpt_id, gpt, _ = read_run("full_gptoss")
    qwen_id, qwen, status = read_run("full_qwen", opts.partial)
    suffix = "_partial" if status != "COMPLETE" else ""
    subset_path = ROOT / "full_qwen" / "subset_plan.json"
    subset = json.loads(subset_path.read_text(encoding="utf-8")) if subset_path.exists() else None
    if subset:
        raw_qwen = (ROOT / "full_qwen" / "trials.jsonl").read_bytes()
        frozen_prefix = b"".join(raw_qwen.splitlines(keepends=True)[:subset["prefix_trials"]])
        import hashlib
        assert hashlib.sha256(frozen_prefix).hexdigest() == subset["prefix_sha256"]
        assert len(qwen) <= subset["planned_subset_trials"]
        assert {key[2] for key in qwen} <= set(subset["scenario_ids"])
        for i, r in enumerate(qwen.values()):
            if r["trace"]:
                actual_cap = r["trace"]["provider"].get("request_max_tokens", 1024)
                expected_cap = 1024 if i < subset["prefix_trials"] else 1000
                assert actual_cap == expected_cap
                assert r["trace"]["usage"]["completion_tokens"] <= expected_cap
        if len(qwen) == subset["planned_subset_trials"]:
            suffix = "_subset_240"
    assert gpt_id["model"] == "openai/gpt-oss-120b"
    assert qwen_id["model"] == "qwen/qwen3.8-27b"
    assert {k: v for k, v in gpt_id.items() if k != "model"} == {
        k: v for k, v in qwen_id.items() if k != "model"}
    assert qwen.keys() <= gpt.keys()
    if status == "COMPLETE":
        assert gpt.keys() == qwen.keys()
    matched = collections.defaultdict(list)
    for key, new in qwen.items():
        old = gpt[key]
        for name in ("expected", "order", "target_hash", "observed_hash", "release_hash", "released", "retrieved"):
            assert old[name] == new[name], (key, name)
        if old["released"]:
            assert old["trace"]["prompt"] == new["trace"]["prompt"], key
        matched[(old["method"], "all")].append((old, new))
        matched[(old["method"], old["fault"])].append((old, new))

    detail = []
    outcomes = ("task_success", "wrong_action", "memory_refused", "model_no_call", "invalid_or_truncated")
    for (method, fault), pairs in matched.items():
        for outcome in outcomes:
            g = sum(r[outcome] for r, _ in pairs)
            q = sum(r[outcome] for _, r in pairs)
            lo, hi = cluster_interval(pairs, outcome)
            detail.append(dict(method=method, fault=fault, outcome=outcome, matched=len(pairs),
                               gpt_oss_count=g, qwen_count=q, qwen_minus_gpt_pp=100*(q-g)/len(pairs),
                               interval_low_pp=lo, interval_high_pp=hi))

    with (OUT / f"matched_outcomes{suffix}.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(detail[0]))
        writer.writeheader()
        writer.writerows(detail)

    lines = [
        "# Experiment 09 Agent Reliability model comparison", "",
        f"Compared {len(qwen)} matched trials from GPT-OSS 120B and Qwen 3.8 27B. The full matrix contains 24 scenarios, five faults and four methods. The comparison verified identical target, observed and released maps, retrieval results and prompts across models.", "",
        "| Method | GPT-OSS correct | Qwen correct | Qwen minus GPT-OSS | 95% scenario-cluster interval | GPT-OSS wrong | Qwen wrong |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in detail:
        if row["fault"] != "all" or row["outcome"] != "task_success":
            continue
        wrong = next(r for r in detail if r["method"] == row["method"] and r["fault"] == "all" and r["outcome"] == "wrong_action")
        n = row["matched"]
        lines.append(f"| {row['method']} | {row['gpt_oss_count']}/{n} | {row['qwen_count']}/{n} | "
                     f"{row['qwen_minus_gpt_pp']:+.2f} pp | [{row['interval_low_pp']:.2f}, {row['interval_high_pp']:.2f}] pp | "
                     f"{wrong['gpt_oss_count']} | {wrong['qwen_count']} |")
    if suffix == "_partial":
        lines.extend(["", "Qwen is incomplete. These outcomes cover the completed checkpoint prefix and remain provisional."])
    elif suffix == "_subset_240":
        lines.extend(["", "The 240-trial subset is complete. It uses the first 12 fixed-order scenario blocks, with three scenarios per tool family and three per record-count/RTT combination. The 240 other GPT-OSS matrix trials are outside the matched comparison."])

    if subset:
        traces_by_cap = collections.defaultdict(list)
        for row in qwen.values():
            if row["trace"]:
                traces_by_cap[row["trace"]["provider"].get("request_max_tokens", 1024)].append(row)
        lines.extend(["", "## Completion ceilings", "",
                      "GPT-OSS used 1,024 completion tokens throughout. Qwen used 1,024 for the first 142 checkpointed trials and 1,000 for subsequent trials. Groq required the change for the free-plan credential. Both models used the same prompts, tool schemas and temperature; each used its provider reasoning default.", "",
                      "| Qwen ceiling | API responses | Maximum observed completion tokens | Length finishes | Other invalid outputs |",
                      "| ---: | ---: | ---: | ---: | ---: |"])
        for cap, rows in sorted(traces_by_cap.items(), reverse=True):
            longest = max(r["trace"]["usage"]["completion_tokens"] for r in rows)
            length = sum(r["trace"]["provider"]["finish_reason"] == "length" for r in rows)
            invalid = sum(r["invalid_or_truncated"] and r["trace"]["provider"]["finish_reason"] != "length" for r in rows)
            lines.append(f"| {cap} | {len(rows)} | {longest} | {length} | {invalid} |")
        lines.extend(["", "The comparison retains all trial outcomes within the subset, including any refusals or invalid outputs. The two ceiling segments cover different scenarios, so they do not isolate a causal effect of the ceiling. Separate model tables report provider latency."])
    else:
        lines.extend(["", "Both runs used the 1,024-token completion ceiling, temperature zero, and the same native tool schemas. Each model used the provider's reasoning default. Separate model tables report provider latency."])

    lines.extend([
        "", "The interval resamples whole scenarios with all nested faults. Identical outcomes can produce a zero-width interval for this synthetic matrix. The task counts describe these fixed fixtures and these model configurations.",
        "", "The separate model archives retain all responses, scored outcomes, retrieval data, and recovery cost data. The matched outcome table includes every fault, integrity refusal, no-call, and invalid or truncated outcome.",
    ])
    (OUT / f"comparison{suffix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Verified {len(qwen)} matched trial pairs and wrote", len(detail), "outcome rows")


if __name__ == "__main__":
    main()




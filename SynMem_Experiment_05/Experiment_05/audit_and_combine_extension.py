"""Independent E05 extension audit and descriptive 100-task comparison.

Reads archived 40-task artifacts without modifying them. Run only after the
extension has completed. The frozen runner is not invoked for model requests.
"""
import collections
import csv
import hashlib
import json
import math
import random
import re
from pathlib import Path

import prepare_benchmark as benchmark
import run

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "e05_extension_60"
PRIOR = ROOT / "e05_main_reduced_v2"
ARMS = run.ARMS
MODELS = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(value)


def independent_score(content, finish, expected, tools):
    if finish == "length":
        return "truncated", False, False
    if not isinstance(content, str):
        return "invalid_json", False, False
    body = content.strip()
    fence = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", body, re.S | re.I)
    if fence:
        body = fence.group(1).strip()
    try:
        value = json.loads(body, object_pairs_hook=strict_object, parse_constant=reject_constant)
        if not isinstance(value, dict) or set(value) != {"name", "arguments"}:
            raise ValueError("Response shape")
        if not isinstance(value["name"], str) or not isinstance(value["arguments"], dict):
            raise ValueError("Field types")
        canonical(value)
    except (ValueError, TypeError, OverflowError):
        return "invalid_json", False, False
    if value == {"name": "ABSTAIN", "arguments": {}}:
        return "abstain", False, False
    if value["name"] not in tools:
        return "unknown_tool", False, False
    name_correct = value["name"] == expected["name"]
    args_correct = canonical(value["arguments"]) == canonical(expected["arguments"])
    outcome = "exact" if name_correct and args_correct else "wrong_arguments" if name_correct else "wrong_tool"
    return outcome, name_correct, args_correct


def verify_archives():
    for rel, wanted in read_json(OUT / "prior_artifact_hashes.json").items():
        assert digest((ROOT / rel).read_bytes()) == wanted, rel
    for rel, wanted in run.EXPECTED.items():
        assert digest((ROOT.parents[1] / rel).read_bytes()) == wanted, rel
        assert digest((ROOT / "engine_source" / rel).read_bytes()) == wanted, rel


def verify_sampling(prior_tasks, extension_tasks, metadata):
    seed = metadata["seed"]
    earlier_qa = set(benchmark.load_ids(ROOT / "old_qa_ids.txt"))
    earlier_src = set(benchmark.load_ids(ROOT / "old_source_ids.txt"))
    excluded_ids = earlier_qa | {t["task_id"] for t in prior_tasks}
    prior_sessions = {s for t in prior_tasks for s in t["session_ids"]}
    prior_sources = {s for t in prior_tasks for s in t["source_ids"] + t["context_source_ids"]}
    excluded_src = earlier_src | prior_sessions | prior_sources
    assert set(metadata["excluded_qa"]) == excluded_ids
    assert set(metadata["excluded_sources"]) == excluded_src
    assert not {t["task_id"] for t in extension_tasks} & excluded_ids
    assert not {s for t in extension_tasks for s in t["session_ids"]} & prior_sessions
    assert not {s for t in extension_tasks for s in t["context_source_ids"]} & excluded_src
    repeated, m = benchmark.build(ROOT / "benchmark_raw", seed, 60, 0, excluded_ids, excluded_src, metadata["max_chars"])
    assert repeated == extension_tasks and m["eligible"] == metadata["eligible"] == 215
    return m["eligible"]


def state_and_prompt_check(task, plan, seed):
    # Reconstruct the target body and identifier independently from frozen task data.
    target = {}
    for i, block in enumerate(task["history"]):
        body = canonical({"slot": f"{i:06d}", "value": block})
        ident = int.from_bytes(hashlib.blake2b(body.encode(), digest_size=8, person=b"SynMemV2").digest(), "big") or 1
        assert ident not in target
        target[ident] = body
    n = len(target)
    d = max(1, min(n - 1, math.floor(n * .3 + .5)))
    fault_seed = int(digest(f"{seed}|{task['task_id']}|erase".encode())[:16], 16)
    erased = set(random.Random(fault_seed).sample(sorted(target), d))
    slots = sorted(json.loads(target[k])["slot"] for k in erased)
    assert (plan["n_blocks"], plan["erased_blocks"], plan["erased_slots"]) == (n, d, slots)
    assert task["expected"] == plan["expected"]
    clean = task["history"]
    lossy = [json.loads(target[k])["value"] for k in sorted(target, key=lambda k: json.loads(target[k])["slot"]) if k not in erased]
    histories = {"clean": clean, "lossy": lossy, "no_memory": [], "synmem": clean}
    # A fresh native SQLite replay verifies the original engine's recorded recovery
    # flags and the exact raw candidate. Only timing is nondeterministic.
    replay = run.prepare_task(task, seed)
    for name, result in replay["memory"].items():
        before = {k: v for k, v in plan["memory"][name].items() if k != "ms"}
        after = {k: v for k, v in result.items() if k != "ms"}
        assert before == after, (task["task_id"], name)
    assert replay["prompt_ids"] == plan["prompt_ids"] and replay["prompts"] == plan["prompts"]
    if plan["memory"]["raw"]["exact"]:
        histories["raw"] = clean
    for arm, history in histories.items():
        msgs = [{"role": "system", "content": run.SYSTEM},
                {"role": "user", "content": canonical({"available_tools": task["tools"], "history": history, "request": task["query"]})}]
        ph = digest(canonical(msgs).encode())
        assert plan["prompt_ids"][arm] == ph and plan["prompts"][ph] == msgs
    for ph, msgs in plan["prompts"].items():
        assert digest(canonical(msgs).encode()) == ph


def audit_run(folder, tasks, cohort, replay_states):
    meta = read_json(folder / "run_metadata.json")
    assert meta["status"] == "COMPLETE" and meta["frozen"]["source_sha256"] == run.EXPECTED
    assert meta["frozen"]["mock"] is False
    assert meta["frozen"]["config"]["temperature"] == 0
    assert all(m["extra"] == {"reasoning_effort": "low"} for m in meta["frozen"]["config"]["models"])
    assert digest((folder / "plan.jsonl").read_bytes()) == meta["plan_sha256"]
    for rel, wanted in meta["frozen"]["harness_sha256"].items():
        assert digest((ROOT / rel).read_bytes()) == wanted, rel
    plan = {t["task_id"]: t for t in benchmark.lines(folder / "plan.jsonl")}
    assert set(plan) == {t["task_id"] for t in tasks}
    responses = list(benchmark.lines(folder / "responses.jsonl"))
    response_map = {r["request_key"]: r for r in responses}
    assert len(responses) == len(response_map) == meta["planned_unique_calls"] == meta["completed_unique_calls"]
    raw = read_csv(folder / "raw_scores.csv")
    raw_map = {(r["task_id"], r["model"], r["arm"]): r for r in raw}
    assert len(raw) == len(raw_map) == meta["planned_logical_rows"] == len(tasks)*2*5
    used = set()
    audited = []
    caps = collections.Counter()
    for task in tasks:
        tid = task["task_id"]
        p = plan[tid]
        assert all(p["memory"][a]["exact"] and p["memory"][a]["verified"] for a in ("synmem", "full", "indexed"))
        if replay_states:
            state_and_prompt_check(task, p, meta["frozen"]["seed"])
        for model in MODELS:
            for arm in ARMS:
                ph = p["prompt_ids"][arm]
                key = digest(canonical([tid, model, ph]).encode())
                res = response_map[key]
                assert (res["task_id"], res["model"], res["prompt_id"]) == (tid, model, ph)
                assert res["response"]["returned_model"] == model
                response = res["response"]
                cap = response.get("effective_max_completion_tokens", 1024)
                if cohort == "extension_60":
                    assert cap == (1024 if model == MODELS[0] else 1000)
                    assert "effective_max_completion_tokens" in response
                if key not in used:
                    caps[model, cap] += 1
                used.add(key)
                allowed = {x["name"] for x in json.loads(p["prompts"][ph][1]["content"])["available_tools"]}
                assert len(allowed) == 4 and p["expected"]["name"] in allowed
                outcome, name_correct, args_correct = independent_score(response["content"], response["finish_reason"], p["expected"], allowed)
                row = raw_map[tid, model, arm]
                assert row["request_key"] == key and row["prompt_id"] == ph
                assert row["outcome"] == outcome and (row["exact"] == "True") == (outcome == "exact")
                assert (row["tool_correct"] == "True") == name_correct and (row["args_exact"] == "True") == args_correct
                audited.append(dict(row, cohort=cohort, effective_max_completion_tokens=cap))
    assert used == set(response_map)
    return audited, plan, caps, len(responses)


def clustered_interval(values, seed=52121, draws=5000):
    # Resample whole source clusters within each cohort. Cross-cohort disjointness
    # is verified and cluster IDs were recomputed across the entire 100-task set.
    blocks = collections.defaultdict(lambda: collections.defaultdict(list))
    for cohort, cluster, diff in values:
        blocks[cohort][cluster].append(diff)
    groups = [[(sum(v), len(v)) for v in group.values()] for group in blocks.values()]
    rng = random.Random(seed)
    estimates = []
    for _ in range(draws):
        sample = [v for group in groups for v in rng.choices(group, k=len(group))]
        estimates.append(100 * sum(x[0] for x in sample) / sum(x[1] for x in sample))
    estimates.sort()
    return estimates[int(.025*draws)], estimates[int(.975*draws)]


def summaries(rows, clusters):
    accuracy = []
    paired = []
    for cohort in ("original_40", "extension_60", "combined_100"):
        selected = [r for r in rows if cohort == "combined_100" or r["cohort"] == cohort]
        for model in MODELS:
            for arm in ARMS:
                group = [r for r in selected if r["model"] == model and r["arm"] == arm]
                counts = collections.Counter(r["outcome"] for r in group)
                accuracy.append(dict(cohort=cohort, model=model, arm=arm, n=len(group), exact=counts["exact"],
                    accuracy_pct=100*counts["exact"]/len(group), abstain=counts["abstain"], invalid_json=counts["invalid_json"], truncated=counts["truncated"],
                    wrong_tool=counts["wrong_tool"], wrong_arguments=counts["wrong_arguments"], unknown_tool=counts["unknown_tool"]))
            by = collections.defaultdict(dict)
            for r in selected:
                if r["model"] == model:
                    by[r["task_id"]][r["arm"]] = r
            for other in ("lossy", "raw", "no_memory"):
                joint = collections.Counter()
                values = []
                for tid, arms in by.items():
                    a = arms["synmem"]["outcome"] == "exact"
                    b = arms[other]["outcome"] == "exact"
                    joint[a,b] += 1
                    values.append((arms["synmem"]["cohort"], clusters[tid], int(a)-int(b)))
                lo, hi = clustered_interval(values)
                paired.append(dict(cohort=cohort, model=model, comparison="synmem_minus_"+other, n=len(by),
                    both_correct=joint[True,True], synmem_only=joint[True,False], comparison_only=joint[False,True], both_wrong=joint[False,False],
                    delta_pp=100*(joint[True,False]-joint[False,True])/len(by), source_clusters=len({clusters[t] for t in by}),
                    cluster_bootstrap_lo=lo, cluster_bootstrap_hi=hi))
    return accuracy, paired


def figures(accuracy, paired):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cohorts = ("original_40", "extension_60", "combined_100")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    for ax, model in zip(axes, MODELS):
        for j, cohort in enumerate(cohorts):
            vals = [next(x for x in accuracy if x["model"]==model and x["cohort"]==cohort and x["arm"]==a)["accuracy_pct"] for a in ARMS]
            ax.bar([i+(j-1)*.25 for i in range(5)],vals,width=.24,label=cohort.replace("_"," "))
        ax.set_xticks(range(5), [a.replace("_"," ") for a in ARMS], rotation=25)
        ax.set_title(model)
        ax.set_ylim(0,100)
        ax.grid(axis="y",alpha=.2)
    axes[0].set_ylabel("Exact tool-call accuracy (%)")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    for ext in ("png","svg"):
        fig.savefig(OUT/f"combined_accuracy.{ext}",dpi=200)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5))
    rows=[r for r in paired if r["comparison"]=="synmem_minus_lossy"]
    for i,r in enumerate(rows):
        ax.hlines(i,r["cluster_bootstrap_lo"],r["cluster_bootstrap_hi"],color="#198754")
        ax.plot(r["delta_pp"],i,"o",color="#198754")
    ax.axvline(0,color="#64748b",linestyle="--")
    ax.set_yticks(range(len(rows)),[r["cohort"].replace("_"," ")+" | "+r["model"].split("/")[-1] for r in rows])
    ax.set_xlabel("SynMem minus lossy (percentage points)")
    ax.set_title("Descriptive source-cluster bootstrap intervals")
    ax.grid(axis="x",alpha=.2)
    fig.tight_layout()
    for ext in ("png","svg"):
        fig.savefig(OUT/f"combined_paired_effect.{ext}",dpi=200)
    plt.close(fig)


def main():
    verify_archives()
    data_dir=ROOT/"e05_dataset_reduced"
    prior_tasks=list(benchmark.lines(data_dir/"tasks.jsonl"))
    extension_tasks=list(benchmark.lines(OUT/"tasks.jsonl"))
    metadata=read_json(OUT/"dataset_metadata.json")
    assert digest((OUT/"tasks.jsonl").read_bytes())==metadata["tasks_sha256"]
    for f,want in metadata["source_hashes"].items():
        assert digest((ROOT/"benchmark_raw"/f).read_bytes())==want
    eligible=verify_sampling(prior_tasks,extension_tasks,metadata)
    old=[t for t in prior_tasks if t["split"]=="main"]
    assert len(old)==40 and len(extension_tasks)==60
    run.load_engine(ROOT.parents[1])
    original_rows, old_plan, old_caps, old_count=audit_run(PRIOR,old,"original_40",False)
    ext_rows, ext_plan, ext_caps, ext_count=audit_run(OUT,extension_tasks,"extension_60",True)
    all_tasks=[dict(t) for t in old+extension_tasks]
    benchmark.components(all_tasks)
    clusters={t["task_id"]:t["cluster"] for t in all_tasks}
    assert len(clusters)==100
    rows=original_rows+ext_rows
    for row in rows:
        row["combined_cluster"]=clusters[row["task_id"]]
    write_csv(OUT/"combined_raw_scores.csv",rows)
    accuracy,paired=summaries(rows,clusters)
    write_csv(OUT/"combined_model_summary.csv",accuracy)
    write_csv(OUT/"combined_paired_comparison.csv",paired)
    difficulty=[]
    difficulty_rows=rows+[dict(r,cohort="combined_100") for r in rows]
    for key in sorted({(r["cohort"],r["model"],r["level"],r["arm"]) for r in difficulty_rows}):
        group=[r for r in difficulty_rows if (r["cohort"],r["model"],r["level"],r["arm"])==key]
        n=len(group)
        correct=sum(r["outcome"]=="exact" for r in group)
        difficulty.append(dict(zip(("cohort","model","level","arm"),key),n=n,exact=correct,accuracy_pct=100*correct/n))
    write_csv(OUT/"combined_difficulty_summary.csv",difficulty)
    memory=[]
    for cohort,plan in (("original_40",old_plan),("extension_60",ext_plan),("combined_100",old_plan|ext_plan)):
        for arm in ("clean","lossy","raw","synmem","full","indexed","no_memory"):
            objects=[p["memory"][arm] for p in plan.values()]
            memory.append(dict(cohort=cohort,arm=arm,n=len(objects),exact=sum(x["exact"] for x in objects),fallback=sum(x.get("fallback",False) for x in objects)))
    write_csv(OUT/"combined_memory_summary.csv",memory)
    figures(accuracy,paired)
    audit=[
        f"Eligible extension candidates: {eligible}; selected 60 in original hash order.",
        f"Original 40: {old_count} actual responses, {len(original_rows)} logical scores. Extension 60: {ext_count} actual responses, {len(ext_rows)} logical scores.",
        f"Combined: {len(clusters)} distinct tasks, {len(set(clusters.values()))} source clusters, {len(rows)} logical scores.",
        f"Prior effective ceiling counts: {dict(old_caps)}. Extension effective ceiling counts: {dict(ext_caps)}.",
        "Prior archived artifact hashes, source hashes, sample exclusions, deterministic selection, fresh native memory replay, fault masks, prompt hashes, response identities, model IDs, completion ceilings, and independently recomputed scores verified.",
    ]
    (OUT/"independent_audit_report.txt").write_text("\n".join(audit)+"\n",encoding="utf8")
    print("\n".join(audit))
    report=["# E05 extension and combined descriptive analysis","",
        "The extension is reported separately from the original 40-task main run. The eight pilot tasks remain excluded. All 100 tasks are distinct. Previous and extension sessions and included source IDs are disjoint across cohorts. Connected source clusters were recomputed across the combined sample, and the combined bootstrap resamples clusters within cohorts.","",
        "| Cohort | Model | Lossy accuracy | SynMem accuracy | Paired difference (pp) | Descriptive 95% cluster interval |",
        "|---|---|---:|---:|---:|---:|"]
    for r in paired:
        if r["comparison"]!="synmem_minus_lossy":continue
        s=next(a for a in accuracy if a["cohort"]==r["cohort"] and a["model"]==r["model"] and a["arm"]=="synmem")
        l=next(a for a in accuracy if a["cohort"]==r["cohort"] and a["model"]==r["model"] and a["arm"]=="lossy")
        report.append(f"| {r['cohort']} | {r['model']} | {l['exact']}/{l['n']} ({l['accuracy_pct']:.2f}%) | {s['exact']}/{s['n']} ({s['accuracy_pct']:.2f}%) | {r['delta_pp']:+.2f} | [{r['cluster_bootstrap_lo']:.2f}, {r['cluster_bootstrap_hi']:.2f}] |")
    report += ["","The original Qwen run used a 1,024-token completion ceiling for 113 requests and a 1,000-token ceiling for seven requests. The extension used 1,000 tokens for all 180 Qwen requests. GPT-OSS used 1,024 throughout. This ceiling difference and the deterministic eligibility restrictions limit direct cohort comparability. No repeated identical prompt is counted as an independent model response. No significance claim is made. The combined analysis is descriptive. The exact tool-call score concerns proposed calls with four label-assisted candidate tool schemas and source-conditioned history. No actual tools were executed.","",
        "See combined_model_summary.csv for all five arms, combined_paired_comparison.csv for complete paired counts, and combined_memory_summary.csv and combined_difficulty_summary.csv for recovery and difficulty strata. The archived 40-task results are preserved unchanged."]
    (OUT/"combined_analysis.md").write_text("\n".join(report)+"\n",encoding="utf8")
    findings=report+["","## Memory recovery and evidence boundaries",""]
    for cohort in ("extension_60","combined_100"):
        raw=next(r for r in memory if r["cohort"]==cohort and r["arm"]=="raw")
        synmem=next(r for r in memory if r["cohort"]==cohort and r["arm"]=="synmem")
        findings.append(f"- {cohort}: SynMem exact recovery {synmem['exact']}/{synmem['n']}, fallback {synmem['fallback']}; raw exact recovery {raw['exact']}/{raw['n']}, fallback {raw['fallback']}.")
    findings.append("Identical recovered and clean prompts share responses. If raw recovery restores the same histories, the downstream comparison cannot isolate an additional benefit from verified gating. The earlier integrity experiments provide evidence about incorrect-release prevention under different fault conditions.")
    (OUT/"updated_findings.md").write_text("\n".join(findings)+"\n",encoding="utf8")

if __name__=="__main__":
    main()

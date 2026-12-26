"""Recompute E9-Agent prompt, tool outcome and checkpoint checks from stored rows."""
import collections
import csv
import hashlib
import json
from pathlib import Path
import random
import re
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from agent import SYSTEM, TOOLS
from workload import request


def main():
    out = Path(__file__).resolve().parent
    meta = json.loads((out / "metadata.json").read_text())
    identity = meta["identity"]
    raw = [json.loads(s) for s in (out / "trials.jsonl").read_text().splitlines()]
    assert len(raw) == meta["completed"]
    scenarios = {s["id"]: s for s in identity["scenarios"]}
    plan = []
    for s in scenarios.values():
        faults = random.Random(s["seed"]).sample(identity["faults"], len(identity["faults"]))
        for fault in faults:
            methods = identity["methods"].copy()
            random.Random(f"{s['seed']}:{fault}").shuffle(methods)
            plan.extend((s["id"], fault, method, j) for j, method in enumerate(methods))
    assert len(plan) == identity["planned_rows"] == 480
    if meta["status"] == "COMPLETE":
        assert len(raw) == len(plan)
    assert [(r["scenario"], r["fault"], r["method"], r["order"]) for r in raw] == plan[:len(raw)]

    manifest = (root / "SHA256SUMS").read_text().splitlines()
    for line in manifest:
        sha, filename = line.split("  ", 1)
        assert hashlib.sha256((root / filename).read_bytes()).hexdigest() == sha
    for filename, sha in identity["source"].items():
        assert hashlib.sha256((root / filename).read_bytes()).hexdigest() == sha
    assert hashlib.sha256((root / "bin/synmembridge.exe").read_bytes()).hexdigest() == identity["build"]["executable_sha256"]
    assert identity["build"]["upstream_tests"] == identity["build"]["bridge_selftest"] == "PASS"

    response_ids = set()
    by_method = collections.defaultdict(collections.Counter)
    for r in raw:
        s = scenarios[r["scenario"]]
        expected = [s["tool"], s["item"], s["new"]]
        assert r["expected"] == expected
        assert r["rounds"] == len(r["ops"])
        assert r["recovery_bytes"] == sum(op["bytes"] for op in r["ops"])
        blocked = r["fault"] == "blocked_stale" and r["method"] != "unchecked"
        if blocked:
            assert r["memory_refused"]
        actions = []
        error = None
        if r["released"]:
            assert r["method"] == "unchecked" or r["target_hash"] == r["release_hash"]
            trace = r["trace"]
            provider = trace["provider"]
            assert provider["model"] == identity["model"]
            response_id = provider["response_id"]
            assert response_id and response_id not in response_ids
            response_ids.add(response_id)
            # Check exact instruction and request text plus semantic equality of evidence.
            # JSONL key sorting can change the order of object fields in the archived copy.
            system_prompt, user_prompt = trace["prompt"]
            assert system_prompt == {"role": "system", "content": SYSTEM}
            assert user_prompt["role"] == "user"
            task, evidence = user_prompt["content"].split("\nRetrieved evidence:\n", 1)
            assert task == request(s) and json.loads(evidence) == r["retrieved"]
            calls = trace["message"].get("tool_calls") or []
            if provider["finish_reason"] == "length":
                error = "truncated"
            elif not calls:
                error = "model_no_call"
            elif len(calls) > 1:
                error = "multiple_tool_calls"
            else:
                call = calls[0].get("function", {})
                tool = call.get("name")
                try:
                    args = json.loads(call.get("arguments", ""))
                except (TypeError, ValueError):
                    args = None
                if tool not in TOOLS or type(args) is not dict or args.keys() != {"item", "destination"}:
                    error = "invalid tool or schema"
                elif not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9-]{1,64}", v) for v in args.values()):
                    error = "invalid argument format"
                else:
                    actions = [[tool, args["item"], args["destination"]]]
                    assert r["tool_result"] == {"executed": True, "tool": tool, **args}
        else:
            assert r["trace"] == {} and r["release_hash"] is None
            error = "memory_refused"
        if error:
            assert r["tool_result"] == {"executed": False, "error": error}
        assert r["actions"] == actions
        assert r["task_success"] == (actions == [expected])
        assert r["wrong_action"] == (bool(actions) and actions != [expected])
        assert r["model_no_call"] == (error == "model_no_call")
        assert r["invalid_or_truncated"] == (r["released"] and error not in (None, "model_no_call"))
        by_method[r["method"]].update({
            "n": 1, "success": int(actions == [expected]),
            "wrong_actions": int(bool(actions) and actions != [expected]),
            "memory_refusals": int(error == "memory_refused"),
        })

    with (out / "overall.csv").open(newline="") as file:
        aggregate = {r["method"]: r for r in csv.DictReader(file)}
    assert set(aggregate) == set(by_method)
    for method, counts in by_method.items():
        assert all(int(aggregate[method][k]) == value for k, value in counts.items())

    audit = {
        "status": "PASS",
        "run_status": meta["status"],
        "verified_trials": len(raw),
        "stored_provider_responses": len(response_ids),
        "source_manifest_entries": len(manifest),
        "checks": ["checkpoint prefix and order", "source and codec hashes",
                   "prompt parity and provider model", "tool receipt and action scoring",
                   "checked state integrity", "aggregate outcome counts", "frame accounting"],
        "by_method": by_method,
    }
    (out / "independent_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()


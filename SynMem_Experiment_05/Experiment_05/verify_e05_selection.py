"""Rebuild the original reduced and extension sample without model calls."""
import argparse
import json
from pathlib import Path

from prepare_benchmark import build, lines, load_ids, sha, write_jsonl

ROOT = Path(__file__).resolve().parent


def verify(output=None):
    raw = ROOT / "benchmark_raw"
    prior = ROOT / "e05_dataset_reduced"
    ext = ROOT / "e05_extension_60_dataset"
    prior_meta = json.loads((prior / "dataset_metadata.json").read_text(encoding="utf8"))
    ext_meta = json.loads((ext / "dataset_metadata.json").read_text(encoding="utf8"))
    for name, expected in prior_meta["source_hashes"].items():
        assert sha((raw / name).read_bytes()) == expected, name
    qa_exclusions = load_ids(ROOT / "old_qa_ids.txt")
    source_exclusions = load_ids(ROOT / "old_source_ids.txt")
    original, meta = build(raw, prior_meta["seed"], 40, 8, qa_exclusions, source_exclusions, prior_meta["max_chars"])
    assert original == list(lines(prior / "tasks.jsonl"))
    assert sha((prior / "tasks.jsonl").read_bytes()) == prior_meta["tasks_sha256"]
    for key in ("eligible", "rejected", "main_available_disjoint", "source_hashes", "max_chars"):
        assert meta[key] == prior_meta[key], key
    past_ids = {t["task_id"] for t in original}
    past_sessions = {s for t in original for s in t["session_ids"]}
    past_sources = {s for t in original for s in t["source_ids"] + t["context_source_ids"]}
    excluded_ids = qa_exclusions | past_ids
    excluded_sources = source_exclusions | past_sessions | past_sources
    assert set(ext_meta["excluded_qa"]) == excluded_ids
    assert set(ext_meta["excluded_sources"]) == excluded_sources
    extension, check = build(raw, prior_meta["seed"], 60, 0, excluded_ids, excluded_sources, prior_meta["max_chars"])
    assert extension == list(lines(ext / "tasks.jsonl"))
    assert check["eligible"] == ext_meta["eligible"] == 215
    assert sha((ext / "tasks.jsonl").read_bytes()) == ext_meta["tasks_sha256"]
    assert not {t["task_id"] for t in extension} & excluded_ids
    assert not {s for t in extension for s in t["session_ids"]} & past_sessions
    assert not {s for t in extension for s in t["context_source_ids"]} & excluded_sources
    print("Verified original eight pilot and 40 main tasks, 215 eligible extension candidates and 60 archived extension tasks.")
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
        write_jsonl(output / "tasks.jsonl", extension)
        assert sha((output / "tasks.jsonl").read_bytes()) == ext_meta["tasks_sha256"]
        # Retain the recorded benchmark revision and source provenance rather than
        # assigning the enclosing artifact repository's publication commit to data.
        (output / "dataset_metadata.json").write_bytes((ext / "dataset_metadata.json").read_bytes())
        print("Wrote verified extension dataset:", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-extension", type=Path)
    args = parser.parse_args()
    verify(args.write_extension)

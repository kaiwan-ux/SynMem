import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from experiment import METHODS
from adapters.project import PROVENANCE

for name in sys.argv[1:]:
    folder = Path(name)
    metadata = json.loads((folder / "run_metadata.json").read_text())
    assert metadata["adapter_info"] == PROVENANCE
    cfg = metadata["config"]
    cases = defaultdict(list)
    totals = defaultdict(Counter)
    wrong = Counter()
    with (folder / "raw_trials.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            method, outcome = row["method"], row["outcome"]
            cases[tuple(row[k] for k in ("suite","seed","cycle","fault","requested","authority_available"))].append(method)
            assert not row["error"] and outcome != "execution_error"
            if row["authority_available"] == "False":
                assert int(row["returned_bytes"]) == 0
            if outcome == "incorrect_release":
                wrong[method,row["authority_available"],row["path"]] += 1
            totals[method][outcome] += 1
    expected = cfg["seeds"] * len(cfg["availability"]) * (1 + (len(cfg["faults"])-1)*len(cfg["counts"])) + cfg["cycles"]*cfg["trajectory_seeds"]
    assert len(cases) == expected and all(sorted(v)==sorted(METHODS) for v in cases.values())
    print(name, expected, "matched cases", dict(wrong))
    for method in METHODS:
        print(method, dict(totals[method]))

"""Verify archived SynMem evidence; optionally rerun all offline checks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest():
    entries = json.loads((ROOT / "ARTIFACT_SHA256.json").read_text(encoding="utf8"))
    for rel, expected in entries.items():
        file = ROOT / rel
        assert file.is_file(), f"Missing {rel}"
        assert sha(file) == expected, f"Hash mismatch {rel}"
    engine = json.loads((ROOT / "SOURCE_SHA256.json").read_text(encoding="utf8"))
    for rel, expected in engine.items():
        assert sha(ROOT / rel) == expected, rel
        for i in (4, 5, 6):
            bundled = ROOT / f"SynMem_Experiment_{i:02}" / f"Experiment_{i:02}" / "engine_source" / rel
            assert sha(bundled) == expected, bundled
    print(f"Verified {len(entries)} artifact hashes and original/bundled engine identities.", flush=True)


def python(i, *args):
    directory = ROOT / f"SynMem_Experiment_{i:02}" / f"Experiment_{i:02}"
    print(f"E{i:02} | {' '.join(args[:2])}", flush=True)
    subprocess.run([sys.executable, *args], cwd=directory, check=True,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))


def deep():
    for i in range(1, 7):
        python(i, "-m", "unittest", "discover", "-s", "tests", "-v")
    python(1, "audit_results.py", "e01_pilot", "e01_main")
    python(2, "audit_e02.py", "e02_pilot_valid", "e02_main")
    python(3, "audit_e03.py", "e03_loopback_pilot", "e03_loopback_main", "e03_loopback_large")
    python(3, "audit_lan_pilot.py", "e03_lan_pilot", "e03_lan_validation")
    python(4, "-c", """
import json
from pathlib import Path
from analyze import audit, read
for name in ('e04_pilot','e04_main'):
    p=Path(name)
    meta=json.loads((p/'run_metadata.json').read_text())
    rows=read(p/'raw_trials.csv')
    conflicts=read(p/'writer_conflicts.csv')
    assert audit(p,meta,rows,conflicts)==len(rows)
    assert all(x['pass_check']=='True' for x in conflicts)
    print(name,len(rows),'reader rows and',len(conflicts),'writer contests verified')
""")
    python(5, "verify_e05_selection.py")
    python(5, "-c", """
import audit_and_combine_extension as a
from prepare_benchmark import lines
a.verify_archives()
old=list(lines(a.ROOT/'e05_dataset_reduced/tasks.jsonl'))
ext=list(lines(a.OUT/'tasks.jsonl'))
a.verify_sampling(old,ext,a.read_json(a.OUT/'dataset_metadata.json'))
a.run.load_engine(a.ROOT.parents[1])
for folder,tasks,cohort in ((a.ROOT/'e05_pilot_reduced_v2',[t for t in old if t['split']=='pilot'],'pilot'),(a.PRIOR,[t for t in old if t['split']=='main'],'original_40'),(a.OUT,ext,'extension_60')):
    rows,plan,caps,n=a.audit_run(folder,tasks,cohort,True)
    print(cohort,len(rows),'logical scores,',n,'actual responses, caps',dict(caps))
""")
    python(6, "-c", """
import shutil
import tempfile
from pathlib import Path
from audit import audit
from audit_summaries import check
for name in ('smoke','pilot','main','large'):
    p=Path('results')/name
    print(check(p))
    with tempfile.TemporaryDirectory() as temp:
        copied=Path(temp)
        for file in ('run_metadata.json','raw_trials.jsonl','execution_errors.jsonl'):
            if (p/file).is_file():shutil.copy2(p/file,copied/file)
        audit(copied)
""")
    for folder, audit_file, count in (
        ("SynMem_Experiment_10_Integrity_Scope", "full_e10/validation.json", 768),
        ("SynMem_Experiment_11_Snapshot_Reuse", "full_e11/audit.json", 3250),
    ):
        report = json.loads((ROOT / folder / audit_file).read_text(encoding="utf8"))
        assert report.get("observed_runs", report.get("trials")) == count
        assert report.get("status") == "complete" or report.get("passed") is True
    verify_manifest()
    print("All offline experiment checks passed. Archived bytes are unchanged.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--deep", action="store_true")
    args = parser.parse_args()
    verify_manifest()
    if args.deep:
        deep()

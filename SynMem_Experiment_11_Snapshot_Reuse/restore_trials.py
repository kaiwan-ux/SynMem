"""Restore the exact archived E11 trial log for analysis."""
import gzip
import hashlib
from pathlib import Path
import shutil

folder = Path(__file__).resolve().parent / "full_e11"
target = folder / "trials.jsonl"
expected = (folder / "trials.sha256").read_text().split()[0]

def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

if target.exists():
    assert checksum(target) == expected, "Existing trial log differs"
else:
    with gzip.open(folder / "trials.jsonl.gz", "rb") as source, target.open("xb") as output:
        shutil.copyfileobj(source, output)
    assert checksum(target) == expected, "Restored trial log differs"
print("E11 trial log verified")

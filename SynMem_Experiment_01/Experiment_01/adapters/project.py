"""Run the original DurableStore recovery against the experiment's snapshot."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "synmem_experiments"))
from v2.engine import DurableStore, WideIBLT

DEMO_ONLY = False
PROVENANCE = {
    "git_commit": "unavailable in workspace",
    "implementation": "SynMem v2 DurableStore.recover with instrumented snapshot reads",
    "baseline_mapping": "raw, raw + scan on decode failure, verified without scan, scan, indexed, verified",
    "sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in [Path(__file__).resolve(), ROOT/"synmem_experiments/v2/engine.py",
                         ROOT/"synmem_experiments/prototype.py",
                         ROOT/"synmem_paper/evidence/implementation/syndrome.py"]}
}

class BlockedRead(Exception):
    pass


class Snapshot:
    def __init__(self, authority, method):
        self.authority = authority
        self.method = method
        self.scan = False
        self.index = False
        self.lookup = False

    def execute(self, query, args=()):
        a = self.authority
        if query == "SELECT epoch,side,cert FROM meta WHERE id=1":
            return self
        if query == "SELECT slot,key,body FROM ledger ORDER BY seq":
            if self.method == "verified_sparse":
                raise BlockedRead
            self.scan = True
            kind = "scan"
        elif query == "SELECT key,body FROM current":
            self.index = True
            kind = "index"
        elif query == "SELECT body FROM ledger WHERE key=? LIMIT 1":
            self.lookup = True
            kind = "lookup"
        else:
            raise ValueError(query)
        if not a.available:
            if kind == "lookup":
                return []
            raise BlockedRead
        if kind == "lookup":
            key = int(args[0])
            if key not in a._state:
                return []
            return [(a.fetch([key])[key].decode(),)]
        rows = [(str(k), b.decode()) for k, b in a.full().items()]
        if kind == "index":
            return rows
        return [(json.loads(b)["slot"], k, b) for k, b in rows]

    def fetchone(self):
        a = self.authority
        # Protected metadata is prepared from the fixture even during outages.
        side = WideIBLT.from_keys(a._state, 58, 3, 91027).serialize()
        return a.epoch, side, bytes.fromhex(a.certificate)


def recover(method, observed, authority):
    mode = dict(raw_sparse="raw", raw_resync="raw", verified_sparse="verified",
                verified_full="scan", verified_index="indexed", synmem="verified")[method]
    store = DurableStore.__new__(DurableStore)
    db = store.db = Snapshot(authority, method)
    carried = {k: b.decode() for k, b in observed.items()}
    try:
        candidate, stats = store.recover(carried, mode)
        if method == "raw_resync" and not stats["decode_success"]:
            candidate, stats = store.recover({}, "scan")
        released = {k: b.encode() for k, b in candidate.items()}
        if db.scan:
            path = "full"
        elif db.index:
            path = "index"
        elif mode == "raw" and not stats["decode_success"]:
            path = "raw_undecoded"
        elif db.lookup or candidate != carried:
            path = "sparse"
        else:
            path = "direct"
    except BlockedRead:
        released, path = None, "refused"
    return dict(released=released, path=path, fallback_attempted=db.scan)

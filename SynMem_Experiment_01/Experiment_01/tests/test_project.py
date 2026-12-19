import json
import unittest
from experiment import Authority, inject, make_state
from adapters.project import DurableStore, recover


class TestProject(unittest.TestCase):
    def test_native_sqlite_parity(self):
        target = make_state(160)
        store = DurableStore(":memory:")
        self.addCleanup(store.close)
        records = [json.loads(b) for b in target.values()]
        store.update("init", {r["slot"]: r["value"] for r in records})
        for fault, count in [("clean", 0), ("delete", 2), ("body", 4),
                             ("extra", 4), ("stale", 8), ("mixed", 128)]:
            obs = inject(target, target, fault, count, 17)
            for method, mode in [("synmem", "verified"), ("raw_sparse", "raw"),
                                 ("verified_full", "scan"), ("verified_index", "indexed")]:
                with self.subTest(fault=fault, method=method):
                    expected, stats = store.recover({k:b.decode() for k,b in obs.items()}, mode)
                    got = recover(method, obs, Authority(target, 1, True))
                    self.assertEqual(got["released"], {k:b.encode() for k,b in expected.items()})
                    self.assertEqual(got["fallback_attempted"], stats["fallback"])

    def test_policies(self):
        target = make_state(160)
        for n in (1, 128):
            obs = inject(target, target, "delete", n, 1)
            for available in (True, False):
                a = Authority(target, 1, available)
                raw = recover("raw_resync", obs, a)
                self.assertEqual(raw["fallback_attempted"], n == 128)
                self.assertEqual(raw["released"], target if available else (obs if n == 1 else None))
                sparse = recover("verified_sparse", obs, a)
                self.assertFalse(sparse["fallback_attempted"])
                self.assertEqual(sparse["released"], target if available and n == 1 else None)
                if not available:
                    self.assertEqual(a.bytes, 0)

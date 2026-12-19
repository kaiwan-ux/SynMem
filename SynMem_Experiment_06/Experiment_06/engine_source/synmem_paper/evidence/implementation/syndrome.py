from __future__ import annotations

import hashlib
import math
import struct
import time
from dataclasses import dataclass
from typing import Iterable


@dataclass
class Cell:
    count: int = 0
    key_xor: int = 0
    hash_xor: int = 0


class IBLT:
    """Small, deterministic IBLT used as SynMem's continuity syndrome.

    The table stores only 64-bit semantic atom identities, not natural-language content.
    Subtracting the observed-state table from the protected target-state table exposes a
    sparse set difference. Peeling returns exact missing/extra keys when the difference is
    below capacity. Failure is explicit; the decoder never guesses.
    """

    MAGIC = b"SYN4"

    def __init__(self, cells: int, hash_functions: int = 3, seed: int = 91027):
        if cells < 3:
            raise ValueError("IBLT needs at least 3 cells")
        self.m = int(cells)
        self.k = int(hash_functions)
        self.seed = int(seed) & ((1 << 64) - 1)
        self.cells = [Cell() for _ in range(self.m)]

    @staticmethod
    def checksum32(key: int) -> int:
        return int.from_bytes(hashlib.blake2s(key.to_bytes(8, "big"), digest_size=4, person=b"SYN4").digest(), "big")

    def _indices(self, key: int) -> list[int]:
        out: list[int] = []
        ctr = 0
        while len(out) < self.k:
            raw = self.seed.to_bytes(8, "big") + key.to_bytes(8, "big") + ctr.to_bytes(2, "big")
            idx = int.from_bytes(hashlib.blake2b(raw, digest_size=8, person=b"SynMemV4").digest(), "big") % self.m
            if idx not in out:
                out.append(idx)
            ctr += 1
        return out

    def add(self, key: int, delta: int = 1) -> None:
        key &= (1 << 64) - 1
        if key == 0:
            raise ValueError("zero key is reserved")
        csum = self.checksum32(key)
        for idx in self._indices(key):
            c = self.cells[idx]
            c.count += int(delta)
            c.key_xor ^= key
            c.hash_xor ^= csum

    def insert_many(self, keys: Iterable[int]) -> None:
        for key in keys:
            self.add(int(key), +1)

    def delete_many(self, keys: Iterable[int]) -> None:
        for key in keys:
            self.add(int(key), -1)

    def subtract(self, other: "IBLT") -> "IBLT":
        if (self.m, self.k, self.seed) != (other.m, other.k, other.seed):
            raise ValueError("incompatible IBLTs")
        out = IBLT(self.m, self.k, self.seed)
        for i, (a, b) in enumerate(zip(self.cells, other.cells)):
            out.cells[i] = Cell(
                count=a.count - b.count,
                key_xor=a.key_xor ^ b.key_xor,
                hash_xor=a.hash_xor ^ b.hash_xor,
            )
        return out

    @classmethod
    def from_keys(cls, keys: Iterable[int], cells: int, hash_functions: int = 3, seed: int = 91027) -> "IBLT":
        t = cls(cells=cells, hash_functions=hash_functions, seed=seed)
        t.insert_many(keys)
        return t

    def _is_pure(self, c: Cell) -> bool:
        return abs(c.count) == 1 and c.key_xor != 0 and c.hash_xor == self.checksum32(c.key_xor)

    def list_entries(self) -> dict:
        work = IBLT(self.m, self.k, self.seed)
        work.cells = [Cell(c.count, c.key_xor, c.hash_xor) for c in self.cells]
        missing: list[int] = []
        extra: list[int] = []
        queue = [i for i, c in enumerate(work.cells) if work._is_pure(c)]
        seen_steps = 0
        max_steps = max(100, self.m * 20)

        while queue and seen_steps < max_steps:
            idx = queue.pop()
            c = work.cells[idx]
            if not work._is_pure(c):
                continue
            key = c.key_xor
            sign = 1 if c.count == 1 else -1
            if sign == 1:
                missing.append(key)  # present in protected target, absent from observed
            else:
                extra.append(key)    # present in observed, absent from protected target
            # Remove this pure key from all cells in which it participates.
            csum = work.checksum32(key)
            for j in work._indices(key):
                cc = work.cells[j]
                cc.count -= sign
                cc.key_xor ^= key
                cc.hash_xor ^= csum
                if work._is_pure(cc):
                    queue.append(j)
            seen_steps += 1

        success = all(c.count == 0 and c.key_xor == 0 and c.hash_xor == 0 for c in work.cells)
        return {
            "success": success,
            "missing": sorted(set(missing)),
            "extra": sorted(set(extra)),
            "residual_nonzero_cells": sum(1 for c in work.cells if c.count != 0 or c.key_xor != 0 or c.hash_xor != 0),
            "peel_steps": seen_steps,
        }

    def serialize(self) -> bytes:
        # 16-byte header + 14 bytes/cell: int16 count, uint64 key_xor, uint32 hash_xor.
        if any(c.count < -32768 or c.count > 32767 for c in self.cells):
            raise OverflowError("cell count exceeds int16 serialization range")
        header = struct.pack(">4sHBBQ", self.MAGIC, self.m, self.k, 1, self.seed)
        body = b"".join(struct.pack(">hQI", c.count, c.key_xor, c.hash_xor) for c in self.cells)
        return header + body

    @classmethod
    def deserialize(cls, data: bytes) -> "IBLT":
        if len(data) < 16:
            raise ValueError("short IBLT")
        magic, m, k, version, seed = struct.unpack(">4sHBBQ", data[:16])
        if magic != cls.MAGIC or version != 1:
            raise ValueError("bad IBLT header")
        expected = 16 + m * 14
        if len(data) != expected:
            raise ValueError(f"bad IBLT length: {len(data)} != {expected}")
        out = cls(m, k, seed)
        off = 16
        for i in range(m):
            count, key_xor, hash_xor = struct.unpack(">hQI", data[off:off+14])
            out.cells[i] = Cell(count, key_xor, hash_xor)
            off += 14
        return out


def iblt_cells_for_capacity(capacity: int, multiplier: float = 3.0) -> int:
    return max(3, int(math.ceil(float(capacity) * float(multiplier))))


def build_synmem_sidecar(keys: Iterable[int], cfg: dict) -> tuple[IBLT, bytes]:
    scfg = cfg["synmem"]
    cells = iblt_cells_for_capacity(int(scfg["difference_capacity"]), float(scfg["iblt_cell_multiplier"]))
    t = IBLT.from_keys(keys, cells=cells, hash_functions=int(scfg["hash_functions"]), seed=int(scfg["seed"]))
    return t, t.serialize()


def reconcile(target_sidecar: bytes, observed_keys: Iterable[int]) -> dict:
    protected = IBLT.deserialize(target_sidecar)
    observed = IBLT.from_keys(observed_keys, cells=protected.m, hash_functions=protected.k, seed=protected.seed)
    start = time.perf_counter()
    diff = protected.subtract(observed).list_entries()
    diff["decode_ms"] = (time.perf_counter() - start) * 1000
    return diff

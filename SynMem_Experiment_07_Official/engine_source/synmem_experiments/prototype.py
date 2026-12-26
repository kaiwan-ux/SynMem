"""Persistent, single-writer experimental ID-state integrity wrapper."""
import hashlib
import sqlite3
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'synmem_paper' / 'evidence'
sys.path.insert(0, str(SOURCE))
from implementation.syndrome import IBLT, reconcile


def digest(keys):
    return hashlib.sha256(b''.join(k.to_bytes(8, 'big') for k in sorted(keys))).digest()


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS ledger(seq INTEGER PRIMARY KEY, slot INTEGER, key TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS current(slot INTEGER PRIMARY KEY, key TEXT);
        CREATE TABLE IF NOT EXISTS metadata(id INTEGER PRIMARY KEY CHECK(id=1), side BLOB, digest BLOB);
        """)

    def update(self, changes):
        """Commit ledger, current index and incrementally updated IBLT atomically."""
        with self.db:
            row = self.db.execute('SELECT side FROM metadata WHERE id=1').fetchone()
            table = IBLT.deserialize(row[0]) if row else IBLT(58)
            for slot, key in changes:
                old = self.db.execute('SELECT key FROM current WHERE slot=?', (slot,)).fetchone()
                if old:
                    table.add(int(old[0]), -1)
                table.add(key)
                self.db.execute('INSERT INTO ledger(slot,key) VALUES (?,?)', (slot, str(key)))
                self.db.execute('INSERT OR REPLACE INTO current VALUES (?,?)', (slot, str(key)))
            keys = {int(r[0]) for r in self.db.execute('SELECT key FROM current')}
            self.db.execute('INSERT OR REPLACE INTO metadata VALUES (1,?,?)',
                            (table.serialize(), digest(keys)))

    def recover(self, observed, mode='verified'):
        if mode not in ('raw', 'verified', 'scan'):
            raise ValueError(mode)
        side, expected = self.db.execute('SELECT side,digest FROM metadata WHERE id=1').fetchone()
        queries, rows, fallback = 1, 1, False
        candidate = set(observed)
        decoded = False
        if mode != 'scan':
            result = reconcile(side, observed)
            decoded = result['success']
            if decoded:
                candidate -= set(result['extra'])
                for key in result['missing']:
                    row = self.db.execute('SELECT key FROM ledger WHERE key=?', (str(key),)).fetchone()
                    queries += 1
                    rows += int(row is not None)
                    if row is None:
                        decoded = False
                        break
                    candidate.add(int(row[0]))
            if not decoded:
                candidate = set(observed)
        verified = digest(candidate) == expected
        if mode != 'raw' and not verified:
            fallback = True
            latest = {}
            for slot, key in self.db.execute('SELECT slot,key FROM ledger ORDER BY seq'):
                rows += 1
                latest[slot] = int(key)
            queries += 1
            candidate = set(latest.values())
            verified = digest(candidate) == expected
            if not verified:
                raise RuntimeError('Authoritative ledger does not match protected certificate')
        return candidate, dict(sql_queries=queries, rows_returned=rows, fallback=fallback,
                               verified=verified, decoded=decoded)

    def close(self):
        self.db.close()


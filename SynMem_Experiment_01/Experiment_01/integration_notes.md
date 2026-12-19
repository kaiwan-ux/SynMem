# Experiment 01 integration review

The runs use the local synmem_experiments/v2/engine.py DurableStore.recover and WideIBLT (58 cells), prototype.py and the paper evidence syndrome.py. No Git commit was available. Each run records SHA-256 file identities, OS, CPU and Python in run_metadata.json. SQLite 3.45.3 was used for parity tests. RAM and storage were not measured.

## Recovery policies

- raw_sparse uses raw mode, including its return of the filtered cache when decoding fails or a missing record cannot be fetched.
- raw_resync uses raw mode followed by scan from empty on decode failure only. A successful peel followed by unavailable payloads does not trigger resync. The scan itself uses the original verified scan. This is an added comparison policy.
- verified_sparse uses verified mode with ledger replay blocked. A required replay becomes a refusal.
- verified_full uses scan mode, retaining a valid local state when possible.
- verified_index uses indexed mode and always requests the current index.
- synmem uses verified mode unchanged, including ledger fallback on digest mismatch.

## Measurement boundaries

Snapshot implements the SQL reads over the supplied authority fixture. Metadata preparation reads target IDs to rebuild the protected sketch inside the timed call even during outages. Epoch and certificate come from the fixture. The engine checks record identities and digest. It does not independently authenticate the epoch. The ledger contains only the latest snapshot. SQLite persistence, historical replay cost and network behavior are outside these runs.

Only bodies returned via fetch are counted. Sketch construction, IDs, SQL metadata and framing are excluded from bytes. Lookup outages return no row. Index and ledger outages raise a specific blocked-read signal converted to refusal. Other exceptions propagate to the harness. A sparse path indicates an attempted repair and may include a failed raw lookup. Direct means no lookup and no candidate change. Full indicates ledger replay. Index reads are separate from fallback.

## Pilot review

Seven tests passed, including 24 native in-memory SQLite comparisons across six fault types and four native modes. Maps and fallback flags matched. Added policy checks covered single and 128-record deletions with and without authority. Pilot had 1,356 rows and no execution errors. All 154 wrong releases were raw. There were 94 failed decodes in raw_sparse and 30 unavailable sparse lookups per raw method. Verified methods released no incorrect maps. This local review supports running the descriptive main configuration. Independent provenance and measurement validation remain outstanding. Trajectory cycles are correlated within seed.

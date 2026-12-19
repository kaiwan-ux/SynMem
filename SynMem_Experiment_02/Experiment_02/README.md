# SynMem Experiment 02 — Scalability and Recovery Efficiency

**Status:** Native-engine evaluation package based on the E01 project's verified API and reported source hashes. The original engine was not included in the uploaded E01 review archive, so the real-engine pilot must be run locally. No substitute recovery algorithm is offered as SynMem evidence. Test fixtures are for checks only.

## Research objective

Establish when verified sparse recovery is advantageous relative to exact local alternatives, with correctness enforced and CPU/data-volume tradeoffs shown separately. E01 found that raw resynchronization and SynMem both recovered exact states when the authority was available, while the gate prevented unsafe release when payload access was blocked. E02 intentionally focuses on exact alternatives with an available, stable authority. Outages remain E01; real network traffic is E03; concurrent writes are E04.

## Compared methods

| Method | Recovery policy |
|---|---|
| synmem | Original DurableStore.recover(..., "verified"): sparse reconciliation and ledger fallback |
| verified_full | Original "scan" mode; retains a valid cache if accepted, otherwise native ledger reconstruction |
| verified_index | Original "indexed" mode; native index/current-state return |
| manifest_fetch | Strong additional alternative: full current-ID manifest, remove extra/invalid bodies, fetch only missing bodies, apply independent equivalent canonical body and set-certificate gate |

The manifest alternative is not an original SynMem mode. A temporary current(key) index is added **to the shared benchmark database** only when SQLite's query plan indicates an unindexed lookup; the resulting query plan and setup cost are logged. This avoids unfairly penalizing point fetches. No permanent project databases are modified.

## Run in order

1. Extract this ZIP. Open PowerShell or another terminal inside Experiment_02.
2. Locate the same project root used for E01. It must contain the three files:
   - synmem_experiments/v2/engine.py
   - synmem_experiments/prototype.py
   - synmem_paper/evidence/implementation/syndrome.py
3. Activate the Python environment in which E01 ran. Use the original project's dependencies. The benchmark and numeric analysis need Python 3.10+ standard library; figures additionally require matplotlib.
4. Fill out hardware_and_source.md. The run verifies and records SHA-256 of the exact E01 source versions. If a mismatch is reported, inspect the changes rather than silently overriding it. --allow-source-change is available only after documenting the change.
5. Run the harness checks:
   ```powershell
   python -m unittest discover -s tests -v
   ```
6. Run **pilot only**, replacing the path with your real project's root. Use a fresh output directory:
   ```powershell
   python run_experiment.py --project-root "C:\path\to\SynMemProject" --config configs/pilot.json --out e02_pilot --memory
   python analyze.py e02_pilot
   ```
7. Review the pilot. All exact methods should return the oracle target in all available-authority pilot conditions; investigate any refusal, incorrect release or error before the main run. Verify query counts, SQL bytes, source hashes, setup and query plans. Share pilot results for review if any mismatch occurs. A nonzero exit preserves partial results and marks the run incomplete; do not mix incomplete data into main summaries.
8. After the pilot is accepted:
   ```powershell
   python run_experiment.py --project-root "C:\path\to\SynMemProject" --config configs/main.json --out e02_main --memory
   python -m pip install -r requirements-plot.txt
   python analyze.py e02_main --plots
   ```
   If resource-constrained, omit --memory (record this change); primary timing and SQL metrics still run. --db-dir "D:\bench" can place temporary native DB files on another local disk. Reuse the same disk/settings across arms.
9. Optional stress config tests 1M records, after validating the main workloads and checking machine capacity. Not a required part of E02; do not run on a low-memory machine. Run with a distinct output directory.

## Design and trial counts

One-factor sweeps with overlapping workloads deduplicated, all methods see exactly the same carried map and authority snapshot. Seed IDs select fault masks and randomize method order. The target contents are deterministic across seeds in a scenario, so these are repeated matched workload trials, not IID samples of production histories.

- State sweep: 160, 1K, 10K, 100K records; 1024-byte value payload; differences 0/8/32/128.
- Payload sweep: 1K, 10K records; 256/1024/4096/16384-byte value payload; differences 8/64.
- Difference sweep: 1K, 10K records; 0/1/2/4/8/16/32/64/128; 1024-byte payload.
- Fault sweep: 1K records; body, stale, mixed, excess; differences 8/32/64; 1024-byte payload.
- Pure deletions in the first three sweeps. Difference is **actual symmetric identifier difference after canonical body filtering**, not number of edits. Stale substitutions create two differences; mixed faults create prescribed totals.
- Payload bytes are value-string lengths, not complete record sizes; mean canonical body size and target body bytes are logged. Repetitive payloads are synthetic; no compression claims.
- Pilot: 12 unique workload strata, 2 matched repeats, 4 methods, **96 primary rows**.
- Main: 50 unique workload strata, 7 matched repeats, 4 methods, **1,400 primary rows**. Each primary trial uses an uninstrumented recovery followed by a metered repeat, with identical return map/fallback checked. Warm-up calls and optional memory repeats add invocations; do not count them as independent observations.
- Stress (optional): 2 strata, 3 repeats, 4 methods, 24 rows.

## Timing and accounting protocol

- Real file-backed SQLite database using the actual DurableStore; each size/payload group has one committed snapshot created with update("init", values).
- One historical version per active slot, writer paused throughout group; not a long ledger or lifecycle/update-throughput test. Setup time, on-disk DB footprint and SQLite PRAGMAs are recorded separately.
- Method warm-up before measured trials; warm-cache local latency; no cold-cache or OS I/O-isolation claims.
- Primary elapsed time: wall-clock recovery call only; excludes setup, copying input, fault construction, oracle and accounting instrumentation. All methods return maps; oracle exactness is independent of gate's pass/fail.
- Separate, repeated call with instrumented SQLite cursor to count actual delivered result values. TEXT: UTF-8 byte length. BLOB: length. Numeric scalars: decimal text length. Total logical SQL result bytes includes categories body, key, side sketch, certificate and other. Does not include SQL syntax, native serialization, SQLite pages, storage I/O, wire frames, round trips or network bytes. Text and BLOB totals are separate. Unknown or uninstrumented accesses must be investigated; check query_counts_json for expected queries.
- --memory adds a separate tracemalloc call on seed 0 per method/stratum, measuring peak newly traced Python allocations during invocation. Excludes pre-existing carried state and native allocations, not total RSS; do not claim total memory requirements from it. Primary timing is never run with tracing enabled.
- Compare latency and bytes only within matched workloads. Report all wrong/refused/error outcomes. Seven repeats are a modest descriptive sample; p95 nearest rank is near maximum, so don't make tail guarantees or equivalence claims.

## Outputs to share

Zip e02_pilot and e02_main (after successful pilot) along with hardware_and_source.md and send for scientific review:
- run_metadata.json (source hashes, config, execution status)
- raw_trials.csv (all outcomes and measured fields)
- setup_metrics.csv (state footprint, setup cost, query plan)
- stratum_summary.csv (medians, ranges, counts)
- paired_comparison.csv (relative latency and logical SQL byte changes among matched correct returns)
- analysis_report.md
- PNG/SVG panels if generated

The analyst should verify case matching, source identities, exactness, query coverage, which cases invoke fallback, paired ratios, and where SynMem is slower or more costly. If original source differs from E01 or any test fails, share the traceback and actual engine source files; do not edit logs. No results from the fixture tests are research evidence.

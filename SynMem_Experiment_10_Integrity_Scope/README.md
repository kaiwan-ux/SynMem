# SynMem E10 — Is whole-memory checking worth its cost?

This is the final proposed **integrity-scope** study, not a search for another reconciliation algorithm. It compares complete-state verification with less expensive, practical alternatives. The checked arm uses the paper's original BLAKE2b-64 record identity and SHA-256 ordered ID-set digest, with batched manifest repair. It deliberately does not depend on a sketch decoder or an LLM API.

## Quick start

Extract the folder and open a terminal inside it. Python 3.10 or newer is required (3.12 recommended). No server, Go compiler, API key, or paid model is needed.

```bash
python -m unittest discover -s tests -v
python benchmark.py --mode smoke --out smoke
python analyze.py --out smoke --pack
```

If these pass, run the **full** experiment once. Do not tune policies using the smoke results.

```bash
python benchmark.py --mode full --out full_e10
python analyze.py --out full_e10 --pack
```

Send **full_e10_review.zip** to the research reviewer. It contains the raw trial records, metadata, audit, tables and optional plots. Do not send only screenshots or aggregate tables.

To resume after an interruption, use the identical command with `--resume`:
```bash
python benchmark.py --mode full --out full_e10 --resume
```
Every completed run is flushed and fsynced. A partial final JSON line is rejected rather than silently dropped; preserve the log, and recover only the invalid trailing line before resuming. Configuration and Python/SQLite/platform changes are rejected.

Optional intermediate run:
```bash
python benchmark.py --mode pilot --out pilot
python analyze.py --out pilot --pack
```
The pilot is for execution-time estimation and debugging, not manuscript evidence.

## Full design

| Dimension | Setting |
|---|---|
| Initial active records | 256, 4,096 |
| Record note lengths | 64, 256, 1,024 characters, plus structured values |
| Fault processes | Clean, message loss/delay, restart, mixed outage/loss/restart |
| Modeled round trips | 1, 40 ms |
| Independent seeds | 1001–1008 |
| Workflows | 24 per scenario, each with 3 ordered action opportunities |
| Methods | 6 |
| Matched scenario blocks | 128 |
| Policy runs | 768 |
| Action opportunities | 55,296 |

These are NOT 55,296 independent tasks. The same exogenous event stream is replayed for every method; the underlying seed is the uncertainty unit. RTT changes the cost model, not the event schedule.

## Files

- `benchmark.py`: workload generation, SQLite authority/cache/sandbox, six policies, measured CPU and serialized communication accounting.
- `analyze.py`: audit matched schedules and oracle decisions, tables, paired seed-cluster intervals, optional plots, result archive.
- `PROTOCOL.md`: detailed design and interpretation requirements.
- `tests/test_benchmark.py`: diagnostic and implementation checks.
- `VALIDATION.md`: local validation record.
- `SHA256SUMS`: source identity manifest.

CSV and JSON outputs require only Python's standard library. To also create charts, optionally install matplotlib in your own environment before running analysis. There is no external data or model dependency.

## Runtime

Smoke: seconds on a typical computer. Full: allow roughly **15–30 minutes** on a modern laptop, potentially longer on slower CPUs or disks. The terminal prints an updated ETA. There are no actual network sleeps or API calls. Real runtime depends on SQLite checkpoint and hashing costs. See the validation record for the measured local timing. Do not interpret modeled RTT as real wall-clock duration.

## Important scope

The workload is a scripted multi-step policy-execution agent, not a new live-model benchmark. E9 remains the live-model evidence. The sandbox actually writes decisions to SQLite; correctness is scored against the independent authority query, not against the selected candidate. The fault processes are reproducible synthetic event schedules; dropped/delayed push messages, durable checkpoint rollback and overlapping optimistic writer intents generate cache divergence without direct cache editing. The experiment does not demonstrate real production fault frequencies, true network behavior, arbitrary concurrency, or cryptographic security. A negative or mixed result is valid and must be reported.

# SynMem Experiment 04 — Concurrent updates and consistent state release

## Goal
Address supervisor comment 5 (concurrent writers) and inform comment 6 (scope of integrity). This is a file-backed local SQLite WAL experiment. The actual native engine from E01–E03 is bundled unchanged; its three source files are SHA-256 checked before running. No second PC, LLM, API key or network is needed.

## Quick start (Windows PowerShell or Linux terminal)
Extract the ZIP, open a terminal inside Experiment_04, and run these commands individually:

    python -m pip install -r requirements-plot.txt
    python -m unittest discover -s tests -v
    python run.py --config configs/pilot.json --out e04_pilot
    python analyze.py e04_pilot --plots

On Linux use python3 if python is unavailable. The experiment uses Python standard library only; matplotlib is optional for graphs.

If the pilot reports COMPLETE and analysis succeeds, execute:

    python run.py --config configs/main.json --out e04_main
    python analyze.py e04_main --plots

Package the raw results and plots for review:

    python pack_review.py e04_pilot e04_main --out e04_review.zip

Upload that ZIP for analysis. Do not send only screenshots. Keep the original output directories. If rerunning, choose a new output name; the runner refuses to overwrite existing directories.

Use Python 3.12 preferably. Run on a normal local disk, not a shared network drive, cloud-sync folder or network filesystem. WAL requires shared local filesystem support. A main run may take several minutes or longer depending on disk/CPU; progress is printed after each matched schedule. Do not interrupt, sleep the PC, or modify SQLite files while running. If interrupted, metadata is marked FAILED when possible; a partial directory is not a valid main result. No need to manually operate a second PC. Test databases are synthetic temporary files only.

## Experimental design

### Reader recovery study
- Pilot: 160 records, 256-byte payload field, 8 or 128 deleted carried records, one repeat.
- Main: 160, 1,000, 10,000 records, 1,024-byte payload field, 8 or 128 deleted carried records, three matched repeats.
- Each case crosses seven schedules, three native methods, and three transaction policies. Pilot: 126 reader trials. Main: 1,134 reader trials (126 matched cases x 9 combinations).
- Actual concurrent writer and reader SQLite connections with WAL, a writer thread and event-based synchronization. No sleep-based races. Initial state epoch 1, one writer event in non-quiescent cases: four replacements, two deletions, two insertions (same final record count). Independent expected states created from generated values, never passed into recovery. A writer event committed before metadata changes the difference from the epoch-1 fault count; attempt_log records the measured key difference to selected epoch.
- Each method starts with fresh copy of same committed base database, same carried state, writer delta and schedule. Methods shuffled deterministically; seed determines faults and write slots.
- Native modes: SynMem verified sparse + fallback, verified full ledger scan, verified current index + fallback.

| Policy | Description |
|---|---|
| native_unpinned | Unmodified native recover, ordinary SQLite statement snapshots; no read transaction around operation. |
| snapshot_pinned | Experimental wrapper: BEGIN before read, keep a single read snapshot across metadata and payload access; end read transaction afterward. |
| snapshot_recheck | Experimental wrapper: pin, end read transaction, independently reread current epoch, retry once if selected epoch changed, refuse if still mismatched. |

These wrappers are proposed variants, not existing features of SynMem. Do not attribute their results to the native implementation. Baselines receive exactly the same policies. Recheck receives only the authority epoch, not the evaluator target. Freshness is at the epoch recheck instant, not a guarantee of latest state at return under arbitrary future commits. Only one concurrent writer event per trial is scheduled; sustained churn and retry exhaustion are not tested.

### Seven schedules
| Schedule | Actual writer action |
|---|---|
| quiescent | No writer; reference for overhead. |
| before_meta | Commit before reader's first metadata query. |
| after_meta | Commit after reader fetches protected metadata, before subsequent recovery operations. |
| before_payload | Commit immediately before reader's first payload SQL query (sparse lookup or full/index scan). |
| after_candidate | Commit after native recovery returns, before external policy decision (after read transaction ends). |
| uncommitted_then_commit | Writer makes changes but is held before COMMIT while recovery runs; commits after attempt. WAL reader sees only committed data. |
| rollback_after_meta | Writer changes data after metadata read but raises intentional exception at before_commit; SQLite rolls back event. |

Before_payload hooks before SELECT, not mid-cursor. After_candidate is a post-native/pre-wrapper-decision window; it does not imply an internal native release hook. Refusals are not incorrect releases. No process kill, disk-power-loss, adversarial corruption, or packet-level tests are part of E04.

### Two-writer contention study (separate, not pooled with reader trials)
Pilot: 3 contests; main: 30. Two threads with independent connections synchronize before admission, both request expected epoch 1 and compete for the same slot. Explicit BEGIN IMMEDIATE writer admission is a proposed serialization extension; one writer should commit epoch 2 and the other should refuse its stale epoch. Final exact current and scan-recovered states checked. Native DurableStore documents single-writer operation; do not infer it supports unsynchronized multiwriter updates or distributed multiwriter safety. Winner identity is not a fairness measure.

## Outcome definitions
- Exact at decision epoch: candidate exactly matches independent state map for selected protected epoch, and selected epoch equals authority epoch at evaluator decision observation.
- Exact older epoch: candidate exactly matches selected protected epoch but authority advanced. Snapshot integrity, not latest-state correctness.
- Refused: native IntegrityError or policy freshness refusal; no candidate released.
- Incorrect release: candidate differs in any ID or body from selected protected epoch, regardless of certificate.
- Unexpected SQL/coordination/harness exceptions stop the run as FAILED, not safe refusals. Analysis requires exact planned case coverage. Durable current, replayed ledger and certificate checked after each trial outside recovery timer.

Candidate full dictionary compared with independent expected maps. Only evaluator knows target maps. attempt_log records per-attempt epoch, native gate result, payload query count, observed difference, candidate equality and integrity error. Refusal may have no stats; empty fields mean unavailable, not false. Latency includes synchronization, writer waits, retries, instrumentation and per-attempt evaluator equality checking; excludes database construction and final durable-state verification. Use quiescent cases for overhead; controlled schedule latency is not production throughput.

## Outputs
- run_metadata.json: exact config, runtime/hardware metadata, source and harness hashes, planned/completed counts.
- raw_trials.csv: all method-policy outcomes and trace information.
- writer_conflicts.csv: each pair's commit/refusal and final correctness.
- policy_summary.csv: aggregated categories (equal-weight configured trials).
- stratum_summary.csv: state size, fault, schedule, method and policy results.
- schedule_summary.csv: schedule-by-method-policy outcomes.
- analysis_report.md: audit/summary.
- concurrency_outcomes.png / .svg: exact latest vs exact older vs refusal vs incorrect; each native method has panel.
- quiescent_latency.png / .svg: medians and ranges for policy overhead by state size; different fault cases pooled descriptively. Horizontal offsets separate policies; no inferential confidence intervals.

## Interpretation for paper
Do not expect an incorrect release just because a race exists: strong gate may refuse or return consistent older state. Pinned snapshot is expected to preserve read consistency. This is not a formal proof. Data establish observed behaviors under stated trusted, single-writer, WAL and scheduling conditions. Multiwriter extension explicitly separate. Retain negative results. Three repetitions: descriptive latency and counts, not significance claims. Purpose is distinguishing state integrity from freshness and availability under concurrent writes, not universal superiority.

## If using original research repository
Bundled hashes match E03 supplied source. To run against your own copy, use --project-root "F:/continummm" (adapt path); same three files must match exactly. Do not edit engine for this experiment. If mismatch, share for review instead of disabling hash check.

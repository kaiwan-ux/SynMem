# SynMem E06 — adaptive sparse recovery and manifest fallback

## Start here (Windows PowerShell / Linux terminal)

This is a self-contained experimental folder. Python 3.12 is recommended, matching E01–E05. No API key, LLM, GPU, external dataset, administrator access, second computer, or internet access is needed to run the benchmark. Plotting is optional (install matplotlib if available). Unzip the folder, open a terminal inside Experiment_06, and run:

    python -m unittest discover -s tests -v
    python run.py --config configs/pilot.json --out results/pilot
    python audit.py results/pilot
    python analyze.py results/pilot --no-plots

If the pilot reports COMPLETE and PASS, run the frozen main configuration:

    python run.py --config configs/main.json --out results/main
    python audit.py results/main
    python analyze.py results/main --no-plots

Recommended additional large-state run (same experiment, not a separate study):

    python run.py --config configs/large.json --out results/large
    python audit.py results/large
    python analyze.py results/large --no-plots

The large run uses 100,000 records with 256-byte values rather than 1 KiB to reduce peak memory. Keep these results separate from the main 1 KiB comparison. Allow several GB of free disk and RAM headroom for SQLite and JSON; do not force the large run if your machine is low on memory. The default runs can take time; the script prints each completed method row. Do not modify the configs or policy after observing the main results. If interrupted, use the same command with --resume appended, preserving the exact source, config and hardware identity. Do not edit raw JSONL.

For figures (optional):

    python -m pip install -r requirements-plot.txt
    python analyze.py results/pilot
    python analyze.py results/main
    python analyze.py results/large

Only run the large analysis if that run was completed. If dependency installation is unavailable, use --no-plots and the CSVs are still generated. Send the completed evidence back for review:

    python pack_results.py results/pilot results/main results/large --output e06_review.zip

If large was skipped, omit results/large from that command and explain why. If the pilot fails, do not run main or change thresholds. Share the pilot folder and console log for diagnosis. The output ZIP preserves the actual source files and configs, raw trials, audited summaries, figures if generated, metadata, and checksums. It refuses to package incomplete/failed audits. No results are supplied in this folder disguised as data.

## Scientific question

When the same state-release predicate is enforced by all methods, does a fixed, observable-input adaptive strategy deliver a better byte/latency trade-off than fixed IBLT, adaptive IBLT with full fallback, batched manifest, and full recovery?

This addresses a systems-policy question, not a claim that IBLTs, adaptive reconciliation, digest checks, or manifest fallback are newly invented. A successful result could justify an adaptive implementation of the release interface, but it does not by itself establish algorithmic novelty or superiority to state-of-the-art rateless protocols.

## Methods (all use identical canonical-body and complete-ID digest checks)

| Method key | Recovery behavior |
|---|---|
| fixed_native | 58-cell original IBLT, one request per missing body, ledger fallback on failure. Adapted native policy in this common RPC harness. |
| fixed_batch | Same fixed 58-cell IBLT and ledger fallback, one batched missing-body request. Controls for batching alone. |
| adaptive_iblt | 58, 232, 928, 3712 cells in increasing order until successful decoding; batched fetch; full ledger fallback when exhausted or candidate is rejected. |
| manifest_batch | Fetch all active identifiers, remove excess records and batch-fetch missing records. |
| verified_full | Fetch complete one-version ledger, reconstruct, check against trusted commitment. |
| adaptive_manifest | Fixed lower-bound and cost rule below, batched sparse fetch when chosen; batched manifest fallback rather than ledger. |

All methods receive the committed epoch, certificate and authority count in the same metadata RPC. Sparse methods also receive the committed fixed sketch. All use the same initial validated-cache check, including the clean short-circuit. All candidate releases are checked for canonical identity and digest equality. A missing/unavailable payload or candidate mismatch cannot silently release a partial map. The original v2 record, digest and WideIBLT source is copied verbatim and verified by SHA-256 at import. The protocol reimplements the native recovery policy over common RPCs; a test compares the fixed path with DurableStore.recover on small snapshots, including fallback flags. This is not an unchanged E03 executable or the original checkpoint wire protocol.

Adaptive IBLT here is *resizing/rebuilding*, not streaming rateless IBLT. Larger tables are newly constructed server-side per request, so the measured time includes their cost. Only the 58-cell table is maintained at commit. No larger table cache or hidden oracle is used. Full ledger contains one snapshot, so there is no claim about long historical replay.

## Frozen hybrid decision rule

After filtering invalid records, g = abs(authority_count - valid_cache_count) is an observable lower bound on symmetric difference. No true difference, fault type, expected target map, evaluator result, or future measurements enter the policy.

- Prefer 58 cells when g <= 32. Otherwise choose the smallest ladder size >= 3*g.
- For larger tables, compare estimated base64 sketch bytes (16 + 16*m)*4/3 against a fixed approximate manifest byte proxy 20*N. Do not buy a larger table exceeding that proxy.
- If no acceptable size is available, use manifest fallback.
- On a failed peel, at most one additional larger-table attempt is allowed, and only when the declared added RTT is <=20 ms. Otherwise use the manifest.
- On failed payload fetch or failed final candidate check, go to manifest fallback and apply the same gate.
- The baseline adaptive IBLT starts at 58 and traverses the full four-tier ladder without the hybrid's early routing rule, then uses full fallback.

The declared artificial RTT is an input to the hybrid policy, just as a configured network profile is known before recovery. It is not inferred from ground-truth results. This is a preregistered conservative heuristic, not an optimized policy trained on the main trials. The pilot is for validation, not threshold tuning. Any proposed changed thresholds require a new independent test and an explicit amendment.

## Workloads and denominators

| Configuration | Distinct matched cases | Method executions | Purpose |
|---|---:|---:|---|
| smoke | 7 | 42 | tiny internal validation |
| pilot | 16 | 96 | validation across branches and outages |
| main | 220 | 1,320 | primary evidence |
| large | 18 | 108 | recommended separate scaling extension |

Main: 1,000 and 10,000 records; 1,024-byte values; differences 0, 8, 32, 128 and 512; 0, 20 and 80 ms added RTT; five deterministic fault seeds. Stale replacements at symmetric differences 32 and 128, with unchanged carried cardinality, are an extra test at 0 and 80 ms. A separate payload-blocked cohort uses delete/body/extra faults at d=8 and d=128, 1,000 slots, 0 added RTT, five seeds. The protected metadata, sketch and manifest remain accessible; only payload fetch and full ledger are blocked. Extra-only faults may be fixed without fetching. This is intentionally not total authority failure.

The main rows contain 900 deletion runs, 240 stale runs and 180 blocked-payload runs; 1,320 total. With 100k extension, 1,428 main/large executions. The pilot/smoke are excluded from primary analysis. For each case all six methods receive the same generated target, damaged cache, profile and availability condition. Method order is deterministically shuffled. One immutable snapshot per size/payload is reused; seeds vary fault positions, not independent production histories. Actual symmetric difference is measured after canonical filtering; stale substitutions replace d/2 slots to yield d ID differences, body corruption invalidates d bodies. The clean input has difference zero.

## Measurements

- Outcome: exact returned map (independent evaluator equality), refusal (no returned map), wrong release. A refusal is not correct recovery. Any wrong release stops the run after persisting the row.
- End-to-end elapsed milliseconds: includes filtering, sketch construction/peeling, gate, server SQLite queries, actual framed TCP transfer, JSON serialization, and additional artificial RTT per request; excludes state setup, connection setup, fault generation, evaluator equality and result logging.
- Actual framed application bytes sent/received over localhost TCP, including four-byte frame prefixes, JSON, base64 and both directions; not Ethernet/IP packet counts. No bandwidth emulation.
- Round trips, server computation time, sketch bytes, attempted sizes, decode-failure count, path, fallback, and reason.
- Execution errors are separate from deliberate refusals; any unexpected exception is logged and stops the run. Resume can complete missing rows after an environmental interruption without source changes. All error events remain archived and must be disclosed.

The authority is a real read-only SQLite snapshot, served by a background thread over loopback TCP. No network credentials or arbitrary SQL are exposed. The harness deliberately binds only to 127.0.0.1. RTT is applied once per RPC on the server; it is actual elapsed delay but not a physical WAN, separate host, measured link bandwidth or adversarial network. On-demand sketch CPU is included; setup and native committed sketch storage are excluded. Timings do not establish general throughput, tail latency, or production failure probability. The original E03 physical LAN evidence remains separate.

## Analysis plan (frozen before full run)

Primary pairwise comparison: adaptive_manifest against fixed_native, fixed_batch, adaptive_iblt, manifest_batch, verified_full within each identical workload/seed stratum. Report exact/refused/wrong outcomes for all cases before interpreting transfer or time. For matched both-exact pairs report median byte reduction 100*(1-hybrid_bytes/baseline_bytes) and median speedup baseline_time/hybrid_time. Values below 1 for speedup and below 0 for byte reductions favor the baseline. No pooling of differently sized scenarios; no claim of statistical significance based on five correlated synthetic repeats. Report unfavorable results and crossover regions. Distinguish policy gains from batching gains using fixed_batch; distinguish skipping expensive sketches from larger sketch success using adaptive_iblt. The output has raw_trials.jsonl/CSV, stratum_summary.csv, paired_summary.csv, analysis_report.md, audit.json, and optional plots. The audit reconstructs deterministic input hashes, verifies complete groups, checks source/config identity, outcomes, and byte arithmetic. It does not independently measure socket time or store all full returned maps; the runtime evaluator compares complete maps and records body hashes.

## Environment and provenance

Run metadata records OS/platform, Python, SQLite, CPU identifier/logical count, exact configs, source fingerprints and rows. For more complete hardware details add --hardware-note "CPU model, installed RAM, disk type, power mode" on the initial command. Use exactly the same note when resuming. Preserve metadata and any execution error log. For the large run, use the same machine and power/network settings if practical. Do not combine timings across the original E02/E03 protocol and E06 as if measured identically.

## Interpretation

Success here means measured improvements or well-characterized trade-offs in specific workloads, not that adaptive_manifest must win everywhere. If it loses to manifest or adaptive-only under important settings, report that honestly; the experiment still identifies the limits of the policy. The comparison uses known reconciliation techniques and a new evaluated policy composition; it does not establish first-of-its-kind novelty, formal verification, or universal performance.

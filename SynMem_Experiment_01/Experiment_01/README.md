# SynMem – Experiment 01: state-release safety and recovery ablation

**Status: integration-ready harness, not a reproduction of the existing SynMem implementation.** The actual SynMem source, original runner, SQLite authority and IBLT code were not available when this package was prepared. The included demo is intentionally synthetic, uses an exact set difference and artificial capacity threshold, and does not implement the original IBLT or SQLite. Its results must never be presented as SynMem data. No changes to your paper are implied.

## Research questions

1. Does enforcing the release predicate reduce incorrect releases under common faults?
2. Does matched fallback access explain the original raw vs verified gap?
3. How much recovery is direct, sparse or fallback under comparable workloads?
4. When authoritative records cannot be obtained, does the gate refuse invalid candidates?

Main comparisons: raw_sparse vs verified_sparse isolates gate policy subject to identical sparse algorithm; raw_resync vs synmem compares matched fallback availability; verified_full vs synmem isolates sparse recovery under identical acceptance; verified_index is an exact alternative. Validate the trigger policies and comparison fairness from actual code before the main run. A raw resync policy can trigger on decoding refusal without routinely evaluating the full-set digest; explicitly document its actual trigger.

## Quick smoke test (Python 3.10+, no third-party dependencies)

Open a terminal in this folder. Windows users can substitute `py -3` for `python`.

```
python -m unittest discover -s tests -v
python experiment.py --config configs/pilot.json --adapter adapters.demo --demo --out demo_pilot
python analyze.py demo_pilot
```

Optional charts: install matplotlib (`python -m pip install -r requirements-plot.txt`), then run `python analyze.py demo_pilot --plots`. Charts are descriptive previews, not final publication plots. Demo run status appears on outputs. Use a new output directory for each run.

## Connect your project before collecting scientific results

1. Copy `adapters/project_template.py` to `adapters/project.py`. Add your existing SynMem project to the Python import path or install the actual project in the same environment.
2. Implement the six method mappings using your real original recovery code. Do not implement a new mock algorithm or use the harness's accept function as a replacement for the real release gate. Raw arms must preserve the raw decoder's true release policy. For exact alternatives apply comparable verification.
3. The adapter interface receives the observed map and an instrumented authority object. Its record bodies use canonical UTF-8 JSON and the paper's 64-bit personalized BLAKE2b ID, with sorted SHA-256 ID-set digest. The authority exposes epoch, hex certificate, keys(), fetch(keys), full() and accept(candidate). The protected tuple persists when record access is unavailable. The authority fixture is an in-memory test double, not a SQLite/remote authority. The real sketch must come from the real sketch builder; keys() may support setup, but downloading an entire manifest during sparse recovery is not free and must be accounted for. If the original runner requires native SQL authority, extend this adapter/fixture and preserve matching inputs, exact oracle, outcomes and logs. Document all adaptations.
4. Map true release/refusal behaviour into the output contract. Unexpected exceptions must remain execution errors; do not relabel them refusal. Snapshot the returned map, do not mutate between check and return. For fallback flag and path, use actual control flow, not inferred outcomes.
5. Record the original git commit, adapter mapping, implementation versions, hardware, access policy and byte accounting in PROVENANCE and integration_notes.md. Confirm demo status by setting DEMO_ONLY=False only after wiring real code. The runner labels even these results USER_ADAPTER_UNVALIDATED pending review.
6. Run the pilot, audit every unexpected error or incorrect release, and compare several hand-checked trials against the original runner. Confirm actual algorithm, fallback triggers, authority access and instrumentation before the main run.

```
python experiment.py --config configs/pilot.json --adapter adapters.project --out e01_pilot
python analyze.py e01_pilot
python experiment.py --config configs/main.json --adapter adapters.project --out e01_main
python analyze.py e01_main --plots
```

Do not run the main configuration until the pilot passes integration review. If you do not have the adapter connected, send the original source repository or ZIP to ChatGPT first. A demo result cannot answer the supervisor's comments.

## Workload protocol

- Independent: 160 active slots, fresh identical state for all methods, matched fault masks; clean, delete, body corruption, extra records, stale substitution and mixed faults. Requested counts 1/2/4/8/16/32/64/128, 30 seed IDs, authority available/unavailable. Count actual symmetric identifier difference after canonical filtering separately. A stale substitution may generate two differences. Clean trials are deterministic controls, not separate random fault samples.
- Continuous: 10 trajectories of 200 cycles each, shared authoritative update schedule, deterministic fault generator, 64 requested mixed faults every 25 cycles, four requested deletions otherwise. Each method carries its own released state; on refusal/error the damaged observed cache remains. Fault selection uses a matched seed but may affect different IDs once histories diverge. This is a proposed experiment, not the paper's exact original fault schedule. The authority is available throughout this suite.
- Method order is randomized deterministically within matched cases. Pilot reduces seeds, counts and cycles. Main planned total: 14,760 independent trials and 12,000 continuous trials (26,760 method executions).
- Independent oracle compares returned map byte-for-byte with authoritative target. Record correctness is not inferred from the gate's own pass signal.
- Refusal, incorrect release, correct release and unexpected execution error are mutually exclusive. Report all denominators; no dropped errors.
- The runner does not test invalid protected tuples, active attacks, physical durability, concurrent writers or real network transport. Add original protocol-specific authority mismatch and bypass tests after source audit; concurrency and network belong to later experiments.

## Measurement and analysis

The current instrumented metric counts canonical body bytes returned by Authority.fetch, excluding identifiers, manifests, sketches, SQL metadata and framing. It does not capture calls outside the fixture. It cannot substantiate total wire/SQL bytes or cross-method communication advantages without measuring those omitted items. For the real adapter, audit instrumentation, add sketch/manifest/full/ledger bytes and original backend cost fields as applicable before drawing efficiency conclusions. The in-process timer includes adapter processing, not actual network or original database latency. Do not compare these timings directly with Table II.

Analyze independent matched outcomes by fault/availability/actual difference. Separate the unit of recovery from the trajectory seed; never treat 200 correlated cycles as 200 independent replicates. The included summaries/plots are descriptive only. Use paired tests and matched seed/trajectory resampling for final report, chosen after inspecting genuine pilot outcomes and independent-unit counts; no equivalence claim from equal observed outcomes.

## Return these files for review

Zip the genuine **e01_pilot** folder first, plus your completed adapter, integration notes and original code commit reference. The analysis report, raw_trials.csv, run_metadata.json, group_summary.csv, overall_summary.csv, difference_summary.csv and trajectory_summary.csv are required; plots are optional. Do not send the demo as measured SynMem evidence. After pilot review, run the main experiment and share the equivalent e01_main folder. Preserve all errors and failures.

## Scope

This package targets supervisor comments 1, 2 and the empirical portion of 6. It does not complete the mathematical proof, threat model, database/transport validation or remaining experiments. The actual project is required to turn this scaffolding into paper-grade evidence.

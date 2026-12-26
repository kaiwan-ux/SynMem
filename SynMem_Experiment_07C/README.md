# SynMem Experiment 7C — Deferred Selective Integrity Recovery

Final development pilot, not a state-of-the-art confirmation. Experiment 7B found a promising stale-state estimation mechanism but failed its general performance screen. This experiment preserves the existing integrity gate and evaluates a new, deferred policy. No earlier experiment, manuscript, or upstream codec source is modified.

## Run on your computer
1. Extract the ZIP and open a terminal in the folder containing pipeline.py.
2. Check Python 3.10+ and Go 1.21+ are available: python --version and go version. If you ran 7B successfully on the same machine, you should already have them.
3. (Optional) quick real-codec integration check: **python pipeline.py --smoke**. Smoke results are excluded from study.
4. Run the actual study: **python pipeline.py**
5. Send back **e07c_review_<timestamp>_complete.zip**. If a stage fails, send the incomplete archive and console output instead. Do not edit policy, thresholds, sources or config after looking at results.

No API key, GPU, second machine or extra Python package required. Internet may be required for the pinned Go dependency if not cached. The default study runs 1,008 method executions; it may take tens of minutes depending on the computer. Leave it running. Results are not guaranteed.

## What is different
The first reconciliation prefix is identical to the relaxed-cap E07B control. If it succeeds, do not compute or send an additional sketch. If it fails and the count gap is small in relation to the attempted prefix, the next normal recovery request includes a compact 32-bucket signed sketch. The authority estimates symmetric difference, selects an extension or directly replies with a manifest, and charges all bytes. There is no standalone estimation RPC. One more recovery RPC can still be needed relative to an upfront estimator; all elapsed time and rounds are measured.

Nine policies:
- e06_hybrid: original E06 hybrid.
- manifest: batch manifest.
- official_batched: official Go RIBLT with the original 7A batched wrapper.
- official_budget: original 7A byte-capped RIBLT.
- cap_only: relaxed cap, original count gap and doubling, from 7B (shared first exchange).
- air_7b: complete previously tested upfront estimate/cost policy.
- deferred_gap: new next-exchange protocol, no estimator (ablation).
- deferred_full: same deferred protocol with 128 buckets (ablation).
- synmem_7c: deferred selective compact 32-bucket estimator (proposed).

All official arms use the same unchanged upstream Go module and bridge. 96 primary cases, 16 controls; two new sizes, two seeds, deletion/stale/mixed faults, two densities, RTTs and rates. The authority never receives ground-truth fault labels or difference counts. The runner alone uses them to score outcomes.

## Outputs
Raw CSV and JSONL, counter and hash audit, matched pairs, strata, controller_trace.csv, summary.md, editable SVG, Go build logs, source and checksums. Returns missing-payload refusals rather than partial candidate states. No performance results are included in this package.

## Limitations
Stable SQLite snapshot, synthetic faults, real localhost TCP with emulated RTT and serialization delay, fixed 256-byte values, two seeds and one timing per matched case. Not a real WAN, continuous-streaming RIBLT baseline, or formal proof. The design introduces a protocol-level selective policy, not a new coding construction; novelty requires separate literature review. Local validation uses mock codec wiring; actual Go codec compilation and timings must run on your machine. Fixed thresholds are prospective engineering screens, not statistical tests. See PROTOCOL.md for the frozen algorithm, bounds and decision criteria.

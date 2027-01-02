# Results inventory and interpretation

All primary run folders below are complete and audited. Validation rows, optional scaling rows, and cohort-specific results are labeled separately. An exact returned map, a deliberate refusal, an older valid state, a proposed tool call, and a latency/byte measurement have different meanings.

## E01 — release safety and recovery ablation

- [Pilot (1,356 rows)](SynMem_Experiment_01/Experiment_01/e01_pilot) and [main (26,760 rows)](SynMem_Experiment_01/Experiment_01/e01_main).
- Main compares six release/recovery policies over 4,460 matched cases. The original v2 recovery routine is adapted to the in-memory authority fixture, with independent map equality, seed/trajectory matching and SQL parity checks.
- Main outcome counts per method:

| Method | Correct release | Incorrect release | Refused |
|---|---:|---:|---:|
| raw_sparse | 1316 | 3144 | 0 |
| raw_resync | 3440 | 656 | 364 |
| verified_sparse | 1316 | 0 | 3144 |
| verified_full | 3260 | 0 | 1200 |
| verified_index | 3230 | 0 | 1230 |
| synmem | 3440 | 0 | 1020 |

SynMem returned 100% exact maps when authority records were available in the tested cases. The archive's USER_ADAPTER_UNVALIDATED status denotes local adapter integration pending external review. Instrumented body bytes omit framing and snapshot construction costs. [Integration notes](SynMem_Experiment_01/Experiment_01/integration_notes.md). The separate [demo pilot](SynMem_Experiment_01/Experiment_01/demo_pilot) is synthetic harness validation.

## E02 — local scalability and efficiency

- [Valid pilot (96 exact rows)](SynMem_Experiment_02/Experiment_02/e02_pilot_valid), [main (1,400 exact rows)](SynMem_Experiment_02/Experiment_02/e02_main), [findings](SynMem_Experiment_02/Experiment_02/findings.md), [audit](SynMem_Experiment_02/Experiment_02/audit_results.txt).
- Actual file-backed SQLite authority, one committed snapshot per setup, 50 unique workload strata and seven repeats. Timing and metered SQL calls separate; seed-zero memory profile measures incremental traced Python allocations.
- At N=100,000 and 8 missing IDs, median SynMem recovery is 3.448 s and 9,576 logical SQL bytes; batched manifest recovery is 5.303 s and 1,948,584 bytes. At 128 deletions SynMem fell back and manifest was faster. Logical SQL bytes exclude storage/page and network bytes.
- The first [incomplete sandbox pilot](SynMem_Experiment_02/Experiment_02/e02_pilot) failed before a measured trial, is retained for provenance and is excluded from results. The optional million-record test was deferred after a recorded memory-capacity probe.

## E03 — real TCP framing, delay and LAN validation

| Run | Exact primary rows |
|---|---:|
| [Loopback pilot](SynMem_Experiment_03/Experiment_03/e03_loopback_pilot) | 36 |
| [Loopback main](SynMem_Experiment_03/Experiment_03/e03_loopback_main) | 468 |
| [Loopback large](SynMem_Experiment_03/Experiment_03/e03_loopback_large) | 36 |
| [Two-host LAN pilot](SynMem_Experiment_03/Experiment_03/e03_lan_pilot) | 36 |
| [Two-host repeated LAN validation](SynMem_Experiment_03/Experiment_03/e03_lan_validation) | 72 |

All 648 method executions returned exact maps. The two-host run used distinct Windows and Linux identities with matching source hashes. At 10,000 records and eight missing IDs in the repeated LAN validation, SynMem median framed bytes were 11,120 versus manifest batch 233,435, and median latency was 446.05 vs 480.33 ms. At 128 missing IDs, verified fallback raised traffic and latency. Native SynMem's sequential RPC bridge is compared with deliberately optimized reference batch protocols. Artificial RTT/pacing on loopback is distinct from the measured physical LAN. [Network record](SynMem_Experiment_03/Experiment_03/network_environment.md).

## E04 — concurrent writer recovery

- [Pilot (126 reader trials; 3 writer contests)](SynMem_Experiment_04/Experiment_04/e04_pilot), [main (1,134 reader trials; 30 writer contests)](SynMem_Experiment_04/Experiment_04/e04_main).
- Main SynMem rows by policy: native unpinned (54 current exact, 54 older exact, 18 refused), pinned (54 current exact, 72 older exact, 0 refused), pinned + epoch recheck (126 current exact, 0 older exact, 0 refused).
- All 33 separate writer admission contests passed. No incorrect mixed release occurred. Pinned snapshot, recheck, and explicit admission are proposed policy extensions; a successful recheck gives freshness at its check instant within the controlled overlap schedule. Native engine assumes a single trusted writer.

## E05 — downstream action accuracy

- [Eight-task pilot](SynMem_Experiment_05/Experiment_05/e05_pilot_reduced_v2) (48 unique requests, 80 logical rows).
- [Original 40-task main](SynMem_Experiment_05/Experiment_05/e05_main_reduced_v2) (240 unique requests, 400 logical rows).
- [60-task extension](SynMem_Experiment_05/Experiment_05/e05_extension_60) (360 unique requests, 600 logical rows). 215 eligible after all earlier, pilot and main exclusions.
- [100-task combined descriptive analysis](SynMem_Experiment_05/Experiment_05/e05_extension_60/combined_analysis.md), 98 connected source clusters. The eight pilot tasks are excluded from the combined main.

| Main cohort | Model | Lossy exact | SynMem exact | Paired difference |
|---|---|---:|---:|---:|
| Original 40 | GPT-OSS 120B | 10/40 | 12/40 | +5 pp |
| Original 40 | Qwen 3.8 27B | 9/40 | 13/40 | +10 pp |
| Extension 60 | GPT-OSS 120B | 14/60 | 19/60 | +8.33 pp |
| Extension 60 | Qwen 3.8 27B | 18/60 | 22/60 | +6.67 pp |
| Combined 100 | GPT-OSS 120B | 24/100 | 31/100 | +7 pp |
| Combined 100 | Qwen 3.8 27B | 27/100 | 35/100 | +8 pp |

Combined source-cluster intervals (descriptive) are [-2.00, 16.16] pp for GPT-OSS and [1.96, 14.85] pp for Qwen. Raw, clean and verified paths produced identical complete histories and exactly shared prompts, so downstream scores do not isolate a benefit of the gate. The four candidate tools include the target schema, and history assembly uses annotated source sessions. No live tool execution was evaluated. Original Qwen used 1,024 completion tokens for 113 unique main calls and 1,000 for the last seven due to a documented provider ceiling; extension Qwen used 1,000 throughout. GPT-OSS used 1,024. All valid failures and truncated responses remain scored. The combined analysis uses within-cohort source-cluster resampling and makes no significance claim.

## E06 — adaptive recovery policy

- [Smoke 42](SynMem_Experiment_06/Experiment_06/results/smoke), [pilot 96](SynMem_Experiment_06/Experiment_06/results/pilot), [main 1320](SynMem_Experiment_06/Experiment_06/results/main), [large 108](SynMem_Experiment_06/Experiment_06/results/large). [Findings](SynMem_Experiment_06/Experiment_06/findings.md).
- All 1,566 method runs completed with 1,394 exact returns, 172 safe refusals and zero incorrect releases. Main adaptive-manifest returned 200/220 maps and refused 20, matching adaptive IBLT and manifest batch. Large is separate: 100,000 records with 256-byte values rather than 1,024-byte values.
- At 100,000 records, 512 deletions, 80 ms added RTT, adaptive-manifest achieved a paired median 99.22% application byte reduction and 1.25x speedup relative to fixed native. Against batched manifest the byte reduction was 89.46% with 0.72x speedup. The full frozen grid retains favorable and unfavorable comparisons. Adaptive IBLT uses rebuilt sketches rather than a streaming rateless protocol.

## E07A–E07C — official codec integration and feasibility

- [E07A official pilot](SynMem_Experiment_07_Official/results/findings.md) completed 160 executions across 32 cases. The five methods each made four required refusals and recovered 28 exact maps. The budget changed the discovery route on two of 20 primary pairs.
- [E07B cost-aware feasibility](SynMem_Experiment_07B/results/findings.md) completed 720 executions across 80 cases. The candidate failed all four frozen criteria against official batched Rateless IBLT.
- [E07C deferred selective feasibility](SynMem_Experiment_07C/results/findings.md) completed 1,008 executions across 112 cases. Both frozen feasibility screens failed. All 36 refusals were deliberate and no map was wrongly released.

## E08 — strong baselines

[Findings and evidence](SynMem_Experiment_08/results/findings.md) cover 1,326 recovery executions, including 96 sensitivity runs, 162 candidate-policy ablations, and 216 durable writes. There were 1,218 exact recoveries, 90 required refusals, 18 recoverable refusals, and zero wrong releases. All ten methods recovered all 72 primary cases. The historical hybrid saved traffic against full copy. Official Rateless IBLT, Minisketch and SynMem 7C achieved lower transfer costs in the median matched comparison.

## E09 — slot recovery

[Full results](SynMem_Experiment_09_Slot_Recovery/results/summary.md) cover 3,850 executions across 350 matched cases. The slot candidate recovered all 340 recoverable cases and refused the ten blocked cases. The frozen performance screen failed against six of seven external baselines. The predeclared decision was to stop and retain E01–E08 as the paper’s main evidence for the recovery design.

## E09 — agent reliability

[GPT-OSS 120B](SynMem_Experiment_09_Agent_Reliability/full_gptoss/findings.md) completed 480 trials and 408 model calls. Each checked arm had 96/120 correct actions, 24 integrity refusals and zero wrong actions. Unchecked memory had 24/120 correct actions and 72 wrong actions.

[Qwen 3.8 27B](SynMem_Experiment_09_Agent_Reliability/full_qwen/subset_status.json) completed the balanced 240-trial comparison subset, with 204 model responses. The [matched comparison](SynMem_Experiment_09_Agent_Reliability/model_comparison/comparison_subset_240.md) uses only the corresponding 240 GPT-OSS trials. For both models each checked arm had 48/60 correct actions, 12 integrity refusals and zero wrong actions. Unchecked GPT-OSS and Qwen had 36 and 37 wrong actions, respectively. The first 142 Qwen trials used a 1,024-token completion ceiling and the following 98 used 1,000. Both segments had zero truncations. The subset was frozen after the first Qwen checkpoint and before the remaining subset calls. These are controlled synthetic tasks, with actual SQLite writes within the fictional sandbox.

## E10 — integrity scope

[Overall results](SynMem_Experiment_10_Integrity_Scope/full_e10/overall.csv) cover 128 matched blocks, 768 policy runs and 55,296 scheduled action opportunities. Each method has 9,216 opportunities. Direct and whole-state checking each produced 8,976 correct actions, zero wrong actions and 240 refusals. Selected versions produced 472 wrong actions, periodic sync 178, TTL 30 and unchecked memory 1,258. Whole-state traffic averaged 15,862.61 bytes per opportunity including pushes, compared with 586.03 for direct retrieval. Modeled median decision latency was 61.17 ms for whole state and 20.86 ms for direct. [Protocol](SynMem_Experiment_10_Integrity_Scope/PROTOCOL.md) specifies synthetic fault schedules and modeled RTT.

## E11 — snapshot reuse

The [complete audit](SynMem_Experiment_11_Snapshot_Reuse/full_e11/audit.json) covers 3,250 trials, including 50 offline controls. Across 177,860 scheduled queries per method, direct, scoped reuse, whole reuse and whole every-query each returned 177,760 correct answers and 100 refusals. Selected validation returned 133,320 correct answers, 44,440 wrong answers and 100 refusals. [Summary](SynMem_Experiment_11_Snapshot_Reuse/full_e11/summary.csv) reports paired seed intervals and [break-even tables](SynMem_Experiment_11_Snapshot_Reuse/full_e11/break_even.csv) identify tested joint wins. Warm costs exclude initial transfer. Cold costs include initial cache transfer and modeled setup RTT. The study uses immutable pinned snapshots, prepared indexes and modeled network latency. The optional 100,000-record stress extension remains unrun.

## Verification

The artifact manifest records every included evidence file. Deep audits verify frozen configurations, engine hashes, matched inputs, response identities and scoring. Timings depend on hardware, system activity and provider/network behavior. The archived measurements and figures are the research record; fresh measurements are expected to vary.

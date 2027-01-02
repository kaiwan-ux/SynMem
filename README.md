# SynMem — experimental reproducibility artifact

SynMem evaluates verified continuity of explicitly recorded agent memory using content-sensitive identifiers, invertible Bloom lookup tables (IBLTs), a complete-state certificate, and verified recovery. This repository contains the **experimental record from E01 through E11**, their native engine dependencies, configurations, raw measurements, analysis scripts, audits and figures.

## Start here

- [Reproduction guide](REPRODUCIBILITY.md) — exact archived-run checks, new-run commands, environment and API requirements.
- [Results inventory](RESULTS.md) — denominators, principal observations, limitations and links to raw evidence.
- [Data provenance and terms](DATA_AND_LICENSE.md) — Mem2ActBench attribution, source hashes, and artifact publication scope.
- [Source SHA-256 manifest](SOURCE_SHA256.json) and [complete artifact manifest](ARTIFACT_SHA256.json).

Clone this repository, install Python 3.12, and run:

```bash
python -m pip install -r requirements.txt
python verify_release.py
```

This checks the published artifact and source hashes without running model inference or modifying archived experimental records. See the reproduction guide for deeper experiment-specific checks. Run fresh experiments in new output directories.

## Experiments E01–E11

| Study | Research question and principal evidence | Run files |
|---|---|---|
| **E01 — Release safety** | Can the gate prevent incorrect release under damage and blocked authority? 1,356 pilot and 26,760 main method executions. Verified SynMem made no incorrect releases; raw methods sometimes released damaged maps. | [Method](SynMem_Experiment_01/Experiment_01/README.md) · [Integration](SynMem_Experiment_01/Experiment_01/integration_notes.md) · [Main analysis](SynMem_Experiment_01/Experiment_01/e01_main/analysis_report.md) |
| **E02 — Recovery efficiency** | Native SQLite recovery under changing state size, body size and fault size. 96 pilot and 1,400 main exact returns. Sparse recovery reduces logical SQL output in selected workloads; fallback can erase that advantage. | [Method](SynMem_Experiment_02/Experiment_02/README.md) · [Findings](SynMem_Experiment_02/Experiment_02/findings.md) · [Main analysis](SynMem_Experiment_02/Experiment_02/e02_main/analysis_report.md) |
| **E03 — TCP transport** | Six sequential and batched protocols over loopback and a two-host LAN. 540 loopback and 108 distinct-host LAN trials, all exact. Sequential sparse requests incur RTT costs. | [Method](SynMem_Experiment_03/Experiment_03/README.md) · [Loopback findings](SynMem_Experiment_03/Experiment_03/findings.md) · [LAN validation](SynMem_Experiment_03/Experiment_03/e03_lan_validation/analysis_report.md) |
| **E04 — Concurrent recovery** | Deterministically scheduled SQLite WAL writer overlap. 1,260 reader trials and 33 separate writer-admission contests. Pinned snapshots and epoch rechecks were evaluated as proposed wrappers. | [Method](SynMem_Experiment_04/Experiment_04/README.md) · [Main analysis](SynMem_Experiment_04/Experiment_04/e04_main/analysis_report.md) |
| **E05 — Downstream actions** | Source-conditioned Mem2ActBench adaptation with 100 distinct main tasks, two model families and five matched memory conditions. One thousand logical observations from 600 unique actual API responses. | [Method](SynMem_Experiment_05/Experiment_05/README.md) · [Original 40](SynMem_Experiment_05/Experiment_05/e05_findings.md) · [Combined 100](SynMem_Experiment_05/Experiment_05/e05_extension_60/combined_analysis.md) |
| **E06 — Adaptive recovery** | Six common-gate policies under a matched localhost TCP grid. 1,320 main and 108 large-state executions; no incorrect releases. Adaptive-manifest can save traffic while competing controls sometimes recover faster. | [Method](SynMem_Experiment_06/Experiment_06/README.md) · [Findings](SynMem_Experiment_06/Experiment_06/findings.md) · [Audit](SynMem_Experiment_06/Experiment_06/independent_audit.txt) |
| **E07A — Official Rateless IBLT pilot** | 160 executions, 140 exact returns, 20 required refusals and zero wrong releases. The budgeted route showed limited incremental benefit over the unbudgeted codec. | [Protocol](SynMem_Experiment_07_Official/PROTOCOL.md) · [Findings](SynMem_Experiment_07_Official/results/findings.md) |
| **E07B — Cost-aware recovery** | 720 executions and zero wrong releases. The cost-aware policy failed its frozen feasibility screen against official batched Rateless IBLT. | [Protocol](SynMem_Experiment_07B/PROTOCOL.md) · [Findings](SynMem_Experiment_07B/results/findings.md) |
| **E07C — Deferred selective recovery** | 1,008 executions and zero wrong releases. Both the general and specialized feasibility screens failed. | [Protocol](SynMem_Experiment_07C/PROTOCOL.md) · [Findings](SynMem_Experiment_07C/results/findings.md) |
| **E08 — Strong baselines** | 1,326 recovery executions, 162 ablations and 216 durable writes. All ten methods recovered every primary case exactly. Several strong baselines outperformed the historical hybrid in matched comparisons. | [Protocol](SynMem_Experiment_08/PROTOCOL.md) · [Findings](SynMem_Experiment_08/results/findings.md) |
| **E09 — Slot recovery** | 3,850 executions. The candidate recovered all 340 recoverable cases and made no wrong releases. It failed performance thresholds against six of seven external baselines. | [Protocol](SynMem_Experiment_09_Slot_Recovery/PROTOCOL.md) · [Results](SynMem_Experiment_09_Slot_Recovery/results/summary.md) |
| **E09 — Agent reliability** | GPT-OSS 120B completed 480 trials. Qwen 3.8 27B completed a balanced 240-trial subset. On the matched subset, each checked method yielded 48/60 correct actions and zero wrong actions for both models. | [Protocol](SynMem_Experiment_09_Agent_Reliability/PROTOCOL.md) · [GPT-OSS](SynMem_Experiment_09_Agent_Reliability/full_gptoss/findings.md) · [Qwen audit](SynMem_Experiment_09_Agent_Reliability/full_qwen/subset_status.json) · [Matched comparison](SynMem_Experiment_09_Agent_Reliability/model_comparison/comparison_subset_240.md) |


| **E10 — Integrity scope** | 768 policy runs and 55,296 action opportunities. Whole-state and direct retrieval had zero wrong actions. Direct retrieval cost less in the controlled workload. | [Protocol](SynMem_Experiment_10_Integrity_Scope/PROTOCOL.md) · [Results](SynMem_Experiment_10_Integrity_Scope/full_e10/overall.csv) |
| **E11 — Snapshot reuse** | 3,250 trials, including offline controls. Scoped and whole-state reuse recovered correct answers under pinned snapshots. Costs depend on burst size and preparation. | [Design](SynMem_Experiment_11_Snapshot_Reuse/README.md) · [Audit](SynMem_Experiment_11_Snapshot_Reuse/full_e11/audit.json) · [Summary](SynMem_Experiment_11_Snapshot_Reuse/full_e11/summary.csv) |

## Artifact scope

The three original engine source files appear at their original relative paths, and the bundled copies in E04 and subsequent studies are retained for compatibility with their archived runners. They are shared dependencies of the studies. File byte identity is preserved, including source files referenced by recorded hashes. Trial results use their original folder names and explicitly retain safety refusals, wrong raw releases, invalid model outputs, protocol amendments and relevant execution diagnostics.

The studies test different interfaces and must be interpreted with their own denominators. Memory-state completeness, costs, snapshot freshness, and downstream action correctness are separate measured outcomes. Synthetic repeated workloads and matched model prompts do not establish independent production trials or general superiority. E01 uses an instrumented snapshot authority; E02 native SQLite accounting differs from E03/E06 framed TCP bytes; E03 loopback delay controls and two-host LAN are separate; E04 wrappers are extensions; E05 is an adapted, source-conditioned benchmark.

Only the experimental artifact and required dependencies are published. Duplicate result ZIPs, bytecode, temporary databases, credentials, unpublished paper drafts and unused E05 pre-inference plans are omitted. The E01 demo is clearly labeled synthetic and the failed E02 pilot is retained separately from measured results. See [publication scope](DATA_AND_LICENSE.md) for the full distinction.

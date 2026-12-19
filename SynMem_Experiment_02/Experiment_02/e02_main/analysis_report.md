# E02 analysis
Run status: COMPLETE
Rows: 1400 / 1400

| Method | Correct | Incorrect | Refused | Execution error |
|---|---:|---:|---:|---:|
| manifest_fetch | 350 | 0 | 0 | 0 |
| synmem | 350 | 0 | 0 | 0 |
| verified_full | 350 | 0 | 0 | 0 |
| verified_index | 350 | 0 | 0 | 0 |

Use stratum_summary.csv and paired_comparison.csv for workload-specific comparisons, not pooled measurements. Ratios >1 favour SynMem in latency; positive byte reduction favours SynMem. Ratios use only matched correct-release pairs; all outcome counts remain in the summary. p95 with seven repeats is descriptive (nearest rank), not a stable tail estimate. No population confidence claim. Logical SQL bytes are not disk or network bytes.

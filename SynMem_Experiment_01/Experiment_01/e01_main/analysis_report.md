# Experiment 01 analysis — USER_ADAPTER_UNVALIDATED

Descriptive results only. Demo outputs are not publication evidence. User-adapter runs require provenance and measurement validation.

| Suite | Authority available | Method | Trials | Exact | Wrong | Refused | Error |
|---|---|---|---:|---:|---:|---:|---:|
| independent | False | raw_resync | 1230 | 210 | 656 | 364 | 0 |
| independent | False | raw_sparse | 1230 | 210 | 1020 | 0 | 0 |
| independent | False | synmem | 1230 | 210 | 0 | 1020 | 0 |
| independent | False | verified_full | 1230 | 30 | 0 | 1200 | 0 |
| independent | False | verified_index | 1230 | 0 | 0 | 1230 | 0 |
| independent | False | verified_sparse | 1230 | 210 | 0 | 1020 | 0 |
| independent | True | raw_resync | 1230 | 1230 | 0 | 0 | 0 |
| independent | True | raw_sparse | 1230 | 866 | 364 | 0 | 0 |
| independent | True | synmem | 1230 | 1230 | 0 | 0 | 0 |
| independent | True | verified_full | 1230 | 1230 | 0 | 0 | 0 |
| independent | True | verified_index | 1230 | 1230 | 0 | 0 | 0 |
| independent | True | verified_sparse | 1230 | 866 | 0 | 364 | 0 |
| trajectory | True | raw_resync | 2000 | 2000 | 0 | 0 | 0 |
| trajectory | True | raw_sparse | 2000 | 240 | 1760 | 0 | 0 |
| trajectory | True | synmem | 2000 | 2000 | 0 | 0 | 0 |
| trajectory | True | verified_full | 2000 | 2000 | 0 | 0 | 0 |
| trajectory | True | verified_index | 2000 | 2000 | 0 | 0 | 0 |
| trajectory | True | verified_sparse | 2000 | 240 | 0 | 1760 | 0 |

Trajectories are dependent within seed. Summaries are descriptive, not confidence intervals or equivalence tests. The independent suite repeats identical clean states for controls; report matched fault cohorts rather than treating every case as a random production observation.
Body-byte counts exclude sketch, manifest, framing, SQL metadata and uninstrumented traffic. Do not call these network or original SQL-text bytes.

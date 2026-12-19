# Experiment 01 analysis — USER_ADAPTER_UNVALIDATED

Descriptive results only. Demo outputs are not publication evidence. User-adapter runs require provenance and measurement validation.

| Suite | Authority available | Method | Trials | Exact | Wrong | Refused | Error |
|---|---|---|---:|---:|---:|---:|---:|
| independent | False | raw_resync | 63 | 12 | 30 | 21 | 0 |
| independent | False | raw_sparse | 63 | 12 | 51 | 0 | 0 |
| independent | False | synmem | 63 | 12 | 0 | 51 | 0 |
| independent | False | verified_full | 63 | 3 | 0 | 60 | 0 |
| independent | False | verified_index | 63 | 0 | 0 | 63 | 0 |
| independent | False | verified_sparse | 63 | 12 | 0 | 51 | 0 |
| independent | True | raw_resync | 63 | 63 | 0 | 0 | 0 |
| independent | True | raw_sparse | 63 | 42 | 21 | 0 | 0 |
| independent | True | synmem | 63 | 63 | 0 | 0 | 0 |
| independent | True | verified_full | 63 | 63 | 0 | 0 | 0 |
| independent | True | verified_index | 63 | 63 | 0 | 0 | 0 |
| independent | True | verified_sparse | 63 | 42 | 0 | 21 | 0 |
| trajectory | True | raw_resync | 100 | 100 | 0 | 0 | 0 |
| trajectory | True | raw_sparse | 100 | 48 | 52 | 0 | 0 |
| trajectory | True | synmem | 100 | 100 | 0 | 0 | 0 |
| trajectory | True | verified_full | 100 | 100 | 0 | 0 | 0 |
| trajectory | True | verified_index | 100 | 100 | 0 | 0 | 0 |
| trajectory | True | verified_sparse | 100 | 48 | 0 | 52 | 0 |

Trajectories are dependent within seed. Summaries are descriptive, not confidence intervals or equivalence tests. The independent suite repeats identical clean states for controls; report matched fault cohorts rather than treating every case as a random production observation.
Body-byte counts exclude sketch, manifest, framing, SQL metadata and uninstrumented traffic. Do not call these network or original SQL-text bytes.

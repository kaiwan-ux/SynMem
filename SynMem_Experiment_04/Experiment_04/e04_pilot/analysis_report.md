# E04 concurrency analysis

Complete and structurally audited: 126 reader trials.
Writer admission conflict checks passed: 3/3.

| Method | Policy | Trials | Latest exact | Older exact | Refused | Wrong | Retried trials |
|---|---|---:|---:|---:|---:|---:|---:|
| full | native_unpinned | 14 | 6 | 4 | 4 | 0 | 0 |
| full | snapshot_pinned | 14 | 6 | 8 | 0 | 0 | 0 |
| full | snapshot_recheck | 14 | 14 | 0 | 0 | 0 | 8 |
| indexed | native_unpinned | 14 | 6 | 4 | 4 | 0 | 0 |
| indexed | snapshot_pinned | 14 | 6 | 8 | 0 | 0 | 0 |
| indexed | snapshot_recheck | 14 | 14 | 0 | 0 | 0 | 8 |
| synmem | native_unpinned | 14 | 6 | 6 | 2 | 0 | 0 |
| synmem | snapshot_pinned | 14 | 6 | 8 | 0 | 0 | 0 |
| synmem | snapshot_recheck | 14 | 14 | 0 | 0 | 0 | 8 |

Older exact means equality to the selected protected epoch but not to the decision epoch. It is not an incorrect mixed release. Recheck tests freshness only at the recheck instant; not linearizable latest-at-return. Separate writer admission is an extension, not an existing native multiwriter guarantee. Timings include controlled synchronization and are descriptive.

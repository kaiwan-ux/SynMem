# E04 concurrency analysis

Complete and structurally audited: 1134 reader trials.
Writer admission conflict checks passed: 30/30.

| Method | Policy | Trials | Latest exact | Older exact | Refused | Wrong | Retried trials |
|---|---|---:|---:|---:|---:|---:|---:|
| full | native_unpinned | 126 | 54 | 36 | 36 | 0 | 0 |
| full | snapshot_pinned | 126 | 54 | 72 | 0 | 0 | 0 |
| full | snapshot_recheck | 126 | 126 | 0 | 0 | 0 | 72 |
| indexed | native_unpinned | 126 | 54 | 36 | 36 | 0 | 0 |
| indexed | snapshot_pinned | 126 | 54 | 72 | 0 | 0 | 0 |
| indexed | snapshot_recheck | 126 | 126 | 0 | 0 | 0 | 72 |
| synmem | native_unpinned | 126 | 54 | 54 | 18 | 0 | 0 |
| synmem | snapshot_pinned | 126 | 54 | 72 | 0 | 0 | 0 |
| synmem | snapshot_recheck | 126 | 126 | 0 | 0 | 0 | 72 |

Older exact means equality to the selected protected epoch but not to the decision epoch. It is not an incorrect mixed release. Recheck tests freshness only at the recheck instant; not linearizable latest-at-return. Separate writer admission is an extension, not an existing native multiwriter guarantee. Timings include controlled synchronization and are descriptive.

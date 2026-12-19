# E03 analysis
Deployment: loopback; status: COMPLETE
Rows 468 / 468

| Method | Exact | Wrong | Refused | Error |
|---|---:|---:|---:|---:|
| synmem_native | 78 | 0 | 0 | 0 |
| verified_full_native | 78 | 0 | 0 | 0 |
| verified_index_native | 78 | 0 | 0 | 0 |
| manifest_seq | 78 | 0 | 0 | 0 |
| manifest_batch | 78 | 0 | 0 | 0 |
| inventory_batch | 78 | 0 | 0 | 0 |

Analyze matched workloads and profiles separately. TCP framed application bytes are actual socket bytes, not IP/link bytes. Added delay and pacing are application-level controls, not measured physical link properties. Native SynMem RPC is sequential; do not generalize to an optimized batched or original checkpoint protocol. Three repeats are descriptive. Lower traffic can coexist with higher latency due to extra round trips.

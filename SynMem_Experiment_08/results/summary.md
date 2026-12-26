# E8 benchmark report
Mode: FULL — full registered matrix
Recovery rows: 1326; candidate ablations: 162; write rows: 216.

## Primary workload (descriptive pooled results; use paired strata for claims)
|Method|Exact/runs|Median bytes|Median ms|p95 ms|Median RPCs|
|---|---:|---:|---:|---:|---:|
|fixed_batch|72/72|1625912|873.251|12154.187|2.0|
|adaptive_iblt|72/72|16072|765.762|12116.407|2.5|
|adaptive_manifest|72/72|16072|622.443|7445.198|2.5|
|manifest_batch|72/72|243038|468.261|5252.794|3.0|
|verified_full|72/72|3242127|911.838|11049.302|2.0|
|verified_index|72/72|3173253|766.726|9224.945|2.0|
|official_batched|72/72|16722|467.016|6305.539|2.0|
|synmem_7c|72/72|16650|450.185|6103.323|2.0|
|merkle|72/72|117218|613.183|5480.492|6.0|
|minisketch|72/72|14663|529.987|6588.735|3.0|

## Interpretation
Positive paired reduction means the original SynMem hybrid used less than the comparator. Pooled medians mix scales and RTTs; they are not a dominance claim. Refusals are retained, not counted as faster successful recovery. Separate write-root microbenchmark is not a durable Merkle store comparison.

Audit checks: planned coverage, matching input hashes, byte/RPC accounting, exact returned state digest, refusal constraints, gate ablation and write parity. No claim of adversarial security.
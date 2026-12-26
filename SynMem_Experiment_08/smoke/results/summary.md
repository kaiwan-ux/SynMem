# E8 benchmark report
Mode: NATIVE_SMOKE — not publication data
Recovery rows: 130; candidate ablations: 18; write rows: 4.

## Primary workload (descriptive pooled results; use paired strata for claims)
|Method|Exact/runs|Median bytes|Median ms|p95 ms|Median RPCs|
|---|---:|---:|---:|---:|---:|
|fixed_batch|8/8|2357|57.527|132.993|2.0|
|adaptive_iblt|8/8|2357|61.619|131.811|2.0|
|adaptive_manifest|8/8|2357|62.172|139.345|2.0|
|manifest_batch|8/8|5688|93.528|194.391|3.0|
|verified_full|8/8|64680|69.739|144.102|2.0|
|verified_index|8/8|63606|63.685|114.347|2.0|
|official_batched|8/8|2031|76.593|123.515|2.0|
|synmem_7c|8/8|2086|79.131|151.048|2.0|
|merkle|8/8|9528|173.437|350.288|6.0|
|minisketch|8/8|1404|85.791|170.993|3.0|

## Interpretation
Positive paired reduction means the original SynMem hybrid used less than the comparator. Pooled medians mix scales and RTTs; they are not a dominance claim. Refusals are retained, not counted as faster successful recovery. Separate write-root microbenchmark is not a durable Merkle store comparison.

Audit checks: planned coverage, matching input hashes, byte/RPC accounting, exact returned state digest, refusal constraints, gate ablation and write parity. No claim of adversarial security.
# SynMem E09 | SMOKE ONLY

Audit passed. Mode NATIVE_SMOKE. 165 recovery executions.
Positive paired median gains favor residual. Negative values favor comparator. Only exact pairs enter percentages.

|Comparator|Pairs|Bytes gain %|Time gain %|Joint >=5%|Either loss >10%|
|---|---:|---:|---:|---:|---:|
|adaptive_manifest|8/8|1.69|14.29|3|3|
|manifest_batch|8/8|52.60|-14.84|1|7|
|official_batched|8/8|-15.43|-16.11|0|8|
|synmem_7c|8/8|-9.68|-16.04|0|8|
|merkle|8/8|82.24|47.23|8|0|
|minisketch|8/8|-36.30|-14.20|0|8|
|verified_index|8/8|94.77|33.29|8|0|
|repeat|8/8|2.25|1.74|0|2|
|range|8/8|6.97|5.91|2|2|
|flat|8/8|52.60|-12.88|1|5|

See comparison.csv for stress and fault slices. See outcomes.csv for refusals. Performance and novelty require separate interpretation.
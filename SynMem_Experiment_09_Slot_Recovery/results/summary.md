# SynMem E09 | STOP AND RETAIN E1-E8

Audit passed. Mode FULL. 3850 recovery executions.
Positive paired median gains favor residual. Negative values favor comparator. Only exact pairs enter percentages.

|Comparator|Pairs|Bytes gain %|Time gain %|Joint >=5%|Either loss >10%|
|---|---:|---:|---:|---:|---:|
|adaptive_manifest|240/240|4.05|1.55|47|104|
|manifest_batch|240/240|87.09|-20.26|17|186|
|official_batched|240/240|-8.59|-18.20|12|193|
|synmem_7c|240/240|-8.46|-20.31|1|210|
|merkle|240/240|76.22|-7.74|61|108|
|minisketch|240/240|-33.05|-2.38|0|221|
|verified_index|240/240|98.96|31.48|188|37|
|repeat|240/240|3.65|-0.64|11|36|
|range|240/240|25.14|5.17|112|22|
|flat|240/240|48.25|-5.68|37|84|

See comparison.csv for stress and fault slices. See outcomes.csv for refusals. Performance and novelty require separate interpretation.
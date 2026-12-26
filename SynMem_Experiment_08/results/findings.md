# Experiment 08 findings

## Completed design

The frozen registered configuration completed on Windows using real localhost TCP with emulated RTT and link-rate serialization, SQLite synchronous FULL, the original three hash-verified engine files, and native upstream RIBLT and Minisketch. Five Python tests, Go upstream and bridge tests, two upstream Minisketch tests, and adapter self-tests passed. The separate native smoke completed 130 recovery executions, 18 ablations and four writes. Its outcomes are excluded from the full results.

## Full results and integrity

- 720 primary recovery executions, 450 control executions, 60 rate-stress executions and 96 sensitivity executions, totaling 1,326.
- 1,218 exact recoveries, 90 required refusals, 18 recoverable refusals and zero wrong releases.
- All ten methods achieved 72/72 exact primary recoveries. The recoverable refusals were nine each for verified_index and verified_full when extras could be removed but authority payload reads were blocked.
- Integrity ablation included 162 candidate-policy measurements. Body-only accepted 36 wrong candidates, ID-only accepted nine wrong candidates, and the combined check refused all 45 invalid candidates while accepting all nine clean candidates.
- All 216 durable write measurements passed commitment and Merkle parity checks.

## Relative recovery costs

Across 72 matched primary cases, the historical adaptive_manifest hybrid achieved median byte reductions of 98.43% relative to verified_full, 98.40% relative to verified_index, 80.78% relative to manifest_batch, and 71.51% relative to Merkle. The hybrid used a median 16.01% more bytes than official_batched, 25.89% more than native Minisketch, and 12.91% more than synmem_7c. The median matched latency reduction versus official_batched was -15.12%, versus synmem_7c was -18.27%, and versus Minisketch was -0.75%.

At 100,000 records, the median matched byte reductions relative to official_batched and synmem_7c were -270.73% and -271.76%, respectively. The comparison also favored Merkle at that size (-53.34% byte reduction and -38.73% latency reduction). These results demonstrate important scaling limitations of the historical hybrid and support reporting the stronger baselines. The size-specific paired descriptive results are in matched_by_size.csv, while the original paired.csv retains every case.

For the four exploratory 10,000-record sensitivity variants, the median paired byte reduction was zero in each case. Their median latency reductions relative to the original hybrid, expressed using the original paired table's convention, ranged from -0.60% to +3.65%. These measurements do not justify changing the preregistered policy.

## Commitment maintenance

At 100,000 records, median actual durable update times were 216.22 ms for one replacement and 227.93 ms for 16 replacements. The corresponding timed commitment functions took 68.95 ms and 71.66 ms. The independent in-memory Merkle update medians were 0.091 ms and 0.965 ms for those batches, whereas sorted-ID digest medians were 70.42 ms and 73.29 ms. These figures compare commitment computation; a durable Merkle implementation was outside the study.

## Scope

These are descriptive matched measurements on a single machine with a trusted stable authority, three deterministic workload seeds per stratum, and emulated network costs. No statistical significance, broad production superiority, adversarial security, or state-of-the-art claim follows from this experiment. The independent audit recomputed stored records, counts, frame accounting and summaries and checked archived hashes. It did not independently repeat all timed trials. The supplied frozen protocol and engine sources were unchanged.

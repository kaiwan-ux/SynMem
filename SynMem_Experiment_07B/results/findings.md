# Experiment 07B — cost-aware adaptive integrity recovery findings

## Completed validation

The supplied 42-file package, 13 upstream files and original SynMem engine hashes match. The actual Go 1.27.1 compiler and pinned SipHash module were used. All eight Python tests, Go module verification, upstream and bridge tests, compilation and four real-codec conformance cases passed in both pipeline runs. The smoke contains 54 separate executions (45 exact, nine expected refusals) and is excluded from the study. The unchanged feasibility design contains 80 matched cases, 64 primary cases and 16 controls, with nine policies and 720 method executions. All nine methods returned 76 exact maps and four expected refusals, totaling 684 exact, 36 refusals, zero wrong releases, zero execution errors, and zero budget-bound violations.

The independent audit verifies the deterministic target/observed hashes, all 4,608 matched pair rows and 288 stratum summary rows, and independently reconstructs all 320 controller estimates. The original audit and pipeline archive remain intact.

## Predeclared feasibility screen against official batched RIBLT

| Criterion | Requirement | Observed | Pass |
|---|---:|---:|---|
| Median latency reduction | >=5% | 3.18% | No |
| Median byte reduction | >=0% | -0.44% | No |
| Both metrics improve >=5% | >=16/64 cases | 5/64 (7.81%) | No |
| Either metric regresses >10% | <=16/64 cases | 26/64 (40.63%) | No |

The combined SynMem AIR policy fails all four criteria, despite exactness and bound checks passing. Its 16 byte regressions and 12 latency regressions overlap in two cases; the union of 26 is the correct denominator. All comparisons are matched by workload and seed, and percentages are candidate-versus-baseline reductions. A negative reduction indicates a regression.

## Useful mechanism evidence and trade-offs

The signed-bucket estimator helps identify equal-cardinality stale substitutions that have zero count gap. At 10,000 records and 100 stale-ID differences, the median prefix RPC count for the estimate-only arm was one compared with four for the byte-only budget. At 10,000 records and 5,000 stale-ID differences these were three and eight, respectively, with both arms then using manifest fallback. At 1,000 records and 500 stale-ID differences, estimate-only bypassed the prefix while the original budget attempted four prefix RPCs; both used the manifest. These are descriptive subgroup observations based on the fixed estimator and two seeds.

Across the 32 primary stale cases the combined AIR policy achieved 10.28% median latency reduction versus official batched, with -0.16% median byte reduction and five joint material improvements. Across the 32 deletion cases its median latency reduction was -2.51% and byte reduction -1.15%, with no joint material improvements. The estimator-only ablation against the original budget had 2.17% median latency reduction and -0.22% byte reduction. Cost-only versus cap-only had 1.50% median latency reduction and 0.01% byte reduction. Combined AIR versus original official budget achieved 7.39% median latency reduction and 0.65% median byte reduction, but this comparison combines cap, estimator and cost changes and does not demonstrate superiority to the unbudgeted official implementation.

Combined AIR vs E06 hybrid showed 13.15% median latency reduction and 0.13% median byte reduction. Combined AIR vs manifest batch showed 8.82% latency reduction and 39.34% byte reduction. These system comparisons include coding/implementation choices; the same-codec comparison is the primary criterion. All losses are retained in the raw and stratified files.

## Decision

The pilot establishes functional integration and specific workload-level estimator benefits. The frozen cost-aware policy did not satisfy its feasibility screen against official batched RIBLT. Do not promote it as a confirmed general improvement or SOTA method. A subsequent study would require a new prospective design and held-out workloads. No parameters or thresholds were adjusted on these results. The network measurements use localhost framed TCP with emulated delay and serialization, two seeds, stable snapshots, and synthetic faults. They do not constitute a physical WAN throughput result or formal safety proof.

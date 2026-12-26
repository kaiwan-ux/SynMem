# Experiment 07C — deferred selective integrity recovery

## Completed validation

The supplied 50-file package, all 13 upstream files, original SynMem engine and E06 baseline hashes matched. The existing Go 1.27.1 compiler and pinned SipHash module were used. All 12 Python tests, Go dependency and upstream/bridge tests, compilation and real-codec conformance passed. The separate smoke completed 90 executions with 81 exact and nine expected refusals; exclude it from primary findings.

The frozen study completed 112 matched cases, including 96 damaged unblocked primary cases and 16 controls, and all 1,008 method executions. Each of the nine methods released 108 exact maps and refused four blocked missing-payload cases. In total, 972 exact returns, 36 deliberate refusals, zero wrong releases, zero unexpected outcomes, zero execution errors and zero discovery-bound violations. The independent audit verifies all 6,912 paired rows, 432 stratum summaries, 336 deferred-controller traces, and 288 primary trace CSV rows, including independently reconstructed signed-bucket estimates, activation conditions, source/config hashes, and discovery accounting.

## General feasibility screen — SynMem 7C versus official batched RIBLT

| Criterion | Threshold | Observed | Pass |
|---|---:|---:|---|
| Median latency reduction | >=5% | 2.94% | No |
| Median byte reduction | >=0% | -0.24% | No |
| Both metrics improve >=5% | >=24/96 | 5/96 | No |
| Either metric regresses >10% | <=24/96 | 25/96 | No |

The median latency reduction is modest and the median byte reduction is negative (more framed bytes). Five primary cases jointly improved by at least 5%; 25 cases regressed by more than 10% in either metric. The union is counted once per matched case. Thus the general screen fails all four criteria.

## Specialized prospective screen

| Cohort and criterion | Threshold | Observed | Pass |
|---|---:|---:|---|
| Stale + mixed median latency reduction | >=10% | 5.94% | No |
| Stale + mixed median byte reduction | >=0% | -0.69% | No |
| Stale + mixed joint material improvements | >=16/64 | 5/64 | No |
| Stale + mixed union regressions >10% | <=16/64 | 17/64 | No |
| Deletion median latency reduction | >=-5% | -1.38% | Yes |
| Deletion median byte reduction | >=-2% | -0.06% | Yes |
| Deletion union regressions >10% | <=8/32 | 8/32 | Yes |

The deletion guardrails pass, but the stale+mixed criteria fail; the specialized screen therefore fails.

## Mechanism evidence and ablations

The compact estimator activated in 32/96 primary cases, all in the stale cohort. It did not activate on either deletion or mixed cases under the frozen condition. The full-width deferred estimator activated on the same 32 cases. Encoded estimator bytes were 5,504 total for compact versus 21,888 for full-width, a 74.85% reduction in estimator payload alone, independent of other request/response bytes. Both use the same official codec and gate; no standalone estimator exchange is added.

On the stale-only cohort of 32 cases, the combined policy had 20.01% median latency reduction versus official batched, with -6.08% byte reduction and five material joint improvements. Mixed cases had 1.96% median latency reduction and -0.41% byte reduction; no material joint improvements. These subgroup results are descriptive. Over all 96 cases the compact candidate had 3.17% median latency reduction and 0.00% median byte reduction versus deferred_gap, and 0.27% latency reduction and 0.00% median byte reduction versus deferred_full. Relative to the upfront 7B AIR arm, compact deferred reduced bytes by 0.31% and had -6.45% latency reduction. The previously evaluated upfront AIR policy achieved a 12.23% median latency reduction versus official batched on these new cases, with -1.39% bytes. This highlights the potential elapsed-round cost of deferring estimation.

The candidate improved against original byte-budget RIBLT (4.15% bytes, 5.15% latency) and E06 hybrid (7.53% bytes, 8.85% latency), but the primary comparison is the same unbudgeted official codec. These comparisons cannot establish a general improvement over official batched. All paired ratios, losses and strata are retained.

## Research decision

The protocol passed correctness, integrity refusal and budget accounting checks. Neither the predeclared general screen nor the specialized screen passes. The 07C protocol directs stopping pursuit of broad superiority on this development cohort and keeping the original manuscript intact. The tested selective mechanism saves estimator bytes and shows a stale-only latency opportunity, but these data are insufficient to promote a new superior recovery strategy. No thresholds, source or configurations were changed during the study. The stable synthetic snapshot, emulated localhost RTT and serialization, two seeds, and single timing per case limit evaluation. The reported reductions are descriptive matched medians; no population significance or continuous-stream SOTA claim is justified.

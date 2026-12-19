# SynMem Experiment 02 findings

All 1,400 main returns matched the target. Each of the four methods ran on 350 matched inputs covering 50 workloads with seven repeats. The separate pilot returned 96 exact results. No refusals or execution errors occurred in either completed run.

## Where sparse recovery helped

At 100,000 records with 1,024-byte values and eight deletions, median SynMem recovery took 3.45 seconds and returned 9,576 logical SQL bytes. Manifest fetch took 5.30 seconds and returned 1,948,584 bytes. At 128 deletions, SynMem fell back on all seven repeats, taking 6.12 seconds and returning 109,918,709 bytes. Manifest fetch took 4.34 seconds and returned 2,077,572 bytes.

| Baseline | Workloads with lower SynMem latency | Workloads with lower SynMem SQL bytes |
|---|---:|---:|
| Manifest fetch | 35/50 | 34/50 |
| Verified full | 30/50 | 30/50 |
| Verified index | 34/50 | 34/50 |

Each count uses the median of within-seed paired ratios or reductions. Workloads have equal weight. These counts describe the configured grid only.

SynMem used ledger fallback in 121 of 350 trials. The counts were 1 at difference 16, 8 at 32, 84 at 64 and 28 at 128. All tested differences of 64 and 128 required fallback. Difference counts refer to the symmetric ID difference after filtering invalid bodies.

## Scope

The native SQLite database held one committed snapshot with a paused writer and warm caches. SQL bytes count returned values only. Timing excludes instrumentation and setup. Memory samples measure additional traced Python allocations on seed zero. Repeated synthetic trials do not establish production tail latency or network savings. See hardware_and_source.md for the optional stress capacity decision.

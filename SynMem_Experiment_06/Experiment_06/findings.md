# Experiment 06 results

## Completion and exactness

| Run | Matched cases | Method executions | Exact | Refused | Wrong releases | Execution errors |
|---|---:|---:|---:|---:|---:|---:|
| Smoke | 7 | 42 | 23 | 19 | 0 | 0 |
| Pilot | 16 | 96 | 83 | 13 | 0 | 0 |
| Main | 220 | 1320 | 1180 | 140 | 0 | 0 |
| Large | 18 | 108 | 108 | 0 | 0 | 0 |

The four unit tests passed. All runs used Python 3.12.4, the original bundled engine whose three hashes match the workspace, the supplied unchanged configurations and loopback TCP. Main returned exact maps in all 190 unblocked matched cases for every method. Refusals in blocked-payload cases were recorded as refusals. Smoke and pilot serve validation and are excluded from primary comparisons.

## Main outcome counts

| Method | Exact | Refused | Wrong | Fallback |
|---|---:|---:|---:|---:|
| Fixed native | 195 | 25 | 0 | 107 |
| Fixed batch | 195 | 25 | 0 | 107 |
| Adaptive IBLT | 200 | 20 | 0 | 20 |
| Manifest batch | 200 | 20 | 0 | 0 |
| Verified full | 190 | 30 | 0 | 0 |
| Adaptive manifest | 200 | 20 | 0 | 46 |

Adaptive manifest returned 144 exact sparse recoveries, 30 already-exact maps and 26 exact manifest-fallback recoveries. Its other 20 fallback attempts refused safely. It matched adaptive IBLT and batched manifest exact-return coverage; the common release gate was used for every arm.

## Matched costs and latency

The example below is one fixed main stratum with 10,000 records, 1,024-byte values, 512 deletions and 80 ms added RTT. Each method had five exact returns.

| Method | Median framed bytes | Median recovery seconds |
|---|---:|---:|
| Fixed native | 10,923,242 | 1.383 |
| Fixed batch | 10,923,240 | 1.373 |
| Adaptive IBLT | 592,731 | 1.399 |
| Manifest batch | 790,389 | 0.891 |
| Verified full | 10,921,971 | 1.206 |
| Adaptive manifest | 647,024 | 1.104 |

Paired median adaptive-manifest reductions versus fixed native were 94.08% bytes and 1.25x speedup. Versus manifest batch it reduced bytes by 18.14% but had 0.82x speedup. Versus adaptive IBLT it used 9.16% more bytes and had 1.36x speedup. These are matched per-seed ratios. The complete paired CSV records every stratum, including clean and blocked controls.

## Separate 100,000-record scale extension

All 108 executions were exact. At 512 deletions and 80 ms added RTT with 256-byte values (three repeats), adaptive manifest returned a median 254,351 framed bytes in 4.619 seconds. Fixed native returned 32,619,321 bytes in 5.750 seconds; manifest batch returned 2,413,800 bytes in 3.343 seconds; adaptive IBLT returned 200,058 bytes in 7.048 seconds. The paired adaptive-manifest byte reduction versus fixed native was 99.22% with 1.25x speedup. Versus manifest batch the paired reduction was 89.46% with 0.72x speedup. Versus adaptive IBLT it used 27.14% more bytes with a 1.53x speedup. All 18 adaptive-manifest large cases used sparse recovery. The large configuration uses 256-byte values and is reported separately from the main 1,024-byte grid.

## Interpretation and audit

The frozen adaptive heuristic provides a practical latency/traffic trade-off in some matched conditions, and the data include cases where batched manifest is faster or unmodified adaptive IBLT transfers less data. Byte accounting is actual framed application TCP bytes; the configured RTT is a server-applied delay, not a physical WAN measurement. The authority snapshot contains one committed historical version and the sketch ladder is rebuilt on demand. No population significance, production throughput, rateless algorithm claim, or universal superiority follows. The independent audit recomputed all saved stratum summaries, paired ratios, and denominators; source identity, complete case coverage and input/output hashes were also checked by the supplied audit. Full map equality and timings rely on the runtime evaluator and instrumentation.

The 18 PDF figures, raw rows, execution metadata, source, frozen configurations, and both audits are included in the review archive.

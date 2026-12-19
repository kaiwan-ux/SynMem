# Experiment 03 | Loopback TCP results

All 540 measured recoveries matched their targets across six methods. The pilot, main and optional large runs contributed 36, 468 and 36 rows respectively. There were no refusals, wrong releases or execution errors.

## Main comparison

SynMem was faster than sequential manifest recovery in 23 of 26 scenarios and faster than batched manifest recovery in 8 of 26. It used fewer framed application bytes than either manifest method in 15 scenarios. Counts use within-seed paired medians. SynMem fell back in 34 of 78 main trials, once at 32 deletions and in all 33 trials at 128 deletions.

At 10,000 records with 1,024-byte payloads and eight deletions, SynMem required nine RPCs versus two for the batched manifest. Median latency in milliseconds varied with the application controls.

| Profile | SynMem | Batched manifest |
|---|---:|---:|
| Unshaped | 316.91 | 581.01 |
| 20 ms added | 547.79 | 523.65 |
| 80 ms added | 1142.21 | 605.21 |
| 20 ms added and 10 Mbps | 510.76 | 640.57 |
| 20 ms added and 100 Mbps | 519.50 | 517.34 |

## Optional 100,000-record run

| Deletions | SynMem median seconds | SynMem median bytes | Batched manifest median seconds | Batched manifest median bytes |
|---|---:|---:|---:|---:|
| 8 | 3.912 | 11,109 | 5.952 | 2,249,453 |
| 128 | 11.821 | 112,219,252 | 7.271 | 2,385,867 |

Sparse repair performed best in the eight-deletion large case. Full ledger fallback erased its traffic advantage at 128 deletions. A batched sparse implementation would need separate testing.

These are descriptive measurements of sequential native recovery over a TCP bridge on one computer. The main and large configurations have three repeats each per scenario. Byte counts cover framed application requests and responses only. The profiles simulate delay and pacing in the application. Physical LAN performance and the original checkpoint protocol remain untested.

# Experiment 07 — official Rateless IBLT integration pilot

## Completion and provenance

The recorded official Go 1.27.1 compiler archive and extracted binary matched their recorded hashes. The pinned SipHash v1.2.3 module passed Go module verification. All 36 supplied package file hashes and 13 upstream source hashes matched. Original SynMem engine files and E06 core matched the recorded workspace hashes. Three Python adapter tests, Go upstream and bridge tests, bridge compilation, and four real-codec exact-difference self-tests passed. The pilot used the compiled genuine upstream codec and a stable SQLite authority over loopback TCP, with configured server-side RTT delay. No upstream files, pilot configuration or thresholds were changed.

## Matched outcomes

| Policy | Exact | Expected refusal | Incorrect |
|---|---:|---:|---:|
| E06 hybrid | 28 | 4 | 0 |
| Batched manifest | 28 | 4 | 0 |
| Adaptive rebuild | 28 | 4 | 0 |
| Official RIBLT batched | 28 | 4 | 0 |
| Official RIBLT budget | 28 | 4 | 0 |

Totals are 140 exact, 20 deliberate refusals, 0 wrong releases in 160 runs across 32 cases. Every recoverable case returned an exact map, including blocked extra-only faults. Missing payload cases refused. The official-budget arm had zero discovery-bound violations.

## Primary comparison: budgeted versus unbudgeted official codec

The predeclared primary analysis contains 20 damaged, unblocked matched cases. The median paired unbudgeted-over-budgeted framed-byte ratio is 1.000054 and the median paired speed ratio is 0.96216. Six cases improved both numeric measures, but the near-equal median byte ratio is negligible and the median speed ratio favors unbudgeted recovery. The byte counter includes small frame-metadata length changes. Do not interpret a strict win of one byte as a substantive improvement.

The budget changed the discovery route in only two primary cases, both N=1,000, d=512, 80 ms added RTT. Budgeted recovery used the manifest immediately and the unbudgeted codec used progressive reconciliation. The two paired median byte and time ratios were approximately 1.02445 and 0.76279. Both were exact, with the budgeted route transferring about 2.4% fewer bytes at the observed cost of increased latency. The remaining 18 primary cases used progressive recovery in both arms. The permitted discovery bound includes at most one quoted manifest exchange after the capped exploration; it does not bound all recovery bytes or elapsed time.

Compared with E06 hybrid, the official budget has median paired ratios of 1.17289 for bytes and 1.26059 for speed, with both measures improved in 10/20 primary cases. Official unbudgeted has 1.17275 and 1.22846 against the same E06 baseline, also 10/20 both improved. These comparisons involve different codec implementations and runtime/IPC overhead.

## Research decision

The pilot passed integration, safety and accounting criteria. The observed incremental advantage of the budget over the same unbudgeted official codec is limited. The evidence does not establish a compelling general benefit of the budgeted strategy, a state-of-the-art result, or a continuous-stream transport advantage. A separate held-out main study would require explicit design review. This package is the specified official integration pilot and includes favorable and unfavorable results; no main benchmark has been started.

The supplementary independent audit reconstructs case IDs, deterministic maps and fault counts, checks source/executable/config identity and raw CSV/JSON agreement, validates the discovery bound, and recomputes paired ratios. Full returned-map equality and elapsed time rely on the original runtime evaluator. The original pipeline review ZIP remains intact.

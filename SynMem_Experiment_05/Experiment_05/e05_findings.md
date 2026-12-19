# Experiment 05 — Reduced downstream evaluation

The reduced design contains eight pilot and 40 main tasks, two model families, five arms, 288 actual unique provider requests and 480 logical observations. All were completed and audited. The main analysis uses only the 40 main tasks. Seven harness tests passed before inference.

| Model | No memory | Lossy | Raw | SynMem | Clean | Paired SynMem minus lossy |
|---|---:|---:|---:|---:|---:|---:|
| GPT-OSS 120B | 0/40 | 10/40 | 12/40 | 12/40 | 12/40 | +5 percentage points |
| Qwen 3.8 27B | 0/40 | 9/40 | 13/40 | 13/40 | 13/40 | +10 percentage points |

GPT-OSS paired counts: 9 both correct, 3 SynMem-only, 1 lossy-only, 27 neither. Source-cluster bootstrap 95% interval is −5 to +15.38 points. Qwen counts: 8 both correct, 5 SynMem-only, 1 lossy-only, 26 neither. Its interval is 0 to +21.43 points. Both intervals include zero. These descriptive estimates support further evaluation and do not establish a statistically conclusive advantage. There were 39 source clusters across 40 main tasks. Raw, verified, full and indexed recovery all restored 40/40 main histories. No verified fallback was needed. Raw, clean and SynMem prompts were identical and shared model responses, so this workload does not establish an incremental benefit of gating over raw recovery.

The prospective 24,000-character cap and 40-task main sample were adopted to limit cost and run time. Conservative cross-revision exclusions matched prior study queries and source identifiers; complete prior-study independence is unverified. The Qwen output cap was amended from 1,024 to 1,000 for seven remaining Qwen requests after provider diagnostics identified an enforced 1,000-token-per-minute ceiling. This was a change to provider request limits, with task, model, prompt and score unchanged. The descriptive 34-task sensitivity among Qwen tasks with the original ceiling gives +5.88 points (9/34 versus 7/34). The full sample remains primary.

The evaluator checks proposed calls against the benchmark's normalized target. The four candidate tools include the annotated target schema and fixed distractors. Complete source sessions are selected by annotated mapping. Actual executed actions, open-pool retrieval and production task success were outside scope. Observed token usage is 809,113 across unique returned outputs from both splits; rejected or unsaved request usage is unknown.

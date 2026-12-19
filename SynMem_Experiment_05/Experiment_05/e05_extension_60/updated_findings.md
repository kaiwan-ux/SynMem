# E05 extension and combined descriptive analysis

The extension is reported separately from the original 40-task main run. The eight pilot tasks remain excluded. All 100 tasks are distinct. Previous and extension sessions and included source IDs are disjoint across cohorts. Connected source clusters were recomputed across the combined sample, and the combined bootstrap resamples clusters within cohorts.

| Cohort | Model | Lossy accuracy | SynMem accuracy | Paired difference (pp) | Descriptive 95% cluster interval |
|---|---|---:|---:|---:|---:|
| original_40 | openai/gpt-oss-120b | 10/40 (25.00%) | 12/40 (30.00%) | +5.00 | [-5.00, 15.38] |
| original_40 | qwen/qwen3.8-27b | 9/40 (22.50%) | 13/40 (32.50%) | +10.00 | [0.00, 21.43] |
| extension_60 | openai/gpt-oss-120b | 14/60 (23.33%) | 19/60 (31.67%) | +8.33 | [-5.00, 22.03] |
| extension_60 | qwen/qwen3.8-27b | 18/60 (30.00%) | 22/60 (36.67%) | +6.67 | [-1.61, 15.00] |
| combined_100 | openai/gpt-oss-120b | 24/100 (24.00%) | 31/100 (31.00%) | +7.00 | [-2.00, 16.16] |
| combined_100 | qwen/qwen3.8-27b | 27/100 (27.00%) | 35/100 (35.00%) | +8.00 | [1.96, 14.85] |

The original Qwen run used a 1,024-token completion ceiling for 113 requests and a 1,000-token ceiling for seven requests. The extension used 1,000 tokens for all 180 Qwen requests. GPT-OSS used 1,024 throughout. This ceiling difference and the deterministic eligibility restrictions limit direct cohort comparability. No repeated identical prompt is counted as an independent model response. No significance claim is made. The combined analysis is descriptive. The exact tool-call score concerns proposed calls with four label-assisted candidate tool schemas and source-conditioned history. No actual tools were executed.

See combined_model_summary.csv for all five arms, combined_paired_comparison.csv for complete paired counts, and combined_memory_summary.csv and combined_difficulty_summary.csv for recovery and difficulty strata. The archived 40-task results are preserved unchanged.

## Memory recovery and evidence boundaries

- extension_60: SynMem exact recovery 60/60, fallback 0; raw exact recovery 60/60, fallback 0.
- combined_100: SynMem exact recovery 100/100, fallback 0; raw exact recovery 100/100, fallback 0.
Identical recovered and clean prompts share responses. If raw recovery restores the same histories, the downstream comparison cannot isolate an additional benefit from verified gating. The earlier integrity experiments provide evidence about incorrect-release prevention under different fault conditions.

Known provider usage for the extension: 963,767 prompt tokens, 59,272 completion tokens, 1,023,039 total. The count includes returned responses only; failed or unsaved request usage is unknown. The final run contains 1 unique length-truncated responses, retained under the original scoring rules.

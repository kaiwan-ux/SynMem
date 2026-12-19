# Experiment 05 — downstream evaluation

Actual configured provider responses.

Tasks: 40; models: 2; logical rows: 400; unique requests: 240; source-session clusters: 39 (largest: 2).
Provider-returned model IDs: {('openai/gpt-oss-120b', 'openai/gpt-oss-120b'): 120, ('qwen/qwen3.8-27b', 'qwen/qwen3.8-27b'): 120}.

| Model | Arm | Exact | Accuracy | Abstained | Invalid/truncated |
|---|---|---:|---:|---:|---:|
| openai/gpt-oss-120b | clean | 12/40 | 30.00% | 13 | 3 |
| openai/gpt-oss-120b | lossy | 10/40 | 25.00% | 17 | 2 |
| openai/gpt-oss-120b | raw | 12/40 | 30.00% | 13 | 3 |
| openai/gpt-oss-120b | synmem | 12/40 | 30.00% | 13 | 3 |
| openai/gpt-oss-120b | no_memory | 0/40 | 0.00% | 38 | 0 |
| qwen/qwen3.8-27b | clean | 13/40 | 32.50% | 18 | 0 |
| qwen/qwen3.8-27b | lossy | 9/40 | 22.50% | 22 | 1 |
| qwen/qwen3.8-27b | raw | 13/40 | 32.50% | 18 | 0 |
| qwen/qwen3.8-27b | synmem | 13/40 | 32.50% | 18 | 0 |
| qwen/qwen3.8-27b | no_memory | 0/40 | 0.00% | 40 | 0 |

Primary contrast is SynMem minus lossy within each model; other contrasts are diagnostic. Same prompt within task/model reuses response, so clean/SynMem equality is by construction, not model equivalence. Full/indexed state checks imply the same clean prompt; no extra model calls. Cluster bootstrap is descriptive, not a guarantee of sampling independence; no McNemar p for shared clusters. No claim of equivalence from nonsignificance. No actual tools executed.

## Documented protocol amendment and sensitivity

Groq rejected 1,024 requested output tokens for Qwen because the account allowed 1,000 output tokens per minute. After 224 main responses were saved, the remaining seven Qwen requests used a 1,000-token completion ceiling. The remaining nine GPT-OSS requests retained 1,024 tokens. Task IDs, prompt hashes, temperature, reasoning effort and scoring remained fixed. The effective ceiling is in subsequent responses and protocol_amendment.json. No amended response was truncated. One original Qwen response had already reached the 1,024-token limit and remains a scored failure. This heterogeneous Qwen output ceiling is a limitation. The descriptive sensitivity excluding the six affected tasks gave 9/34 recovered and 7/34 lossy, a +5.88 percentage-point difference (cluster bootstrap −5.71 to +17.65 points). The complete 40-task sample remains the primary result.

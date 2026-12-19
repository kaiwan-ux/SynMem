# Experiment 05 — downstream evaluation

Actual configured provider responses.

Tasks: 8; models: 2; logical rows: 80; unique requests: 48; source-session clusters: 8 (largest: 1).
Provider-returned model IDs: {('qwen/qwen3.8-27b', 'qwen/qwen3.8-27b'): 24, ('openai/gpt-oss-120b', 'openai/gpt-oss-120b'): 24}.

| Model | Arm | Exact | Accuracy | Abstained | Invalid/truncated |
|---|---|---:|---:|---:|---:|
| openai/gpt-oss-120b | clean | 2/8 | 25.00% | 0 | 0 |
| openai/gpt-oss-120b | lossy | 1/8 | 12.50% | 4 | 1 |
| openai/gpt-oss-120b | raw | 2/8 | 25.00% | 0 | 0 |
| openai/gpt-oss-120b | synmem | 2/8 | 25.00% | 0 | 0 |
| openai/gpt-oss-120b | no_memory | 0/8 | 0.00% | 7 | 0 |
| qwen/qwen3.8-27b | clean | 2/8 | 25.00% | 2 | 0 |
| qwen/qwen3.8-27b | lossy | 2/8 | 25.00% | 3 | 0 |
| qwen/qwen3.8-27b | raw | 2/8 | 25.00% | 2 | 0 |
| qwen/qwen3.8-27b | synmem | 2/8 | 25.00% | 2 | 0 |
| qwen/qwen3.8-27b | no_memory | 0/8 | 0.00% | 7 | 0 |

Primary contrast is SynMem minus lossy within each model; other contrasts are diagnostic. Same prompt within task/model reuses response, so clean/SynMem equality is by construction, not model equivalence. Full/indexed state checks imply the same clean prompt; no extra model calls. Cluster bootstrap is descriptive, not a guarantee of sampling independence; no McNemar p for shared clusters. No claim of equivalence from nonsignificance. No actual tools executed.

# Experiment 05 — downstream evaluation

Actual configured provider responses.

Tasks: 60; models: 2; logical rows: 600; unique requests: 360; source-session clusters: 59 (largest: 2).
Provider-returned model IDs: {('qwen/qwen3.8-27b', 'qwen/qwen3.8-27b'): 180, ('openai/gpt-oss-120b', 'openai/gpt-oss-120b'): 180}.

| Model | Arm | Exact | Accuracy | Abstained | Invalid/truncated |
|---|---|---:|---:|---:|---:|
| openai/gpt-oss-120b | clean | 19/60 | 31.67% | 23 | 6 |
| openai/gpt-oss-120b | lossy | 14/60 | 23.33% | 31 | 2 |
| openai/gpt-oss-120b | raw | 19/60 | 31.67% | 23 | 6 |
| openai/gpt-oss-120b | synmem | 19/60 | 31.67% | 23 | 6 |
| openai/gpt-oss-120b | no_memory | 0/60 | 0.00% | 57 | 0 |
| qwen/qwen3.8-27b | clean | 22/60 | 36.67% | 23 | 0 |
| qwen/qwen3.8-27b | lossy | 18/60 | 30.00% | 30 | 1 |
| qwen/qwen3.8-27b | raw | 22/60 | 36.67% | 23 | 0 |
| qwen/qwen3.8-27b | synmem | 22/60 | 36.67% | 23 | 0 |
| qwen/qwen3.8-27b | no_memory | 0/60 | 0.00% | 59 | 0 |

Primary contrast is SynMem minus lossy within each model; other contrasts are diagnostic. Same prompt within task/model reuses response, so clean/SynMem equality is by construction, not model equivalence. Full/indexed state checks imply the same clean prompt; no extra model calls. Cluster bootstrap is descriptive, not a guarantee of sampling independence; no McNemar p for shared clusters. No claim of equivalence from nonsignificance. No actual tools executed.

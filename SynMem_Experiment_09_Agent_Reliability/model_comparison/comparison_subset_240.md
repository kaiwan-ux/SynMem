# Experiment 09 Agent Reliability model comparison

Compared 240 matched trials from GPT-OSS 120B and Qwen 3.8 27B. The full matrix contains 24 scenarios, five faults and four methods. The comparison verified identical target, observed and released maps, retrieval results and prompts across models.

| Method | GPT-OSS correct | Qwen correct | Qwen minus GPT-OSS | 95% scenario-cluster interval | GPT-OSS wrong | Qwen wrong |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| checked_rateless | 48/60 | 48/60 | +0.00 pp | [0.00, 0.00] pp | 0 | 0 |
| synmem_deferred | 48/60 | 48/60 | +0.00 pp | [0.00, 0.00] pp | 0 | 0 |
| unchecked | 12/60 | 12/60 | +0.00 pp | [0.00, 0.00] pp | 36 | 37 |
| checked_full | 48/60 | 48/60 | +0.00 pp | [0.00, 0.00] pp | 0 | 0 |

The 240-trial subset is complete. It uses the first 12 fixed-order scenario blocks, with three scenarios per tool family and three per record-count/RTT combination. The 240 other GPT-OSS matrix trials are outside the matched comparison.

## Completion ceilings

GPT-OSS used 1,024 completion tokens throughout. Qwen used 1,024 for the first 142 checkpointed trials and 1,000 for subsequent trials. Groq required the change for the free-plan credential. Both models used the same prompts, tool schemas and temperature; each used its provider reasoning default.

| Qwen ceiling | API responses | Maximum observed completion tokens | Length finishes | Other invalid outputs |
| ---: | ---: | ---: | ---: | ---: |
| 1024 | 121 | 83 | 0 | 0 |
| 1000 | 83 | 55 | 0 | 0 |

The comparison retains all trial outcomes within the subset, including any refusals or invalid outputs. The two ceiling segments cover different scenarios, so they do not isolate a causal effect of the ceiling. Separate model tables report provider latency.

The interval resamples whole scenarios with all nested faults. Identical outcomes can produce a zero-width interval for this synthetic matrix. The task counts describe these fixed fixtures and these model configurations.

The separate model archives retain all responses, scored outcomes, retrieval data, and recovery cost data. The matched outcome table includes every fault, integrity refusal, no-call, and invalid or truncated outcome.
## Paper-ready result

Across a balanced 12-scenario subset of Experiment 09 Agent Reliability, GPT-OSS 120B and Qwen 3.8 27B each completed 240 matched trials. Each checked recovery method produced 48 correct actions out of 60 for both models and zero wrong actions. Unchecked memory yielded 12 correct actions out of 60 for both models, with 36 wrong actions for GPT-OSS and 37 for Qwen. The Qwen completion ceiling changed from 1,024 to 1,000 after the first 142 trials to fit the provider quota. None of the 204 model responses were truncated, and the maximum observed Qwen completion used 83 tokens. These results describe the selected subset.

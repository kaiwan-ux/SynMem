# Experiment 09 Agent Reliability findings

The full GPT-OSS 120B run completed all 480 trials across 24 scenarios, five fault conditions and four methods. It stored 408 live model responses. The original unit tests, offline local and native smoke runs, and 90-row commitment diagnostic completed.

| Method | Correct actions | Wrong actions | Integrity refusals | Model no-call |
| --- | ---: | ---: | ---: | ---: |
| Unchecked | 24/120 | 72 | 0 | 24 |
| Checked full | 96/120 | 0 | 24 | 0 |
| Checked Rateless IBLT | 96/120 | 0 | 24 | 0 |
| SynMem deferred | 96/120 | 0 | 24 | 0 |

All methods executed the correct action on all 24 clean trials. Each checked method recovered the exact state and executed the correct action on all 72 repairable damage trials. All checked blocked-stale cases withheld memory, while unchecked memory produced 24 wrong actions in that condition. The unchecked model made no call on all 24 deletion trials. There were no scored invalid or truncated outputs.

Each checked arm gained 60 percentage points in paired task completion and reduced wrong actions by 60 percentage points against unchecked. The scenario-cluster bootstrap returned 60 to 60 percentage points for the completion difference because all 24 scenario clusters had the same paired change. The interval describes this fixed synthetic design. The 480 trials share 24 underlying scenarios, and the result is scoped to this model and workload.

Among the 96 matched cases where both methods executed correctly, SynMem deferred reduced framed recovery traffic by a median 97.80% and recovery time by 26.01% against checked full replay. Against checked Rateless IBLT, SynMem deferred used 3.64% more bytes and took 4.45% more recovery time on median paired comparisons. Recovery time excludes provider time. The checked arms had identical action outcomes.

The run resumed after provider errors and quotas with the same model and protocol settings. The transport identifies the application in its User-Agent and spaces request starts by at least 6.25 seconds after the initial rate-limit stop. Waiting happens outside measured trials. Previous checkpoints and raw responses were retained.

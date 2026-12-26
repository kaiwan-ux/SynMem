# Run status

The two unit tests, local smoke (40 trials), native smoke (80 trials), and standalone commitment diagnostic (90 timing rows) completed. Smoke trials used the offline diagnostic consumer.

The GPT-OSS 120B run stopped with 118 of 480 trials checkpointed, including 100 live model responses. Groq returned HTTP 429 for its daily per-organization request limit of 100 and supplied an 864-second Retry-After value. Provider errors are excluded from trial outcomes.

The first request returned HTTP 403 with Cloudflare error 1010. A descriptive SynMem application User-Agent restored API access. After the first 13 rows, the run applied 6.25-second request spacing outside the trial timers to respect Groq's minute limit. Checkpoint resume preserved prior rows after the 403, minute limit and transient connection reset. All prompts, model parameters, scoring and frozen benchmark source were preserved.

The partial tables reflect the completed prefix of the case order. Interpret the complete design only after all 24 scenarios finish.

Resume with the original model, output directory and transport script. Supply SYNMEM_API_KEY through the environment.

The next authorized key added 118 trials and 100 model responses. It reached its own 100-request daily quota with HTTP 429 and an 864-second Retry-After value. The checkpoint at this stop contains 236 of 480 trials and 200 distinct provider response IDs. The run preserved the earlier 118-row prefix.
Use Python UTF-8 mode for analysis and subsequent Windows resume because the checkpoint contains UTF-8 model text.
The third authorized key added 115 trials and 100 model responses. Its daily quota returned HTTP 429 with an 864-second Retry-After value. The checkpoint now has 351 of 480 trials and 300 distinct provider responses.
A later resume using the first authorized key added five trials and two model responses, then stopped at the same daily request limit (HTTP 429, Retry-After 864 seconds). The checkpoint now has 356 trials and 302 distinct provider responses.
The remaining authorized credentials completed the same checkpoint at 480 trials and 408 distinct responses. The full commitment diagnostic completed with 90 timing rows.

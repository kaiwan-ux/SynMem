# Experiment 05 preflight

Seven unit tests passed after allowing Windows temporary SQLite database access. Native sources match E01-E04. The official small split was downloaded with 400 questions and 429 sessions. Source SHA-256 values are recorded in benchmark_raw/download_metadata.json and each frozen dataset.

The original default configuration is preserved in e05_pilot and e05_main. It used 212 tasks with unknown previous-study overlap and an enterprise-only Llama model. The previous 60-task study used a different data revision. Its two source files were verified against the recorded protocol hashes. We excluded 37 current QA IDs that match previous questions exactly and 352 current source IDs matching previous target or included-session source identifiers. The revised sample retains 12 pilot and 200 main tasks, drawn from 300 eligible tasks, with 286 main candidates disjoint from the pilot. Cross-revision matching does not establish exclusion of all earlier development tasks or paraphrases.

Candidate model configuration configs/models_gptoss_qwen.json uses GPT-OSS 120B and Qwen 3.8 27B, distinct model families. Both use low reasoning effort as supported in current Groq documentation. Account-specific access, rate limits and spending remain unverified. No inference calls have been made. Revised plans e05_pilot_gptoss_qwen and e05_main_gptoss_qwen use e05_dataset_excluded. The pilot and main plans contain 72 and 1,200 unique provider calls, respectively, for 120 and 2,000 logical observations.

Offline state recovery completed for all 212 revised tasks. Raw, verified SynMem, full and indexed recovered the exact state on every task. SynMem did not require fallback. Clean, raw and SynMem prompts share one response per model/task. The other two prompts are lossy and no-memory. These memory outcomes do not measure tool-call accuracy.

Remaining work: confirm access to two distinct models and spending authorization, securely supply GROQ_API_KEY, execute revised pilot, audit pilot accuracy and parsing, then execute revised main using identical frozen settings and package completed results.

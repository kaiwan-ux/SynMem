# Qwen 3.8 27B run notes

The Qwen run uses the same 480-trial matrix, 1,024 completion-token ceiling, temperature zero, native function schemas, scoring, and frozen engine as the completed GPT-OSS run. The provider's reasoning default applies to each model.

The first run paused on an input-token-per-minute limit. Subsequent requests were spaced by 10.25 seconds outside measured trials. Successful trials remained checkpointed while the runner retried temporary provider limits and moved between authorized credentials. Some credentials rejected the fixed ceiling because their output-token limit was 1,000.

At the first archived checkpoint Qwen had 141 completed trials and 120 independently verified model responses. GPT-OSS records are stored in their original separate directory. The model comparison uses only matched trial keys and verifies identical retrieval, prompts and snapshots.
After the cooldown, a compatible credential added one response. The newly supplied credential then rejected the 1,024-token ceiling against its 1,000 output-token-per-minute limit without a Retry-After value. The preserved checkpoint has 142 trials and 121 model responses.
The run completed the selected 240-trial comparison subset, stopping at the boundary before any out-of-subset model request. The approved 1,000-token cap applies to the 98 later trials. The original 142-trial prefix is byte-for-byte preserved.

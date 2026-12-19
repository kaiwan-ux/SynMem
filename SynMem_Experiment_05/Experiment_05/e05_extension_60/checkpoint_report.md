# E05 extension checkpoint (incomplete)
The 60-task extension was selected using the original fixed seed, source hashes, 24,000-character cap and prior exclusions. All 60 native recovery plans and prompt hashes were independently replayed. Prior artifacts remain byte-identical. The extension plans 360 unique calls and 600 logical observations. GPT-OSS uses 1024 completion tokens and Qwen 1000, both low reasoning and temperature zero.

Saved 136/360 provider responses: GPT-OSS 67/180; Qwen 69/180. The provider explicitly rejected a Qwen request against its 200,000 tokens-per-day allowance. The account reported a retry interval of 1542 seconds at rejection. All saved responses, model IDs and caps match unique planned keys.

The run was resumed after intermittently unavailable DNS/TCP connections. Transport diagnostics and safe retry wrappers are retained. No partial accuracy or combined estimate is reported.

Resume with the same frozen files and runner. Do not change task IDs, prompts, model settings or token ceilings. Finalize the complete extension through analyze.py and audit_and_combine_extension.py after all 360 unique responses are present.

Second credential session: 268/360 verified responses (136/180 GPT-OSS and 132/180 Qwen). GPT-OSS rejected the next fixed request on its 200,000 tokens-per-day limit. The provider specified a 352-second retry delay. All 268 response identities, caps and archived source hashes passed verification.

Final session completed the remaining 92 calls. The extension is COMPLETE with 360 distinct planned responses, 180 per model. The independent audit passed and the 100-task combined descriptive analysis was generated. Prior checkpoint archives are preserved.

# Reduced Experiment 05 checkpoint
48 total tasks (8 pilot and 40 main), two distinct model families, five logical arms. The prospective 24,000-character clean history/schema/query cap reduces request size. Earlier-study exact-query and source-ID exclusions are applied. The runner only changed its HTTP User-Agent header after a 403 model-list response before inference. Plans were regenerated.

Pilot completed 48/48 unique calls (80 logical rows). Main paused at 4/240 unique calls after HTTP 429 exhausted the configured retry budget. The precise limit was not identified by the runner. Existing responses are saved and verified against the frozen request keys. No pilot rows are pooled into main accuracy. Complete main analysis is pending; resume the identical frozen configuration once provider access is available.

Second authorized session paused again with HTTP 429, 63/240 main responses verified. Pilot remains complete.

Third authorized session reached 200/240 main responses. Paused during a 300-second provider backoff after approaching the quota, at the user's request. All saved keys verified.

Fourth authorized session saved two more Qwen responses and paused on HTTP 429. Main checkpoint now 202/240. The next unfinished request is Qwen for qa_188.

Fifth authorized session paused on HTTP 429. Main checkpoint 218/240, {'openai/gpt-oss-120b': 109, 'qwen/qwen3.8-27b': 109}. All saved request keys verified.

Sixth authorized session paused on HTTP 429. Main checkpoint 224/240, {'openai/gpt-oss-120b': 111, 'qwen/qwen3.8-27b': 113}. All saved request keys verified.

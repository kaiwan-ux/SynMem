# SynMem Experiment 05 — Downstream tool-call accuracy under damaged memory

## Goal and scientific question
Address supervisor comment 4: the original 60-task, one-model study had equal observed accuracy (21/60). This experiment expands the **external benchmark adaptation** to a planned 200 main tasks and 12 pilot tasks, with two distinct language-model families, a fixed matched erasure intervention, no-memory and clean controls, and real SynMem recovery. The result may be positive, negative or neutral. No claim of an improvement is assumed.

Original study used Mem2ActBench; official public implementation/data:
https://github.com/Cantaloupe-M/Mem2ActBench
Paper: https://aclanthology.org/2026.acl-long.370/
Official documented files: Mem2ACTBench_small/qa_dataset.jsonl and Mem2ACTBench_small/Mem2ACT_conversation.jsonl.
This is our adapted evaluation, not the official benchmark score. It does not reproduce the original selector; it isolates memory-state availability by holding history assembly and exposed schemas fixed.

## Before starting
- One computer, Python 3.12 recommended. No network server or GPU needed when using a hosted API.
- Need the public Mem2ActBench data files and access to two actual models. Default model configuration is Groq (GPT-OSS 120B and Llama 3.3 70B), model IDs are configurable and must be available to your account. Check actual quotas, prices and model list before running. Official docs: https://console.groq.com/docs/models and https://console.groq.com/docs/openai.
- Do not paste credentials into chat or code. Runner securely prompts for API key if the environment variable is absent. Only public benchmark history is submitted to configured provider; do not use private chat data. Review public benchmark content and provider terms yourself. No real tool calls or actions are executed. A hosted API may charge money. Runner shows exact unique call count before asking for explicit RUN confirmation. Daily or token limits may require resuming over several days.
- The main experiment fixes 200 tasks, 2 models, 5 logical arms = 2,000 logical observations. Typically around 1,200 actual unique calls (up to 1,600), because identical prompts are reused per task/model. Pilot 12 x 2 x 5 = 120 logical rows, typically 72 unique calls (up to 96). Counts are actual after building the plan; retries can add billed requests. No claim that reuse is independent replication.
- Fixture tests are **not language model results**. No real API calls were made during package testing; the public source data bytes and provider model availability must be verified in your environment.

## Step 1: install plotting and test (in Experiment_05 folder)

    python -m pip install -r requirements-plot.txt
    python -m unittest discover -s tests -v

Linux: use python3 if needed.

## Step 2: Obtain benchmark files
Try:

    python fetch_data.py --out benchmark_raw

The downloader accesses the official public repository's two JSONL files. If it fails (GitHub access, file path, revision or large file), download the repository ZIP from the official GitHub page or use your existing Mem2ActBench copy. Extract it and locate the directory containing both:
- qa_dataset.jsonl
- Mem2ACT_conversation.jsonl

Use the same two files from the same release. Their official small split is described as 400 QA tasks; actual counts are checked in the importer. If automatic download fails, send me the error/first record shapes rather than fabricating data. The importer is based on the documented normalization source format and checked with a structurally matching artificial fixture, not verified against the full remote dataset in this environment.

If you have QA IDs and original source-conversation/session identifiers from the previous 60-task study or earlier development tasks, save them in new text files old_qa_ids.txt and old_source_ids.txt, one ID per line, from the SAME dataset revision. Exclude them with the optional flags below. Source IDs are particularly important because the small split may renumber QA IDs. In the absence of previous IDs an expanded sample can still be studied, but must not be described as independently held out from earlier study. Do not invent IDs.

## Step 3: Prepare and freeze sample
Normal:

    python prepare_benchmark.py --data-dir benchmark_raw --out e05_dataset

If original exclusions available:

    python prepare_benchmark.py --data-dir benchmark_raw --out e05_dataset --exclude-qa old_qa_ids.txt --exclude-sources old_source_ids.txt

For repository ZIP substitute actual Mem2ACTBench_small path for benchmark_raw.

This samples by fixed QA-ID hash order (seed 521217), disjoint source sessions and included source conversation IDs between pilot and main; sharing either within main is recorded as connected clusters. It saves dataset hashes, rejection counts and old overlap status. No model outputs are used for selection. Reject missing source mappings, malformed labels/schemas, short histories (<4 user-led blocks), and clean serialized history+schemas+query over 36,000 characters (character cap is not tokenizer-specific). If fewer than 200 eligible main tasks remain, preparation stops with counts. Do not quietly reduce sample; share diagnostic so we can decide a defensible change BEFORE model calls. For some configurations, 200 may not be feasible; report revised scope explicitly.

## Step 4: Configure two models
Open configs/models.json. Default Groq base URL and model names:
- openai/gpt-oss-120b
- llama-3.3-70b-versatile

Runner checks /models against your account. If one is unavailable, choose another genuinely distinct model family supported by your endpoint; do this before main, document choice. Do not rename the same model to pretend they are different.

With Groq, create/use existing API key in your environment or let the program prompt securely. Default config uses temperature 0, 1,024 completion tokens, sequential requests with 2.1-second wait after each success. GPT-OSS uses reasoning_effort low, configurable; if provider rejects the parameter, change config before pilot main freeze. The pipeline uses JSON text completion, not native tool invocation. Local OpenAI-compatible servers are possible, but configure endpoint/model IDs and test before claiming compatibility. For a non-Groq provider set base_url and api_key_env. Never include literal API key in configuration.

## Step 5: Pilot
First build the plan (no model calls, no charges):

    python run.py --dataset e05_dataset --split pilot --out e05_pilot --plan-only

Review counts, then:

    python run.py --dataset e05_dataset --split pilot --out e05_pilot --resume

Type RUN only after checking endpoint/model availability and quota. This prompts for a key if needed (not recorded). Analyze:

    python analyze.py e05_pilot --plots

If parsing/truncation/provider problems dominate, report pilot results and agree on a prospective prompt/model/cap correction before launching main; do not optimize for favorable accuracy. After any change create a new pilot directory and keep the old one. Pilot and main are disjoint; do not pool them into main accuracy.

## Step 6: Main
Once pilot is acceptable, freeze the same model and prompt settings:

    python run.py --dataset e05_dataset --split main --out e05_main --plan-only
    python run.py --dataset e05_dataset --split main --out e05_main --resume

If rate-limited or interrupted, rerun exactly the second command. Successful responses are saved immediately, and requests already recorded will not be reissued. A request that reached provider but failed before save may be billed again; runner does not promise exactly-once billing. API failures pause the study instead of silently discarding tasks or treating transport errors as wrong answers. Invalid legitimate model responses are scored as failures, not retried. Do not change dataset, engine, script or model configuration while resuming. A partial or corrupt response log must be repaired transparently before analysis.

    python analyze.py e05_main --plots

## Step 7: Package results

    python pack_review.py e05_pilot e05_main --dataset e05_dataset --out e05_review.zip

Upload the resulting ZIP. Includes frozen tasks, plans, raw responses, metadata, outputs and analysis code. This contains public benchmark text and model responses, not keys. Do not include private data. If still blocked at pilot/main, share the existing output directory or relevant error without secrets.

## Design

Primary hypothesis/estimand: within each fixed model, the paired difference in exact proposed tool-call accuracy between SynMem-recovered and lossy history under a single 30% uniform deletion of user-led history blocks. Fault count = nearest integer to 30% (minimum one, never remove all blocks). Seed fixed before inference by task ID, no targeting of required evidence. One deletion mask per task shared by every method and model. Other arm comparisons and difficulty groups descriptive.
The 200 main tasks are the experimental units for a given model; five arms and two models do not produce 2,000 independent tasks. One model decoding per distinct prompt, no claim temperature 0 ensures deterministic provider output.

| Logical arm | History |
|---|---|
| clean | Unmodified authoritative history; positive control. |
| lossy | Random deletion of whole blocks, without recovery. |
| raw | Native raw sparse reconciliation without gating/fallback (unsafe baseline used only in offline simulation). |
| synmem | Actual native verified recovery (sparse + full ledger fallback). |
| no_memory | Empty history, same current query and schema list. |

Full ledger and indexed recovery checked at state level using original engine, and their history is asserted equal to clean and SynMem before inference. All these clean-equivalent conditions share the exact same prompt and response, not multiple independent model observations. Identical raw/lossy prompts are also shared. Do NOT claim SynMem improves model reasoning vs complete-memory controls: the clean equivalence is constructed by full-history recovery and response reuse.

History is composed of full source sessions corresponding to official source-conversation IDs. This uses annotated source mappings (oracle source selection), not an end-to-end retrieval system. No gold labels, grounding annotations, QA IDs, split names or arm labels sent as explicit prompt metadata. Candidate tool set includes target schema and three other schema distractors chosen by fixed hashes. Target schema inclusion is label-assisted, so results are a conditional four-tool selection/grounding evaluation, not open tool-pool retrieval. Schema order shuffled deterministically, same across arms. All history blocks in selected sessions assembled chronologically in source file order. No retrieval/reranking, no model-dependent truncation, no changes to selector during main. Basic character cap applied before damage, not a guarantee of exact tokenizer budget. If API rejects prompt size, report and adjust before a fresh main run. No claims of realistic faults, execution success, formal equivalence or production agent generalization.

Native source hashes match previous experiments (E01–E04) and unchanged files bundled. The independent oracle produces expected canonical history dictionary; model receives only assembled candidate prompt. Exactness and fallback are checked before calls. A verified memory state does not guarantee a correct tool proposal.

### Scoring
- Strict JSON object with exactly name and arguments. One JSON code fence accepted; extra prose, duplicate keys, non-object args, NaN, truncation or unknown tool counted separately as failures.
- Exact: correct name and complete normalized argument object; keys order-independent, arrays order-sensitive, strings and JSON types strict (1 vs 1.0 distinguished). No semantic fuzzy grading or LLM judge.
- ABSTAIN with empty arguments recorded as abstention; not counted as correct because benchmark target is a call. This may be preferable to guessing but is not proof of action safety.
- Distinct tool-name and argument correctness recorded; answer alternatives not annotated by benchmark may be scored wrong. No tool execution, actual task success is unmeasured.
- Within-model paired counts: both correct, SynMem-only, other-only, neither. Difference in percentage points, source-session connected-cluster percentile bootstrap (5,000 draws, seed 52121; omitted if fewer than 10 clusters). Exact McNemar exploratory p only if every cluster is a singleton, not proof of independence. Two models reported separately, no pooled model significance claim. No equivalence from nonsignificance. Primary contrast only SynMem vs lossy; no assumption improvement. Avoid significance claims without multiplicity correction, sufficient independent units and stated assumptions.

### Outputs
run_metadata.json (frozen config, provider plan, source hashes), plan.jsonl (per-arm prompt hashes, recovered state metrics, gold held offline), responses.jsonl (actual responses and model metadata), raw_scores.csv, model_summary.csv, paired_comparison.csv, memory_summary.csv, level_summary.csv, analysis_report.md, accuracy_by_model.png/svg, paired_effect.png/svg. Provider tokens counted on unique calls only, not logical-arm rows. Graphs show descriptive exact-call performance and paired primary effect.

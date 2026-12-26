# E9-Agent — end-to-end persistent agent reliability

This is a new experiment with a different purpose from the earlier E9 slot-recovery pilot. It uses unchanged E8 recovery methods and adds a functioning SQLite tool agent with full-text retrieval and actual writes to a fictional tool database. Scripted memory updates occur in two prior sessions; a live model makes the decision in a third session. It is not a LangGraph benchmark.

## Research question
When prior-session memory is missing, stale or corrupted, does a checked snapshot improve the correctness of actions a persistent agent executes? When a required record is unavailable, how often does integrity checking withhold memory? How much latency and communication does each repair route cost?

## Requirements
- Python 3.10+ (3.12 recommended), standard library with SQLite FTS5. No Python package installation required.
- The Google Go compiler 1.21+ from https://go.dev/dl/; network access on first build to resolve pinned siphash dependency. Do not substitute a Python imitation for the native rateless codec.
- A model endpoint supporting OpenAI-compatible chat completions and native function tool calls. Use your own API key. Model choices must stay fixed across the arms.

## Simple instructions
Extract the ZIP, open a terminal in this folder and run:

    python -m unittest -v test_agent
    python run.py --mode local-smoke --out local_test
    python analyze.py --out local_test
    python prepare.py
    python run.py --mode native-smoke --out native_test
    python analyze.py --out native_test

Local smoke uses unchecked and checked full recovery. Native smoke uses all four methods. Both use a deterministic diagnostic consumer and never call an API. Neither is research evidence. The prepare script validates source, runs Go tests and bridge conformance, and records hashes. Resolve native setup errors before proceeding.

Set the API key in your own terminal. Do not paste the key into a script or the result archive.

PowerShell (Windows):

    $env:SYNMEM_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Enter API key" -AsSecureString)).Password
    $env:SYNMEM_API_BASE = "https://api.groq.com/openai/v1"

Bash (Linux):

    read -rs -p "API key: " SYNMEM_API_KEY; echo
    export SYNMEM_API_KEY
    export SYNMEM_API_BASE="https://api.groq.com/openai/v1"

If using a different authorized OpenAI-compatible endpoint, change the base URL and choose a tool-capable model available there. The example below uses the GPT-OSS model from E5, provided your endpoint still offers it. Full mode requires an explicit model name.

    python run.py --mode full --model openai/gpt-oss-120b --out full_gptoss
    python analyze.py --out full_gptoss --pack

If you see HTTP 429, a timeout or another provider failure, let the run stop. After resolving the error, use the same command with --resume appended. Every trial is checkpointed. Do not change model, code, machine or configuration when resuming. If the provider supplied a response but the connection failed, a repeated request may consume additional quota.

For a second model, choose another provider-supported tool-capable model and use another output directory. Keep all other settings unchanged. Present each model separately.

After a full run, send the archive printed by analyze.py --pack. A successful full run should show 480/480 trial rows, plus 90 separate commitment timing rows and a toy-collision check. Do not send your key. If a run cannot finish, share the incomplete archive and the error code.

## Time and API usage
- Local smoke: 40 executions, usually seconds to one minute.
- Native smoke: 80 executions, typically under a few minutes after building.
- Native build: often 1–5 minutes with a functional toolchain; longer for first-time download.
- One full model: 24 scenario blocks × 5 fault modes × 4 recovery arms = 480 executions. With expected checked declines for all 24 blocked-stale cases, 408 API requests (one per release). Other refusals reduce the count. Calls are sequential and billed by your provider. At 2–8 seconds per request, API time alone is about 14–55 minutes. Budget 20–75 minutes overall assuming no rate limit. Rate limits may extend this substantially. The actual ETA is printed after each row.
- Two models: approximately double the calls and time. Run one first; a second strengthens generalizability.
- Strong commitment diagnostic can also run independently: python run.py --commitment-only --out commitment_test.

## Results
overall.csv: exact/wrong states, task completion, executed correct/wrong actions, integrity refusals, model no-call/invalid outputs, retrieval success, traffic, median/p95 times.
by_fault.csv and by_size_rtt.csv: disaggregated results.
paired.csv: matched action outcomes and descriptive scenario-cluster bootstrap interval for success change.
checked_paired.csv: costs conditional on both methods executing correctly.
trials.jsonl: retrieved evidence, model response and tool receipt, hashes, per-RPC traffic and timing.
metadata.json: model, protocol, source, build, machine and completion details.
commitment.json and commitment_trials.csv: independent commitment diagnostic.
The archive contains only result files, not credentials.

Report recovery stage latency separately from provider latency. Include outcome counts alongside costs. Checked methods share the original release predicate. Strong commitment is a separate diagnostic and does not change the main gate.

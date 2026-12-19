# Reproducibility guide

## Environment and artifact checks

Recorded host: Windows 10 Pro 10.0.19045, Intel Core i7-7600U (2 cores, 4 logical CPUs), 16 GiB installed RAM, Micron 1100 NTFS SSD, Balanced power plan. Python 3.12.4, SQLite 3.45.3, matplotlib 3.11.1 were used on the Windows client. E03 two-host server used Linux, Python 3.12.3 and SQLite 3.45.1. Full per-run metadata includes the actual configs and source identities. Windows or Linux with Python 3.10+ and a local SQLite-compatible filesystem can run the harnesses; Python 3.12 is recommended. Timing and provider output can differ across runs.

From the cloned repository root:

```bash
python -m venv .venv
# Linux/macOS:
# source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -c "import sqlite3,sys,matplotlib; print(sys.version, sqlite3.sqlite_version, matplotlib.__version__)"
python verify_release.py
python verify_release.py --deep
```

The default verifier checks the SHA-256 inventory and engine lineage. The deep check runs the experiment unit tests and existing archive audits without model calls. It also verifies E05 selection, recovery plan replay and response scoring. The E06 structural audit is run on temporary copies, so original archived rows remain untouched. Deep checks require local TCP sockets and temporary SQLite write access. Figures already accompany all archived complete runs. Dependencies for core numerical scripts are Python's standard library; matplotlib is for graph regeneration.

**Choose new output folder names** for fresh runs. The commands below use a repro_ prefix. Archive folders are the original measured data. Each command sequence starts from the specified experiment subdirectory under the repository root, with the virtual environment active. On systems where Python is named python3, substitute that command. Do not use elevated privileges for normal SQLite or local TCP execution. Resource needs are highest for E02 and E03 100,000-record runs and the E06 large-state workload.

## E01 — release safety

Directory: SynMem_Experiment_01/Experiment_01

```bash
python -m unittest discover -s tests -v
python audit_results.py e01_pilot e01_main

python experiment.py --config configs/pilot.json --adapter adapters.project --out repro_pilot
python analyze.py repro_pilot --plots
python experiment.py --config configs/main.json --adapter adapters.project --out repro_main
python analyze.py repro_main --plots
python audit_results.py repro_pilot repro_main
```

The completed adapter imports the original native engine from the shared source paths and uses the harness authority fixture. A fresh synthetic demonstration can be run with the documented adapters.demo and --demo flags; it is excluded from measured results. See integration_notes.md for actual policy behavior and byte/timing limits. The original reviewed source metadata remains USER_ADAPTER_UNVALIDATED pending independent review.

## E02 — native SQLite scalability

Directory: SynMem_Experiment_02/Experiment_02

```bash
python -m unittest discover -s tests -v
python audit_e02.py e02_pilot_valid e02_main

python run_experiment.py --project-root ../.. --config configs/pilot.json --out repro_pilot --memory
python analyze.py repro_pilot --plots
python run_experiment.py --project-root ../.. --config configs/main.json --out repro_main --memory
python analyze.py repro_main --plots
python extra_panels.py repro_main
python audit_e02.py repro_pilot repro_main
```

The initially failed e02_pilot remains archived separately; use e02_pilot_valid for primary validation. The optional stress configuration requires one million records and was deferred on available-memory grounds. Only execute it on hardware with sufficient headroom; do not treat that optional configuration as completed here.

## E03 — TCP transport

Directory: SynMem_Experiment_03/Experiment_03

```bash
python -m unittest discover -s tests -v
python audit_e03.py e03_loopback_pilot e03_loopback_main e03_loopback_large
python audit_lan_pilot.py e03_lan_pilot e03_lan_validation

python run_local.py pilot repro_loopback_pilot
python analyze.py repro_loopback_pilot --plots
python run_local.py main repro_loopback_main
python analyze.py repro_loopback_main --plots
python run_local.py large_optional repro_loopback_large
python analyze.py repro_loopback_large --plots
```

The local launcher generates a fresh in-process secret and uses an ephemeral localhost port. The two-host experiment requires a second authorized computer on a private network. Clone the same repository on both computers, use identical configuration files and the same fresh lab token in their process environments as E03_TOKEN (see original README for secure token generation). Use the actual private authority IPv4 address for the new network.

On the authority (run once for the pilot, then restart for lan_validation; use the same config as the client):

```bash
python server.py --project-root ../.. --config configs/pilot.json --host <SERVER_PRIVATE_IPV4>
```

On the client (replace address; after TCP connection is confirmed):

```bash
python client.py --project-root ../.. --config configs/pilot.json --host <SERVER_PRIVATE_IPV4> --deployment lan --out repro_lan_pilot
python analyze.py repro_lan_pilot --plots
```

After successful pilot, stop the first server and start:

```bash
python server.py --project-root ../.. --config configs/lan_validation.json --host <SERVER_PRIVATE_IPV4>
```

Then on the client:

```bash
python client.py --project-root ../.. --config configs/lan_validation.json --host <SERVER_PRIVATE_IPV4> --deployment lan --out repro_lan_validation
python analyze.py repro_lan_validation --plots
```

The stored LAN audit script checks the historic host addresses and identities; use the standard analysis on fresh LAN results and verify their recorded actual identities, source hashes, framed bytes, paired coverage and calibration. No lab tokens are archived. Use an isolated network, never expose the synthetic server to public traffic, and stop it after the experiment.

## E04 — controlled concurrent update schedules

Directory: SynMem_Experiment_04/Experiment_04

```bash
python -m unittest discover -s tests -v
python run.py --project-root ../.. --config configs/pilot.json --out repro_pilot
python analyze.py repro_pilot --plots
python run.py --project-root ../.. --config configs/main.json --out repro_main
python analyze.py repro_main --plots
```

The analyzer checks schedule, outcome, writer commit, epoch, and conflict coverage. It creates separate summaries of method/policy, workload stratum and schedule. The archived e04_main contains 1,134 reader rows, and the separate writer_conflicts.csv has 30 cases. Wrapper results should be described as proposed extensions to native recovery.

## E05 — external benchmark adaptation

Directory: SynMem_Experiment_05/Experiment_05

The final study is the reduced 8-pilot/40-main sample and its 60-task extension, not the preliminary 200-task plan in the original README. All public input data, frozen tasks and exact prompts are present. The original archived Qwen protocol amendment documents the provider ceiling change. Use this command sequence for no-API verification:

```bash
python -m unittest discover -s tests -v
python verify_e05_selection.py
```

For fresh offline preparation, use the original fixed sampling seed 521217, 24,000-character cap and earlier-study exclusions:

```bash
python prepare_benchmark.py --data-dir benchmark_raw --out repro_dataset --exclude-qa old_qa_ids.txt --exclude-sources old_source_ids.txt --pilot-n 8 --main-n 40 --max-chars 24000
python verify_e05_selection.py --write-extension repro_extension_dataset
```

The selection verifier deterministically rebuilds both samples and validates exact task-file hashes. When writing the new extension dataset, it reconstructs the exclusion set from the archived 48 tasks and original lists and writes the verified 60-task content and frozen metadata. The original data hashes are recorded in download_metadata.json; to independently fetch the public source use fetch_data.py with a new output folder and verify hashes before use. If upstream changes, the included data bytes remain the measured revision.

The following fresh plan-only commands perform native state recovery and freeze prompts without provider calls. Token ceiling settings here are fixed at the final accepted extension limits, 1,024 for GPT-OSS and 1,000 for Qwen. The historical original 40-task Qwen run used mixed ceilings as archived. Fresh runs with the extension limits reproduce the final study design with that explicit methodological difference in the first cohort.

```bash
python run_extension_60.py --dataset repro_dataset --split pilot --out repro_pilot --models configs/models_extension_60.json --plan-only --project-root ../..
python run_extension_60.py --dataset repro_dataset --split main --out repro_main --models configs/models_extension_60.json --plan-only --project-root ../..
python run_extension_60.py --dataset repro_extension_dataset --split main --out repro_extension --models configs/models_extension_60.json --plan-only --project-root ../..
```

Before spending on model calls, check actual account/model availability, pricing and quota in the [Groq console](https://console.groq.com/). Set GROQ_API_KEY in the process environment securely, or use the runner's private prompt. Do not put a credential in configuration, command history, committed files or result archives. Model responses are saved immediately and reused for identical prompts. Resume each frozen plan using exactly its command above but replace --plan-only with --resume; after confirming the planned request count type RUN at the prompt. All failed legitimate model answers remain scores. The runner pauses for exhausted daily limits or unrecoverable transport errors. Resume with the same files after quota resets or connectivity is restored.

```bash
python analyze.py repro_pilot --plots
python analyze.py repro_main --plots
python analyze.py repro_extension --plots
```

Archive reproduction of the completed results uses the committed response records. The actual 100-task combined audit and analysis is in audit_and_combine_extension.py and original scoring code in analyze.py. This script verifies the original 40-task archive hashes, replays native memory states and recomputes source-session clusters, scores and paired bootstrap summaries. It writes combined outputs to e05_extension_60; execute it only on a scratch copy if you wish to regenerate the archived analysis. The deep verifier independently checks existing outputs without overwriting the measured archives.

The 60-task extension runner is a separate copy of the original runner, with frozen per-model token ceilings and explicit error diagnostics. Its transport retry helpers use the same underlying requests and preserve experiment records. They are included for full provenance. Historical API pauses, protocol amendment and actual effective ceilings are archived.

## E06 — adaptive-manifest policy

Directory: SynMem_Experiment_06/Experiment_06

```bash
python -m unittest discover -s tests -v
python audit_summaries.py

python run.py --config configs/smoke.json --out repro_smoke
python audit.py repro_smoke
python analyze.py repro_smoke
python run.py --config configs/pilot.json --out repro_pilot
python audit.py repro_pilot
python analyze.py repro_pilot
python run.py --config configs/main.json --out repro_main
python audit.py repro_main
python analyze.py repro_main
python run.py --config configs/large.json --out repro_large
python audit.py repro_large
python analyze.py repro_large
```

The README's 7, 16, 220 and 18 matched-case counts correspond to 42, 96, 1,320 and 108 method executions. Keep large's 256-byte values separate from the 1,024-byte main. Use a trusted localhost and local disk. The runner supports --resume with the exact same configuration and environment identity; preserve execution-error logs. The supplied pack_results.py creates the experiment archive after audits. This publication instead includes its raw files directly, with a repository-level checksum inventory.

## Analysis interpretation

Report actual denominators, failures/refusals and exception logs for each workload. Use matched cost ratios within fixed strata. Distinguish logical SQL bytes from application-framed TCP bytes, added RTT from two-host LAN, consistency from freshness, and state restoration from tool-call correctness. E05's source-cluster bootstrap intervals are descriptive; reused prompts are shared responses. Timing, API response content and provider limits may differ on a repeat. Historical results should never be replaced with fresh measurements.

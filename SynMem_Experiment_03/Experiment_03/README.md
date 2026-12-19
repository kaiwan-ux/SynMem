# SynMem Experiment 03 — Real TCP Network Recovery and Cost Sensitivity

**Status:** Integration-ready benchmark, not yet a genuine SynMem run. The E01/E02 engine hashes and verified native recovery interface are reused. The engine itself was not provided in the E02 review archive. Five harness tests and a separate 36-row end-to-end TCP fixture test passed. Fixture results are not scientific evidence and are not shipped.

## Research question

Under which combinations of state size, identifier difference, transport delay and bandwidth does verified sparse recovery reduce *actual application traffic* and end-to-end latency compared with exact full recovery and a strong identifier-manifest alternative? Is sequential sparse RPC recovery slower under RTT even when it transfers much less data?

E02 found at N=100K, d=8 that SynMem substantially reduced logical SQL bytes; at d=128 it fell back and manifest+fetch was preferable. E03 tests the transport implications rather than assuming SQL bytes equal network bytes.

## Compared recovery methods

| Identifier | Method |
|---|---|
| synmem_native | Original E01/E02 DurableStore.recover(...,"verified"), each native supported SQL read maps to one framed RPC |
| verified_full_native | Original "scan" mode, direct acceptance when applicable or ledger reconstruction |
| verified_index_native | Original "indexed" mode |
| manifest_seq | E02 full current-ID manifest and per-ID selective fetch; equivalent independent gate; sequential RPCs |
| manifest_batch | Optimized full-ID manifest + epoch/certificate in one RPC, all missing payloads in a second RPC (if required); same gate |
| inventory_batch | Single RPC returning complete current record map and accepted tuple; client applies equivalent gate |

The first four preserve the local E02 calls over a fixed-operation TCP bridge. The final two are explicit optimized reference protocols. Native SynMem in this package is **sequential**, not the original paper's checkpoint negotiation protocol or a batched SynMem implementation. Compare to sequential manifest to isolate the benefit of reduced inventory volume; compare to batched alternatives to expose the cost of extra network round trips. Do not claim this benchmark establishes the best possible SynMem network performance. A source-audited batched SynMem extension can be evaluated separately, if needed, after examining the original decoder and remote protocol. Do not silently substitute algorithms.

All methods must exactly match the same independent target. The server retains one committed snapshot with paused writes. The manifest point lookup is indexed (adds a temporary index to the same shared database if needed). No permanent project database is modified.

## Experiment counts

- Pilot: 160 records, 256-byte value payload, d=0/8/64, unshaped and 20 ms added RTT/10 Mbps pacing; 6 scenarios x 6 methods x 1 seed = **36 primary trials**.
- Main: 26 scenarios x 6 methods x 3 matched seeds = **468 primary trials**. Includes 180 unshaped trials and 288 application-controlled trials. Setup, warm-up and calibration are outside these counts.
- Optional large-state LAN: 100K records, 1 KB payload, d=8/128, unshaped; 36 trials. Run only after main, if hardware permits. Not required for E03.

Main unshaped: 1K and 10K records, 1 KB payloads, d=0/8/32/128; plus 10K records with 4 KB payload and d=8/128.
Main controlled profiles: 1K and 10K records, 1 KB payload, d=8/128, added RTT 20/80 ms (no pacing) and 20 ms with 10/100 Mbps per-direction pacing. Workloads are deliberately limited to avoid making the 16 GiB E02 laptop run hundreds of very large transfers. Repeated deterministic faults are not independent production observations.

## Security and deployment requirements

Use only synthetic test data and a trusted isolated/private network with machines you control. Default bind is 127.0.0.1. Do not expose the port to the internet, public Wi-Fi or production systems. The shared token is a plaintext lab access check, **not encrypted/authenticated transport or a security guarantee**. No SQL strings from the client are executed: server allows fixed read operations and a bounded synthetic setup. Restrict local firewall scope to the other authorized private-network machine, if needed. Do not disable all firewall protections. Stop the server after use. Remove any temporary rule you created.

Both machines need the same original project source and Python environment. The root must contain:
- synmem_experiments/v2/engine.py
- synmem_experiments/prototype.py
- synmem_paper/evidence/implementation/syndrome.py

Client and server verify exact SHA-256 matches; compare against E01/E02. Document any intentional code differences before using --allow-source-change. Never bypass source-change checks simply to obtain a successful run.

### Step 1: harness tests

Open a terminal in extracted Experiment_03 on the client:
```powershell
python -m unittest discover -s tests -v
```

### Step 2: mandatory localhost pilot

Set a private random token on both terminals. Generate it on one machine using:
```powershell
python -c "import secrets; print(secrets.token_hex(16))"
```
Set the same value in both terminal environments (do not include this value in any results archive):
```powershell
$env:E03_TOKEN = "REPLACE_WITH_YOUR_GENERATED_PRIVATE_TOKEN"
```
For Linux/macOS use `export E03_TOKEN='your-private-token'`.

Terminal A — server, using original project root (E02 used F:/continummm; adapt actual path):
```powershell
python server.py --project-root "F:/continummm" --config configs/pilot.json
```

Terminal B — client:
```powershell
python client.py --project-root "F:/continummm" --config configs/pilot.json --deployment loopback --out e03_loopback_pilot
python analyze.py e03_loopback_pilot
```

Check all 36 exact returns and zero unexpected errors. Inspect matched counts, RPC round counts, bytes and calibration. If any wrong release, refusal or error occurs, stop and provide traceback, server terminal output (without token) and partial run folder. Failed runs are labelled INCOMPLETE. Use a fresh output directory after a fix.

### Step 3: genuine two-machine LAN pilot

Copy Experiment_03 and the identical original project to a second machine you control. Both machines must be on the same trusted private network. Use their actual private LAN IPv4 addresses (Windows: `ipconfig`; Linux: `ip addr`). Host A runs the authority; Host B runs client. Set the same private token environment variable independently on both. Replace the example IP with Host A's actual authorized private address.

Server (Host A; pilot configuration):
```powershell
python server.py --project-root "C:/path/to/SynMemProject" --config configs/pilot.json --host 192.168.1.10
```
Client (Host B):
```powershell
python client.py --project-root "C:/path/to/SynMemProject" --config configs/pilot.json --host 192.168.1.10 --deployment lan --out e03_lan_pilot
python analyze.py e03_lan_pilot
```
Client rejects loopback or matching host identities under the LAN label. This guard is not proof of physical separation (VMs can also differ), so fill in network_environment.md to document actual topology. Record whether physical machines, separate VMs, Ethernet or Wi-Fi. If no second machine is available, run loopback and report that the requested real-network validation remains unresolved.

### Step 4: main LAN experiment

After both pilots are accepted, stop the pilot server with Ctrl+C, restart with main config, and use fresh output paths. Use same topology, machines, source versions and power settings for all methods.

Host A:
```powershell
python server.py --project-root "C:/path/to/SynMemProject" --config configs/main.json --host 192.168.1.10
```
Host B:
```powershell
python client.py --project-root "C:/path/to/SynMemProject" --config configs/main.json --host 192.168.1.10 --deployment lan --out e03_lan_main
python -m pip install -r requirements-plot.txt
python analyze.py e03_lan_main --plots
```
Budget time for the controlled bandwidth runs; the benchmark intentionally sends actual bytes through TCP instead of deriving a predicted latency offline. All trials are streamed to CSV; if stopped, partial results are labelled INCOMPLETE. Optional repeat on different physical media separately, do not pool. Optional large state: restart server with configs/large_optional.json and client with same file; use different output folder.

## What is measured

- Actual bytes accepted by client socket send / received by recv during recovery: request and response frame headers (4-byte lengths), JSON UTF-8, escaped record bodies, descriptors, base64 binary metadata, response status and server work timing. Total = tx+rx. No compression. Excludes IP/TCP headers, retransmissions, ACKs, connect handshake, auth hello, setup, calibration and warmup. This is **framed application TCP bytes**, not Ethernet/Wi-Fi wire utilization.
- End-to-end recovery latency: time from immediately before native or batch recovery to returned candidate, including client computation, RPCs, server SQL, serialization, transport and validation. Oracle verification and cache fault generation happen outside the timer. Each trial uses a pre-connected fresh TCP session; connection/auth cost excluded. Warm-up performed before measured workloads. TCP_NODELAY enabled for both peers.
- RPC round count: number of request/response invocations. Server work time is sum of handling elapsed times returned in responses, excluding response encoding, pacing and send. Do not derive exact network time by subtraction.
- unshaped profile: genuine TCP under actual observed network conditions. Other profiles add **application-level** half-delay before each direction's send and per-direction pacing (decimal Mbps), not OS packet-level shaping or a physical wide-area network. Calibration records three small RPC RTT probes and a 256 KiB bulk response for each profile and setup group. Report measured ping/probe timings separately from nominal added RTT and pacing. Background network variation is uncontrolled.
- Fresh stable committed snapshot, no concurrent updates. Actual remote checkpoint negotiation, network security, adversarial replay, loss/reordering, WAN and multi-client throughput not evaluated. No TLS. E04 handles concurrency separately.

## Send back for review

Zip e03_loopback_pilot, e03_lan_pilot, e03_lan_main (when completed), network_environment.md, and any optional large-state folder. Include raw_trials.csv, run_metadata.json, setups.jsonl, calibration.jsonl, stratum_summary.csv, paired_comparison.csv, analysis_report.md and SVG/PNG graphs. Preserve failures, exclude tokens. Include original engine and remote protocol source files or commit reference if possible for independent reproducibility. I will audit exactness, bytes, round counts, paired medians, calibration, sparse vs overload behaviour and conditions where SynMem is or is not preferable. Three matched repeats support descriptive comparisons, not reliable production tail latency or equivalence.

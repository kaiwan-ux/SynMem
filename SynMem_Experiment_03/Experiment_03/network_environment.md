# Experiment 03 environment

Both processes ran on one Lenovo 20JES0AJ00 with an Intel Core i7-7600U (2 cores, 4 threads), 16 GiB RAM, Windows 10 Pro 19045, Python 3.12.4 and SQLite 3.45.3. The F: volume is NTFS on a Micron 1100 SSD. Balanced power mode was active. Background activity was uncontrolled.

The client and authority communicated over IPv4 TCP at 127.0.0.1. The user chose same-computer testing. No physical LAN, Ethernet or Wi-Fi link participated. No two-host runs were attempted. The launcher run_local.py creates the supplied server and handler on a loopback-only ephemeral port and runs client.py in a separate process. It uses a fresh in-memory secret per run, shuts down the listener and removes temporary SQLite databases under Experiment_03. No firewall changes were made.

The 36-trial pilot and 468-trial main run completed. The supplied configurations and recovery engine were unchanged. The three SHA-256 digests in each run_metadata.json matched E01 and E02 on both sides. No Git commit was available. See audit_results.txt for checks against raw data.

## Main calibration

| Profile | Median of per-setup ping medians (ms) | Median 256 KiB probe (ms) |
|---|---:|---:|
| Unshaped | 0.217 | 2.225 |
| 20 ms added | 21.629 | 27.167 |
| 80 ms added | 81.672 | 92.389 |
| 20 ms added, 10 Mbps | 22.056 | 235.384 |
| 20 ms added, 100 Mbps | 21.325 | 46.088 |

Added delay and pacing are application controls. The unshaped path had no imposed delay or throughput limit. Each setup and profile used three ping samples and one bulk response. Raw calibration and connection details are in calibration.jsonl.
The optional 100,000-record loopback run completed all 36 trials unshaped. No recovery failures occurred. All three servers shut down after their respective runs.

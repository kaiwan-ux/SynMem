# Two-host LAN validation
Windows client 192.168.18.79 connected to Linux authority 192.168.18.115:8765 over unshaped TCP. Both setup calibrations confirmed distinct host IDs and matching engine hashes. See calibration.jsonl for platform, versions and probes. Physical link speed and background traffic were uncontrolled.

All 72 trials returned exact targets. Each of four scenarios used six methods and three matched repetitions. SynMem used nine RPCs for eight deletions and fell back to full recovery in all six trials with 128 deletions. At 10,000 records, median framed application traffic rose from 11,120 to 11,203,241 bytes. Use paired_comparison.csv for within-seed ratios and stratum_summary.csv for individual method medians. Three repeats support descriptive comparisons only.

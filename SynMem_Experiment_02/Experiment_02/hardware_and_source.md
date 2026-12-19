# E02 reproducibility record

- Local project F:/continummm. No Git commit available. All three source SHA-256 values match E01. See run_metadata.json for exact hashes.
- Intel Core i7-7600U at 2.80 GHz, 2 physical cores and 4 logical processors. 16 GiB RAM (15.85 GiB OS-visible).
- F: NTFS on Micron_1100_MTFDDAV256TBN SSD. Approximately 5.02 GiB free before the valid pilot.
- Windows 10 Pro 10.0.19045, Balanced power plan. Background activity uncontrolled. Warm local caches with one warm-up per method per setup.
- Python 3.12.4, SQLite 3.45.3, matplotlib 3.11.1. Temporary databases under each run directory on F:. Native engine unchanged.
- Pilot and main use supplied configs with --memory. Only seed 0 uses an additional traced call. SQL result bytes measure logical returned values. Each database has a single snapshot and a paused writer.
- Initial sandboxed pilot failed opening its temporary SQLite database before any trial. It is preserved separately as e02_pilot and excluded. The approved rerun in e02_pilot_valid passed all 96 cases across four methods (24 matched groups), including timed, metered and seed-zero memory agreement. All four query plans used the temporary key index. SynMem fell back four times at difference 64.
- Recheck from Experiment_02 with python audit_e02.py e02_pilot_valid e02_main after analysis. The audit checks hashes, matched cases, query shapes, counts, byte totals, memory sample coverage, fallback and paired medians.
- Main completed 1,400 exact returns in 350 matched groups. All 10 database setups used indexed lookups. The audit verified all 150 paired summaries. No engine, workload or configuration edits.
- Optional stress deferred per README capacity guidance. Available physical memory after main was 2,615,232 KiB (2.49 GiB). Separate 100,000-record, 256-byte probes peaked at 226,283,520 bytes during setup and 283,533,312 bytes during traced SynMem recovery for 64 deletions. A rough 10x working-set projection is 2.64 GiB with tracing, leaving no safe headroom. This is a capacity estimate only. The probes are excluded from results.

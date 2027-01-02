# Validation performed before delivery

Local environment: Python 3.12.16, SQLite via Python standard library, Linux workspace.

- All 11 unit/diagnostic tests passed (approximately 0.22 s).
- Final smoke run: 12/12 policy runs, 2 complete matched blocks, 216 action opportunities. The analyzer verified completeness, matching schedules, oracle identity, refusal/action consistency, and whole-state equality on release. CSV outputs and both vector PDF charts were generated successfully.
- Representative 4,096-record mixed-fault 72-step run on the packaging machine (not an experimental finding): Whole state 8.84 s, Direct 0.06 s, Periodic 0.65 s wall clock. These are illustrative execution-time measurements, not a measured network benchmark.
- Full-mode design enumerates 768 unique policy runs (55,296 opportunities). Full benchmark has NOT been run. Smoke records are not included as paper evidence.
- The unit fixture with a current selected record and unseen higher-priority override tests a known failure mechanism; do not count it as empirical evidence.

Dependencies: Python standard library only for execution and CSV analysis; matplotlib optional for plots. No internet or API credentials required.

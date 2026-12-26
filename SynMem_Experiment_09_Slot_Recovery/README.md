# SynMem E09 | Final algorithm experiment

This E09 is the algorithm study, separate from the previously discussed, unrun tool-execution extension. It leaves E1–E8 unchanged. Candidate name in output: residual. Read PROTOCOL.md before starting.

## Windows quick start

1. Extract the whole archive to a short writable folder such as C:\SynMem09. Use the same working terminal and compiler environment as E8. Open the directory containing pipeline.py. The preceding native run used 64-bit Python 3.12, Go 1.27, CMake 3.31, Ninja and MSYS2 UCRT64 g++. If necessary add C:\msys64\ucrt64\bin to your terminal PATH. Check python --version, go version, cmake --version and g++ --version. Go 1.21+ and Python 3.10+ are required. No GPU, paid API, or external database.
2. Run the native integration check once:

    python pipeline.py --smoke

3. After SUCCESS run the full registered study once, on AC power without heavy background jobs:

    python pipeline.py

4. Return the new e09_review_*_complete.zip in this folder. A completed archive includes the audit, source, trial rows, method outcomes, summaries and an automatic research decision. A negative scientific outcome still produces a complete archive. For build or runtime failures send e09_review_*_incomplete.zip. Never treat a smoke run as evidence. Do not change parameters or select the best of repeated full runs.

Allow several hours if needed. Logs show progress after each case. Keep your computer awake. Interrupted runs have no automatic resume. A fresh invocation creates a new timestamp. Record any failed attempt and reason for restarting. Logs can include local build paths. Inspect before public posting.

Minisketch is bundled as the E8 source archive with its upstream license. The Go codec and bridge are bundled too. The Go module cache may require internet for the pinned siphash dependency. CMake/CTest and Go tests are mandatory for native runs. No pip libraries required. On Linux substitute python3 if needed. Development only: python pipeline.py --local-smoke exercises eight non-native arms. An unavailable codec cannot silently become a full result.

## Inspect the evidence

- slot.py contains the proposed decoder, summaries and controls. core.py extends the E8 loopback RPC service. study.py controls faults and executes paired trials.
- results/summary.md and audit.json give the decision. comparison.csv reports primary and separate diagnostic groups. paired.csv preserves pairwise differences. strata.csv reports per-condition medians. recovery.jsonl contains step counts, exact state checks, method order, RPC details and outcomes. Level tuples are [partition count, summaries sent, unresolved partitions]. Timing and bytes include failed repair attempts.
- The build folder records library tests and versions. Archive checksums detect accidental changes. Do not interpret them as third-party attestation.

# SynMem Experiment 8 — Matched recovery, integrity ablation and write costs

This experiment responds to the strict review. It is deliberately not a new algorithm and does not assume SynMem wins. The original gate, E6 recovery policies, E7 official rateless codec wrapper and E7C controller are preserved. The executable E8 benchmark compares them against stronger alternatives, including the real upstream Minisketch implementation. No fabricated native results are included.

## Start here

Run on one computer (preferably the same Ubuntu/Linux machine for all methods). No GPU, API, LLM or second computer is needed.

Required: Python 3.10+ (3.12 is fine), Go 1.21+, Git, CMake 3.25+ and a working C++ compiler/build tool. Internet is required on first native setup to download the Go dependency and Minisketch source. On Ubuntu 24.04, if missing, install the tools with:

    sudo apt update
    sudo apt install -y git cmake build-essential golang-go

On Windows, use WSL Ubuntu 24.04 or a native terminal with 64-bit Python, Go, Git, CMake and Visual Studio 2022 Build Tools (Desktop development with C++). Reopen the terminal after installing them. Verify `python --version`, `go version`, `git --version`, `cmake --version`. On Ubuntu replace `python` with `python3` if needed.

1. Extract the ZIP in an ordinary writable folder. Open a terminal inside the folder containing pipeline.py.
2. Run the native integration check:

       python pipeline.py --smoke

   It may spend time compiling/testing both official codecs. Do not substitute a Python mock. If it fails, send the generated incomplete ZIP; the build log identifies what is missing. No smoke measurements are paper evidence.
3. Once the smoke completes, run:

       python pipeline.py

   Let it finish. The full matrix has 1,326 recovery executions, 162 ablation rows and 216 measured writes. Depending on the CPU, C++ build, and network delay, the study can take a substantial time (potentially hours); do not stop it just because a large case is slow. Keep the computer plugged in and avoid heavy background work.
4. Upload the single file named `e08_review_<timestamp>_complete.zip`. If anything fails, upload `e08_review_<timestamp>_incomplete.zip` instead. No need to copy individual CSVs.

The pipeline requires authentic Go and Minisketch builds; it stops on missing dependencies, not silently skipping methods. A developer-only `--local-smoke` omits all three native-dependent methods and must never be used as publication evidence.

## What is new

- Matched recovery benchmark (ten methods, including the original SynMem hybrid, original fixed and adaptive IBLT, official rateless IBLT, prior E7C controller, batched manifest, direct checked index, checked full ledger, Merkle synchronization, native Minisketch).
- Explicit one-parameter sensitivity tests for the existing hybrid, on the 10k primary workload only.
- Integrity ablation of body validation alone, ordered-ID digest alone, and both; checks exactness against evaluator truth.
- Actual durable writes with the original SQLite engine, timing its commitment computation and end-to-end update, plus a distinct in-memory comparison of sorted-ID digest and incremental Merkle root maintenance.
- Raw results, paired comparisons, per-stratum medians, p95, refusal outcomes, write summaries, vector plots, source/codec provenance, and automated audit.

## Important
Read PROTOCOL.md for scope, fairness, policies, assumptions and interpretation. The baseline code is a specific protocol wrapper, not a whole commercial memory system. Native source provenance is pinned to the checkout fetched before the first run and included in the results. Do not change the registered config, thresholds or methods after seeing results. The full experiment addresses benchmark, ablation, write-cost and sensitivity concerns; it does not prove novelty, replace the later real agent/tool-execution study, establish production distributed correctness, or strengthen the cryptographic threat model.

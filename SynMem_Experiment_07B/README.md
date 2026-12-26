# SynMem Experiment 7B — Cost-Aware Adaptive Integrity Recovery

**Development feasibility pilot. Do not treat it as a held-out SOTA benchmark.** 
The previous E07A pilot found that the fixed half-manifest byte budget saved almost no transfer and occasionally incurred another RTT. Equal-count stale states also caused repeated prefix extensions. This package adds a signed-bucket difference estimator and a network-cost controller, with separate ablations. The original SynMem engine, E06, and official RIBLT implementation are preserved.

## Run
1. Extract the ZIP. Open terminal inside the folder containing this README and pipeline.py.
2. Python 3.10+ and actual Go compiler 1.21+ are required. Check with python --version and go version. Go is available from https://go.dev/dl/. Internet may be needed for the pinned SipHash module on first build; if you already ran E07A it may be cached.
3. Run **python pipeline.py**. It checks source hashes, runs tests, builds Go, runs upstream and bridge tests plus real codec conformance, benchmarks and audits the output.
4. Send **e07b_review_<timestamp>_complete.zip** back for analysis. Do not send only a chart.
5. Optional quick integration check: python pipeline.py --smoke. This is explicitly not the primary pilot; then run the normal command. If any stage fails, send the generated incomplete ZIP (includes logs/available rows). Do not change thresholds or source to make results pass.

The default run covers 80 matched cases (64 primary + 16 controls), 9 methods = 720 executions. It may take several to tens of minutes depending on hardware. No API key, model, GPU, second computer, or Python packages are required. Leave the terminal open. The runtime and outcome are not guaranteed.

## Methods
- e06_hybrid: existing adaptive hybrid
- manifest: batched manifest
- adaptive_rebuild: adaptive rebuilding IBLT
- official_batched: unchanged E07A progressive RIBLT, finite 8192 symbols, manifest fallback
- official_budget: E07A half-manifest cap
- cap_only: same count-gap prefix policy, relaxed exploration cap (2x manifest)
- estimate_only: signed-bucket estimate, original half-manifest cap
- cost_only: gap plus network-cost controller, relaxed cap
- synmem_air: signed-bucket estimate plus network-cost controller, relaxed cap

Full protocol and decision criteria are in PROTOCOL.md. All use the same committed snapshot, framed TCP transfer accounting, evaluator and final integrity rules. All official arms use the same unmodified Go module through the same bridge. The earlier baselines do not gain or lose access to the authority. No method receives the actual fault count, label, or seed. Configured RTT and link-rate values are known to the cost controller. The network is **emulated**, not two-host WAN. Payload and metadata framing overhead count; IPC is included in elapsed time but not network bytes.

## Outputs
Raw CSV and JSONL, matched pairs, stratified summaries (size/fault/difference/RTT/rate), audit, summary.md, editable SVG chart, environment/build information, source, checksums, console. Retain all losses and refusals. The independent audit rebuilds deterministic targets and checks expected outcomes and paired coverage; evaluator map equality is measured by the runtime, not formal verification.

## Limitations
This is a local pilot with synthetic faults, 2 seeds and one measurement per matched case/method; 1,000 and 10,000 records, 256-byte bodies, no concurrent mutation. The signed-bucket estimator is a heuristic, and the network/controller parameters are fixed design choices, not fitted or proved optimal. The actual Go compiler is not supplied. The package was tested locally using a Python codec substitute for wiring only; actual Go tests and performance must run on your machine. No new reconciliation code or SOTA claim is established.

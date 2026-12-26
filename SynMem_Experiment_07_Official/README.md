# SynMem Experiment 7 — official Rateless IBLT integration PILOT

Your original SynMem paper, E1–E6 raw results, recovery engine and previous development folders remain unchanged. The supplied official repository is the authors' RIBLT code, ZIP comment commit 4afa6bc06cb2237d9ea273a51d97a7e05b3f573b. SHA-256 of supplied ZIP: a8061782c11eba6b564471b81ca8f070f96e99518a885f1101fec1e9b985a88a. All 13 upstream files are copied byte-for-byte (including MIT LICENSE, go.mod and go.sum); only cmd/synmembridge/ is new.

## Start here (Windows/Linux)

1. Extract the ZIP. Open PowerShell/Terminal inside SynMem_Experiment_07_Official.
2. Install Python 3.12 (your existing Python is fine) and the real Go compiler 1.21+ from https://go.dev/dl/. Reopen the terminal after installing Go. Verify with go version.
3. Run:

    python pipeline.py

If Windows uses the Python launcher, use py -3.12 pipeline.py instead.

The pipeline validates upstream source hashes, downloads the original pinned SipHash Go dependency, runs the upstream and bridge tests, builds the bridge, performs real-codec exact-difference self-tests, runs the matched integration pilot, audits it and writes e07_official_pilot_review_<timestamp>.zip. Send that ZIP back to the assistant. No GPU, API key, or second computer required. Internet is needed for the first Go dependency download. The official bridge is compiled locally; no pre-built executable is included. If any command fails, stop and share the error/build output; do not edit data, skip upstream tests, disable TLS or change experiment thresholds to obtain a pass. Do not run E7 main yet.

Separate commands are python prepare.py, python run.py --out results/my_pilot, python audit.py results/my_pilot. Use new output path. Pipeline names are unique per run; incomplete runs are not repackaged as successful.

## What has and has not been validated here
- Supplied archive and all original source checksums verified; original SynMem baseline hashes verified.
- Python-side transport/adapter tests passed, including a 15-method-run mock end-to-end benchmark; these test doubles are not the upstream Go implementation. validation.txt documents this and no mock raw trials are supplied as official results.
- Official compilation and tests **not executed** in this environment: /usr/bin/go is not the Go programming-language compiler and Go 1.21+ is absent. build_attempt.txt records the explicit blocker. The new Go bridge and Go integration test are source-reviewed but uncompiled here. On target machine prepare.py must successfully run go test ./..., go build, and four real-codec end-to-end difference self-tests before the production runner opens trials.
- No official performance or SOTA results have been fabricated.

## Comparison (matched pilot only)
Five policies, 32 cases, 160 method runs; 1000 and 10000 records, 256-byte values, two seeds, 0/20/80 ms configured per-RPC delay, clean/delete/stale/body/extra and blocked payload conditions. TCP loopback, stable immutable authority, actual application frames. Same final canonical record + complete identifier digest gate for all arms.
1. E06 hybrid — unchanged decision logic in adapted quoted wire harness.
2. Batched manifest.
3. E06 adaptive rebuilding ladder plus ledger fallback.
4. Official RIBLT batched — unmodified upstream encoder/decoder, wrapper uses initial piggyback and doubling extension, manifest fallback at finite 8192-symbol cap.
5. Official RIBLT budget — same upstream encoder/decoder and schedule, exact framed discovery budget floor(M/2), manifest fallback when no next batch fits.

Both official arms use the same persistent Go IPC bridges, SipHash exactly as in upstream example (not a stronger threat model), big-endian 20-byte coded symbols with bounded int32 count, 64-bit ID and 64-bit hash. IPC initialization per recovery and encoding/decoding costs within recovery are included in end-to-end timings; process startup before timed trials excluded. IPC bytes do not cross network and are not included in external TCP transfer. No true difference or fault label enters controller. Server's byte quote construction is done before timed recovery and setup time recorded. All methods receive the same quote metadata, though existing fixed-sketch piggyback behavior is retained.

This is an official codec integration and a matched batched transport policy comparison, not the authors' production transport benchmark or continuous unidirectional streaming. No claim of state of the art can be made on this pilot. Comparing capped versus uncapped official arms controls for coding and implementation language; comparing official vs Python system arms includes implementation/IPC differences, so interpret end-to-end times accordingly. Both official arms still perform final membership/body checks; decoder success is not an integrity decision.

## What we will decide afterward
Proceed only if real official build/self-tests pass, all recoverable cases are exact, refusals are expected, no wrong releases or discovery-bound violations occur, and candidate evidence suggests a worthwhile trade-off beyond unbudgeted progressive reconciliation. Even success here is insufficient for SOTA. A separate held-out main benchmark and appropriate streaming baseline, variable bandwidth/record sizes, scaling and concurrent snapshot tests would be designed only after reviewing this pilot. Preserve previous paper if no meaningful advantage.

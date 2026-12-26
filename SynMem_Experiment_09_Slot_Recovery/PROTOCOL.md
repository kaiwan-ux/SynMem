# Protocol fixed before full data collection

## Why this experiment

A stale replacement changes two content IDs while the count gap is zero. E8's original hybrid resorted to a manifest in 21 of 72 primary cases. E8's 7C reduced median paired time by 4.81% against batched Rateless IBLT but used 0.65% more bytes. This study asks whether a stable slot can be used to recover a replacement in one decoding step. It does not retrain or choose among E8 policies.

## The algorithm

A slot is the logical field whose value can change. Let x be its stable integer label and k its 64-bit content identifier, with 0 for absence. For each partition exchange the three sums of k, x*k and x*x*k. Use exact integers packed into 11, 15 and 19 bytes. These widths suffice for the test sizes. Subtract local from remote to obtain A, B and C.

If exactly one slot x changed from u to v then A=v-u, B=x*A, C=x*B. A stale replacement has nonzero A even when record counts match. If A is nonzero, B divides exactly by A, x=B/A belongs to the partition, C=x*B and u+A is in range, propose removing u and inserting u+A (ignore zeros). Multiple changes may imitate one change or cancel. These tests only generate proposals.

Start with 16 buckets, doubling until the observable absolute count gap is covered or width reaches 1,024. Assign labels by multiplying by an odd constant and taking the low log2(width) bits. This permutes residues and deliberately preserves stride patterns. Split unresolved partitions four ways. Get only three child summaries and reconstruct the fourth by subtracting them from the parent. Since the children partition the parent, this inference is exact for sums. Stop splitting at width >=1,024 or average occupancy <=8. Request the remaining buckets' ID inventories in one batch. A preflight estimate (68 bytes per requested summary plus previous summary traffic) may switch to the full manifest. This estimate is a heuristic, not a hard transfer cap. Charge all actual frames.

Validate the proposed ID set against the authority commitment before fetching missing records. Fetch in one batch. Require every canonical body to match its original identifier and the entire ID set to match the trusted SHA-256 declaration. A bad ID proposal or duplicate local slot label routes to checked manifest repair. Unavailable required payload or failed release check yields refusal. The final gate is unchanged. The client never sees true damage or target data outside RPCs. The existing trusted, stable snapshot and no relevant collisions assumptions apply. The arithmetic summaries have no security role. Slot labels preserve canonical decimal slots of up to nine digits. Other names use a 31-bit hash label in the upper half. Collisions may increase fallback. The tested target slots are numeric.

Per level the reference code scans local and remote slot lists, so worst-case discovery work is O(N times number of levels) for comparable map sizes, plus membership checks, sorting and transfers. Slots from SQLite are read on the first summary request per connection. This costs time inside the benchmark. No persisted summary index is assumed. Full body checks can still dominate latency.

## Prior art and originality

Weighted error location has precedents in algorithm-based fault tolerance. Recursive comparison of partition fingerprints is established in range-based reconciliation. Parent/child subtraction follows additivity. The candidate under test is their specific use to infer signed slot replacements, reuse parent sums and fetch only verified target IDs within SynMem. No claim of first invention, patent novelty, new cryptographic primitive or general SOTA is established. Check related map synchronization, sparse recovery and reconciliation work before any priority claim.

- Weighted checksums, https://mst.elsevierpure.com/ws/portalfiles/portal/41581418/Towards%20Practical%20Algorithm%20based%20Fault%20Tolerance%20in%20Dense%20Linear.pdf
- Range-Based Set Reconciliation, https://arxiv.org/abs/2212.13567
- Range-summarizable stores, https://arxiv.org/abs/2603.19820
- Practical Rateless Set Reconciliation, https://arxiv.org/abs/2402.02668
- Upstream implementations https://github.com/yangl1996/riblt (4afa6bc) and https://github.com/bitcoin-core/minisketch (d44dca4).

## Controls and fairness

Seven external comparison arms preserved from E8: adaptive_manifest (E6 hybrid), manifest_batch, official_batched (upstream rateless code with finite doubled batches capped at 8192 symbols), synmem_7c, merkle (E8 prefix tree), minisketch (native, capacities 16/64/256/1024 with manifest fallback), verified_index. Protocol wrappers and language overhead matter. This compares deployed code paths in this harness, not optimal implementations of entire algorithm families.

Three internal controls: repeat transmits every child, range uses a compact 64-bit modular ID sum and recursive inventory without singleton decoding, flat uses 256 buckets and terminal inventory. Range is an internal fingerprint control, not a reproduction of a published system. Interpret repeat as the direct test of parent reuse. Range and flat also change message sizes or partition schedules. Measure total framed application bytes, elapsed recovery time, RPC counts and refusal separately. Same local TCP and JSON/base64 framing, pre-established connections, warm SQLite authority, known added latency and emulated serialization. Exclude connection and common snapshot setup. E8 authority Merkle setup remains prebuilt. Native bridge IPC time is included. No changes to the durable writer are evaluated.

## Workloads

2 sizes (4096, 32768), 256-byte values, 3 identifier differences (8, 96, 768), 2 added RTTs (0 and 50 ms), 100 Mbps emulated rate, 5 new fixed fault seeds. Primary faults are uniformly sampled deletion, stale, mixed, and contiguous stale burst with wraparound. A replacement counts twice. There are 240 primary cases. Stride-8 stale substitutions deliberately concentrate damage (60 stress cases). Another 50 controls include intact state, invalid body, unavailable required bodies, extra-only with unavailable bodies and duplicate slot. All 350 matched cases run 11 arms, 3850 executions. Randomize method order per case. Seed repeats are paired across RTTs. Fixed stored values, one timing per method per case, five seeds per stratum, synthetic faults, one host. They do not establish production prevalence or independent statistical significance.

## Decision rule

Use every primary case, not just stale workloads. For each comparator and exact pair, gain = 100*(1 - candidate cost/comparator cost), separately for bytes and time. Positive favors the candidate. Compare medians of paired gains. All 240 pairs must be exact for each of the seven external comparisons. Require median time gain >=5%, median byte gain >=0%, at least 25% of pairs improving both metrics by >=5%, and at most 25% losing >10% on either metric, separately against each comparator. Require zero incorrect releases and no avoidable candidate refusal across all cases. An incorrect release aborts execution for diagnosis. The six groups in comparison outputs (primary plus stress and four primary fault slices) are descriptive wherever they are not part of this rule. Disclose every stress regression and ablation. A success is scoped to this primary matrix only. These conservative engineering thresholds extend the E7 screen and are not a statistical significance test or a public preregistration.

If any performance criterion fails, stop development and use E1–E8 for the paper. Keep a record of this negative pilot and disclose it if discussing the candidate. If the screen passes, consider an exploratory addition only after a separate originality assessment. Neither outcome supports a universal SOTA claim.

# Pre-specified E10 protocol

## Question and hypotheses

RQ: Does whole-state agreement prevent action errors that selected-record version validation, periodic synchronization or TTL retrieval miss? How much does it cost relative to direct authoritative retrieval?

H1: selected versions can miss an unseen higher-priority valid record; a whole-state check can detect incomplete state. H1 need not produce a large empirical effect under the chosen workloads. H2: whole-state checking may be slower and transfer more data than direct or selective retrieval, especially when the memory is large or unrelated updates are frequent. H3: whole-state release and direct online retrieval should not execute an incorrect action under the pinned-snapshot model. If either does, investigate implementation errors before proceeding. Do not set a post-hoc SOTA threshold.

## Workloads

Each task progresses through authorize, route and settle. A task has an ID and a subject drawn from eight hot subjects among 24. Groups of four workflows are interleaved by stage. Subjects repeat across workflows so query-cache hits are possible. A retrieval query selects the current highest-priority record for the subject and stage. Base priority is 10 and optional override priority is 20. Independent updates may replace a base, add or replace an override, or delete an override. Background records create unrelated write load. The destination is a structured symbolic tool argument; the sandbox writes actual actions, including wrong ones, to SQLite. Task success is all three stage opportunities executing the correct action. A refusal in one stage does not suppress later opportunities: this preserves matched denominators; the task fails overall. This is a controlled multi-stage workflow, not autonomous planning or dependent long-horizon reasoning.

Two writers independently draw intents at each logical step from the same starting epoch. SQLite transactions commit sequentially; the second writer retries after an epoch conflict. This models optimistic interleaving, not simultaneous OS threads. Authorities remain online internally even when the client cannot reach them. All writes occur before the query, and the authority is stable throughout the decision and sandbox action for that step. No write is scheduled according to a method's success or failure.

Profiles (per-step probabilities; individual draws are independent conditional on profile):

| Profile | Write / writer | Locality* | Drop / push | Delay / push | Restart / step | Unavailable / step |
|---|---:|---:|---:|---:|---:|---:|
| Clean | .35 | .40 | 0 | 0 | 0 | 0 |
| Loss | .65 | .40 | .20 | .20 | 0 | 0 |
| Restart | .65 | .40 | .10 | .15 | .08 | 0 |
| Mixed | .80 | .40 | .20 | .20 | .08 | .12 |

* Locality is the probability a write targets a randomly drawn hot subject and stage rather than an unrelated background slot. It is NOT forced to target the current retrieval. Hot-subject writes choose a base or override with equal probability; override writes delete with probability .28. Delayed messages arrive one to three steps later if reachable; lost messages are not retransmitted unless a policy requests them. Push bytes are counted even when dropped. All full-cache methods receive the same push stream. Per-slot epochs reject reordered messages. Cache checkpoints are written every eight steps; a crash restores the last durable checkpoint, including deletion tombstones. The query-only TTL cache is volatile and starts empty after restart. No body corruption or adversarial tampering is injected.

## Compared methods

| Policy | Release and recovery |
|---|---|
| Direct | Every request queries the authority's indexed SQLite lookup. No local cache. Refuse if unreachable. |
| Selected versions | Warm full cache + push updates. Validate the selected slot and record ID against the trusted current authority in one batched RPC. If missing or outdated, return the current authoritative query result in the same response and repair the selected local evidence. If the retrieved record is current, do not search for unseen higher-priority records. Refuse if unreachable. |
| Periodic | Warm full cache + pushes. Every eight steps request all deltas since last coherent anchor, replay them in order; serve last local result if synchronization fails. No per-read gate. |
| TTL | Cold query-result cache (no full replica and no push subscription). Authoritative result reused for four logical steps, including during outages before expiry; refresh when expired or absent, refuse if unavailable. |
| Whole state | Warm full cache + pushes. Fetch trusted epoch and digest per query; validate each body/ID and complete ID set. On mismatch, receive manifest, fetch missing bodies in one batch, recheck. No accepted state if any necessary operation fails. |
| Unchecked | Warm full cache + pushes, no recovery beyond pushes; included as diagnostic control. |

The checked arm implements Eq. (2) from the paper with Manifest, not the Deferred controller. It is intentionally not a test of fastest SynMem repair. This standalone harness uses the same canonical identity and digest; it is not the original network engine. Direct is the strong query-completeness control: verifying exact query results via a trusted indexed query can provide the same tested action correctness, without guaranteeing the local whole-memory map. A cryptographic proof of complete query answers is not evaluated.

All methods share data, query ranking, initial authority, write schedule, and oracle. Direct and TTL do not pay for a full-copy warmup or push subscription. A separate warmup counter captures initial cache transfer; report steady-state and amortized traffic, not just repair bytes. For cost comparisons include refusals, and also report matched both-correct opportunities. Period and TTL are fixed before the full run. They are representative settings, not optimal tuned values.

## Metrics and analysis

- Counts and rates per scheduled opportunity: correct, wrong, refused, no action. Wrong-among-executed is secondary; never suppress the refusal denominator. An action is correct iff the tool destination matches the highest-ranked live rule at the pinned authority epoch.
- Full workflow success (all three stage opportunities correct); not a reasoning benchmark.
- Number of current selected records leading to wrong actions, TTL hits, manifest repairs, cache divergence, writer conflicts, crashes and reachability.
- Query RPC and push bytes from canonical compact JSON + a four-byte framing overhead per request/response. Failed RPCs use an explicit error frame, not TCP timeout. No transport headers, TLS, bandwidth, retransmission timing, OS/process launch cost, or real network.
- Decision wall-clock processing time on the local machine (includes local API serialization and SQLite reads; not the writer/checkpoint phase). Modeled latency = decision time + configured RTT × RPC count. Report cold setup, checkpoint/restore and authority write/digest costs separately. Push arrival is controlled by logical schedules, not RTT.
- The checked arm computes and persists the commitment at each write. Other methods do not pay that cost. Authority commits are timed separately; the digest computation is included in write time.
- Matched comparisons use Whole state minus comparator. Negative wrong-rate differences favor whole-state; positive correctness differences favor whole-state. Pair by size, profile, RTT, seed. Bootstrap resamples the eight seed clusters, not individual steps; report intervals as descriptive and acknowledge limited seeds. Conditional costs for both-correct matched opportunities are secondary. Stratified CSVs separate profiles, state sizes, delays; online/offline counts are reported separately. No multiple-testing-adjusted superiority claim.

The audit verifies exact scheduled keys and completeness, per-step outcomes, no wrong Direct/Whole state actions, whole-state equality on release, and matched authority oracle/epoch/fault streams. A failed audit invalidates the run. The deterministic test fixture for an unseen override demonstrates a mechanism, not its frequency; never combine it with full-run outcomes.

## Reporting rule

Use all pre-specified full conditions, including losses to baselines. Show whether the complete-map check adds value beyond direct retrieval or selected versions, and when its cost is unjustified. If a method has no wrong actions but more refusals, report both. If whole-state is more costly than Direct, report that plainly. Do not describe these synthetic traces as naturally observed failures. Do not claim new reconciliation novelty, real-network latency, broad agent reasoning, or production distributed correctness. Keep E1–E9 unchanged; integrate E10 only after checking actual results.

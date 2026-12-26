# Frozen E9-Agent protocol

## Primary design
24 independently generated item/destination scenario blocks, six per tool family (package routing, ticket assignment, visit scheduling, document storage). Each has an initial committed record at epoch 1 and an authorized correction at epoch 2. The earlier cache is saved in a durable SQLite session store and reopened after setup. A third session requests the current destination. Retrieval uses the actual user text, with no expected destination or authority map. FTS5 ranks all released records, returning up to four. Old and new values have the same logical slot and different compact IDs; distractor records have variable-length notes.

Initial memory and correction writes are scripted and controlled. The remote correction is not written into client's raw history. The agent accesses the released map solely via retrieval. This is a synthetic application benchmark with sandbox tools, not a production deployment or general-purpose agent benchmark.

Size and artificial added RTT are balanced across scenarios (160/1,000 records, 0/40 ms). The link models 100 Mb/s serialization and configured per-RPC delay. All cases use a stable warm authority snapshot on localhost TCP. Five paired conditions:
- clean: latest committed cache;
- stale: earlier snapshot lacks correction;
- deletion: current relevant record absent;
- corruption: earlier canonical body stored under current ID;
- blocked_stale: earlier snapshot with authority bodies inaccessible but metadata available.

Each case copies the same durable client state and fault fixture. All four arms run in deterministic shuffled order; earlier arms cannot affect later ones. Unchecked uses observed map without gate or recovery. Checked full uses original checked ledger reconstruction with clean-cache shortcut. Checked rateless uses E8 original upstream batched Go codec without exploration cap, with manifest fallback and gate. SynMem deferred uses E8 exact 32-bucket controller and same native codec, manifest fallback and gate. A common predicate applies to the three checked methods. No method receives the expected action, fault label or true difference. Reads are explicitly blocked only in blocked cases.

The model receives the task and retrieved evidence with a common prompt and tool schemas. One native function call or no call is allowed. A sandbox action validates name and arguments and commits a SQLite insert with no destination oracle. The evaluator compares the executed receipt with the intended task. No external tool effects beyond the language model request. No evaluation feedback. This is a single-action benchmark without iterative planning.

## Endpoints and scoring
One full run uses one explicit tool-supporting model at temperature zero, 1024 max completion tokens, common tool schemas and no cross-arm reuse of model responses. Truncation, invalid arguments, multiple calls and no call do not count toward success. API errors stop the run and are never scored as task failures. Checked methods must never return a wrong map; stop on a violation and keep the offending row. A blocked-stale checked refusal is required. Other refusals are availability losses. Count wrong actions, correct actions, model no-call, integrity refusal, invalid/truncated separately. Paired wrong-action avoidance records an observed wrong unchecked action with refusal or success on the matched checked trial; this does not prove a counterfactual for every refusal.

## Measurement
Application bytes and requests count actual framed recovery traffic; unchecked has none. Model provider bytes are excluded. End-to-end latency includes cache load, socket creation/recovery, persistence, retrieval, single model call and committed tool action. Scenario/database creation, fault injection and warm authority construction are outside the timed request and reported separately. All arms use common warm authority state and persisted earlier cache. Record result database bytes, provider usage, API time and stage time. Compare task completion and cost. p95 uses nearest rank and is descriptive, especially in small strata. Recovery process peak RSS and production behavior are outside scope. Python peak allocation in the commitment diagnostic is not process memory.

## Strong record commitment sub-study
On clean canonical maps at three sizes and three seeds, compare existing release check with the same check plus an independent SHA-256 commitment over domain, count and sorted pairs of compact ID and SHA256(canonical body). Five repetitions per policy shuffled within each seed. Record validation time and Python peak allocation measured on separate calls. Declarations are trusted. A deliberately 8-bit truncated identifier fixture demonstrates why compact identifiers alone cannot bind bodies in the presence of a collision. No claim of a 64-bit collision or of authentication, anti-rollback or semantic security. This is not a networked arm. A stronger check may detect collisions that impede repair; it cannot ensure recovery.

## Predeclared interpretation
Primary outcomes wrong executed actions and task completion over all 120 cases per method, with paired fault outcomes. Keep the 24 scenario clusters together when bootstrapping. Report all arm outcomes, including unfavorable/zero gains. Check the clean control. Recovery latency, application traffic and task latency are secondary. The 480 rows are not independent tasks: 24 scenario blocks repeat five faults across four methods. Present two models separately. Estimates are descriptive; synthetic tasks and scripted writes do not establish production incidence, general reliability or algorithmic SOTA. No thresholds are tuned on these cases.

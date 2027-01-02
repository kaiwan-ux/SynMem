# SynMem E11: Snapshot reuse and verification scope

Python 3.10+ (3.12 recommended), standard library only. No API keys, models, network service or paid tools. Run commands from this folder. The existing paper is not edited by this package.

```
python -m unittest discover -s tests -v
python run.py --mode smoke --out smoke
python analyze.py --out smoke
```

Then estimate runtime with the pilot:

```
python run.py --mode pilot --out pilot
python analyze.py --out pilot
```

Run the declared primary experiment once:

```
python run.py --mode full --out full_e11
python analyze.py --out full_e11
```

Send `full_e11_review.zip`, including raw answers, metadata, audited counts and tables. Preserve the source folder. The optional 100,000-record stress extension is:

```
python run.py --mode large --out large_e11
python analyze.py --out large_e11
```

Resume with the identical run command plus `--resume`. Partial or malformed JSON lines are rejected. Never delete completed trials to obtain a better result. Use a fresh folder for a rerun and retain earlier runs. The large extension is expensive because the every-query method deliberately hashes the entire map up to 1,000 times. Pilot wall time is the basis for a machine-specific estimate; no fixed runtime is guaranteed.

## Design

Five methods: direct authority query, selected-record validation, scoped verification with reuse, whole-state verification with reuse, and whole-state verification on every query. Each burst uses one online pin of a declared immutable authority epoch. All queries in the burst intentionally target that snapshot. This is snapshot agreement, not proof of latest state while concurrent writes occur. Every method refuses when the initial pin is unavailable. A new burst constructs and pins a fresh snapshot; no validity carries across epochs.

Primary grid: 10 seeds, 256/4,096 ordinary records plus one wildcard override, 1/10/100/1,000 queries per burst, four cache conditions (clean, omitted override, corrupt override body, stale override), repeated/diverse queries, five methods. 3,200 online trials plus 50 offline controls. The large extension replaces the two state sizes with 100,000 ordinary records (1,600 + 50 trials). RTT sensitivity is derived at 1/20/100 ms from the same measured trials; these are not additional independent repetitions.

Scope membership is defined by the query's subject and stage, including both subject and stage wildcard rules. The authority prepares the complete membership set and digest. The scoped baseline checks that entire set, so it can detect an override absent from the client. A selected-record check asks only whether its chosen body is current. This deliberately exposes the completeness distinction already present in E10. No claim is made that these rule tasks represent general LLM reasoning.

All checked methods use the same BLAKE2b-64 body IDs and SHA-256 ordered ID digest as the controlled representation in this package. Manifest and missing-body repair are shared. This is a new standalone benchmark, not an integration of the E10 engine or a new repair algorithm. The primary question is verification scope and reuse. Compact IDs retain their known limitations; the experiment does not test malicious collision attacks.

## Costs and interpretation

`metrics.csv` has per-query communication, measured local elapsed time, authority handler time (included in local elapsed), hashing time, repair bytes, calls, and modeled decision time = measured elapsed + calls × RTT. RTT is simulated; physical network latency and bandwidth serialization are not measured. Python JSON framing is charged for requests and replies. Repeated queries still incur local retrieval work. Direct and cached retrieval use prepared subject/stage indexes. Cache index construction and authority scope preprocessing are reported separately. Scope preparation constructs all 96 closures and roots; the scalar is not a claim about production write cost. Authority query indexes, main commitment creation, and synthetic state creation are prepared outside query timing. Compare prepared-state results accordingly.

Warm results exclude an existing cache's initial transfer. Cold communication includes that full initial transfer for each cache method; Direct has none. Cold time includes cache indexing and one modeled initial-transfer RTT, but excludes transfer serialization and authority preparation. An offline control sends no pin packet because unavailable authority is declared by the harness, not detected by a timeout. Timeout costs are not modeled. Initial states are independently generated per trial, rather than a real evolving database. There is no physical concurrent-writer experiment here. Current paper E10 contains the separate writer-event study.

`summary.csv` reports mean paired warm latency reductions versus Direct and a descriptive 95% seed bootstrap interval. Positive favors the named method. The independent audit rebuilds authoritative answers with a separate selection loop and checks all recorded outcomes. Smoke/pilot intervals are debugging outputs. Report cold and warm costs alongside correctness. No single crossover is assumed: determine the first tested query count that wins for each memory size, fault condition and pattern. Values between tested counts are not measured. Scope verification and whole-map verification have different coverage guarantees even when their query answers agree.

## Decisions fixed before the full run

1. Correctness first: any incorrect checked release invalidates a performance claim until diagnosed; retain the failed run.
2. Primary comparison: Whole reuse versus Direct, and Scope reuse versus Whole reuse, with both warm and cold bytes and latency.
3. Report every declared condition and all seeds. No selection of favorable RTTs, patterns or query counts for aggregate claims.
4. Practical benefit threshold: at least 5% lower cost; report latency-only, traffic-only and joint wins separately. Show uncertainty and absolute values, including refusals.
5. A scoped result may be as strong or stronger than Whole reuse for this known dependency closure. That is a valid result and must be stated.
6. Retain and report limitations or null results if they affect existing claims. Decide main-text space after analysis, not by hiding unfavorable evidence.

This study can establish a controlled operating region for cache reuse. It cannot establish universal superiority, a new reconciliation algorithm, real deployment fault frequency, adversarial security or current-state correctness under arbitrary concurrency.

Optional vector PDF and PNG plots:

```
python -m pip install -r requirements-plot.txt
python plot.py --out full_e11
python analyze.py --out full_e11
```

The last command repacks the review archive including plots. The default plots use diverse queries and 20 ms modeled RTT; other conditions remain in the CSV tables and must be reviewed too. To estimate runtime, divide pilot seconds by 490 pilot trials, then multiply by 3,250 for a rough full-run estimate. This estimate can be optimistic because the full run includes 1,000-query bursts. Expect the full run to take substantially longer than smoke; preserve its progress output.

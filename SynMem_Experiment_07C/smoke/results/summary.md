# E07C feasibility report

Scope: SMOKE ONLY; not evaluation
Cases: 10; rows: 90; primary: 6
Outcomes: {'exact': 81, 'refused': 9}

Median paired percentage reductions vs official batched RIBLT (positive = better)

| Method | Bytes % | Latency % | Both >=5% | Latency regressions >10% |
|---|---:|---:|---:|---:|
| e06_hybrid | 0.84 | -0.02 | 1/6 | 2 |
| manifest | -15.74 | 8.91 | 2/6 | 2 |
| official_batched | 0.00 | 0.00 | 0/6 | 0 |
| official_budget | 1.47 | 12.75 | 1/6 | 2 |
| cap_only | -0.43 | -2.30 | 0/6 | 3 |
| air_7b | -21.67 | 3.45 | 1/6 | 0 |
| deferred_gap | -0.75 | 3.44 | 1/6 | 2 |
| deferred_full | -0.75 | 7.89 | 0/6 | 2 |
| synmem_7c | -0.75 | -19.35 | 1/6 | 4 |

Engineering feasibility screen: {'criteria': {'latency': False, 'bytes': False, 'joint': False, 'regressions': False}, 'union_regressions_over_10pct': 4, 'pass_all': None}

Pilot only: inspect strata and all ablations, including losses. Two seeds and a batched loopback emulation cannot establish general superiority.

## Specialized screen
{'criteria': {'stale_mixed_latency': False, 'stale_mixed_bytes': False, 'stale_mixed_joint': True, 'stale_mixed_regressions': False, 'deletion_latency': False, 'deletion_bytes': True, 'deletion_regressions': False}, 'stale_mixed_union': 2, 'deletion_union': 2, 'pass_all': None}

## Conditional estimator activation
{'deferred_gap': {'cases': 6, 'activated': 0, 'sketch_bytes': 0}, 'deferred_full': {'cases': 6, 'activated': 1, 'sketch_bytes': 684}, 'synmem_7c': {'cases': 6, 'activated': 1, 'sketch_bytes': 172}}

## Prespecified fault subsets
| Subset | Method | Bytes % | Latency % | Both >=5% |
|---|---|---:|---:|---:|
| stale_mixed | e06_hybrid | -0.84 | 14.74 | 1/4 |
| stale_mixed | manifest | -24.47 | 23.32 | 2/4 |
| stale_mixed | official_batched | 0.00 | 0.00 | 0/4 |
| stale_mixed | official_budget | 1.66 | 28.75 | 1/4 |
| stale_mixed | cap_only | -0.54 | -2.30 | 0/4 |
| stale_mixed | air_7b | -32.32 | 9.77 | 1/4 |
| stale_mixed | deferred_gap | -1.01 | 12.04 | 1/4 |
| stale_mixed | deferred_full | -1.01 | 7.89 | 0/4 |
| stale_mixed | synmem_7c | -1.01 | 5.91 | 1/4 |
| deletion | e06_hybrid | 1.77 | -16.70 | 0/2 |
| deletion | manifest | -15.74 | -28.46 | 0/2 |
| deletion | official_batched | 0.00 | 0.00 | 0/2 |
| deletion | official_budget | 1.46 | -17.16 | 0/2 |
| deletion | cap_only | -0.39 | -5.82 | 0/2 |
| deletion | air_7b | -21.67 | 3.45 | 0/2 |
| deletion | deferred_gap | -0.39 | -7.75 | 0/2 |
| deletion | deferred_full | -0.39 | -15.70 | 0/2 |
| deletion | synmem_7c | -0.39 | -63.01 | 0/2 |

Ablations: compare synmem_7c to deferred_gap, deferred_full, cap_only and air_7b in audit.json.

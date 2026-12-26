# E07C feasibility report

Scope: E07C final developmental pilot; prospective new cases, not SOTA confirmation
Cases: 112; rows: 1008; primary: 96
Outcomes: {'exact': 972, 'refused': 36}

Median paired percentage reductions vs official batched RIBLT (positive = better)

| Method | Bytes % | Latency % | Both >=5% | Latency regressions >10% |
|---|---:|---:|---:|---:|
| e06_hybrid | -8.17 | -6.58 | 11/96 | 43 |
| manifest | -134.17 | 4.53 | 0/96 | 28 |
| official_batched | 0.00 | 0.00 | 0/96 | 0 |
| official_budget | -3.83 | -0.38 | 0/96 | 17 |
| cap_only | -0.05 | 0.68 | 0/96 | 18 |
| air_7b | -1.39 | 12.23 | 0/96 | 10 |
| deferred_gap | -0.34 | 0.96 | 0/96 | 11 |
| deferred_full | -0.34 | 3.83 | 0/96 | 14 |
| synmem_7c | -0.24 | 2.94 | 5/96 | 16 |

Engineering feasibility screen: {'criteria': {'latency': False, 'bytes': False, 'joint': False, 'regressions': False}, 'union_regressions_over_10pct': 25, 'pass_all': False}

Pilot only: inspect strata and all ablations, including losses. Two seeds and a batched loopback emulation cannot establish general superiority.

## Specialized screen
{'criteria': {'stale_mixed_latency': False, 'stale_mixed_bytes': False, 'stale_mixed_joint': False, 'stale_mixed_regressions': False, 'deletion_latency': True, 'deletion_bytes': True, 'deletion_regressions': True}, 'stale_mixed_union': 17, 'deletion_union': 8, 'pass_all': False}

## Conditional estimator activation
{'deferred_gap': {'cases': 96, 'activated': 0, 'sketch_bytes': 0}, 'deferred_full': {'cases': 96, 'activated': 32, 'sketch_bytes': 21888}, 'synmem_7c': {'cases': 96, 'activated': 32, 'sketch_bytes': 5504}}

## Prespecified fault subsets
| Subset | Method | Bytes % | Latency % | Both >=5% |
|---|---|---:|---:|---:|
| stale_mixed | e06_hybrid | -6.39 | -1.46 | 11/64 |
| stale_mixed | manifest | -157.99 | 7.41 | 0/64 |
| stale_mixed | official_batched | 0.00 | 0.00 | 0/64 |
| stale_mixed | official_budget | -7.05 | -0.38 | 0/64 |
| stale_mixed | cap_only | -0.06 | 0.68 | 0/64 |
| stale_mixed | air_7b | -1.08 | 16.32 | 0/64 |
| stale_mixed | deferred_gap | -0.53 | 0.86 | 0/64 |
| stale_mixed | deferred_full | -0.69 | 4.91 | 0/64 |
| stale_mixed | synmem_7c | -0.69 | 5.94 | 5/64 |
| deletion | e06_hybrid | -8.25 | -16.50 | 0/32 |
| deletion | manifest | -131.50 | -13.93 | 0/32 |
| deletion | official_batched | 0.00 | 0.00 | 0/32 |
| deletion | official_budget | -3.83 | 0.22 | 0/32 |
| deletion | cap_only | -0.04 | 0.57 | 0/32 |
| deletion | air_7b | -3.53 | 0.74 | 0/32 |
| deletion | deferred_gap | -0.06 | 1.75 | 0/32 |
| deletion | deferred_full | -0.06 | 0.93 | 0/32 |
| deletion | synmem_7c | -0.06 | -1.38 | 0/32 |

Ablations: compare synmem_7c to deferred_gap, deferred_full, cap_only and air_7b in audit.json.

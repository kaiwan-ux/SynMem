# E07B feasibility report

Scope: SMOKE ONLY; not evaluation
Cases: 6; rows: 54; primary: 2
Outcomes: {'exact': 45, 'refused': 9}

Median paired percentage reductions vs official batched RIBLT (positive = better)

| Method | Bytes % | Latency % | Both >=5% | Latency regressions >10% |
|---|---:|---:|---:|---:|
| e06_hybrid | -7.68 | -152.09 | 0/2 | 2 |
| manifest | -36.69 | -51.87 | 0/2 | 2 |
| adaptive_rebuild | -7.68 | -19.43 | 0/2 | 1 |
| official_batched | 0.00 | 0.00 | 0/2 | 0 |
| official_budget | -39.02 | -50.53 | 0/2 | 1 |
| cap_only | -1.49 | -213.81 | 0/2 | 1 |
| estimate_only | -59.47 | -4.32 | 0/2 | 1 |
| cost_only | -40.42 | -32.34 | 0/2 | 1 |
| synmem_air | -59.47 | -178.83 | 0/2 | 1 |

Engineering feasibility screen: {'criteria': {'latency': False, 'bytes': False, 'joint': False, 'regressions': False}, 'union_regressions_over_10pct': 2, 'pass_all': None}

Pilot only: inspect strata and all ablations, including losses. Two seeds and a batched loopback emulation cannot establish general superiority.

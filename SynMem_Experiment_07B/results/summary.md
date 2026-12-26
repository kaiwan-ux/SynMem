# E07B feasibility report

Scope: E07B development feasibility only, not held-out SOTA evaluation
Cases: 80; rows: 720; primary: 64
Outcomes: {'exact': 684, 'refused': 36}

Median paired percentage reductions vs official batched RIBLT (positive = better)

| Method | Bytes % | Latency % | Both >=5% | Latency regressions >10% |
|---|---:|---:|---:|---:|
| e06_hybrid | -0.84 | -6.92 | 0/64 | 30 |
| manifest | -222.28 | -0.01 | 0/64 | 26 |
| adaptive_rebuild | -2.95 | -44.88 | 0/64 | 47 |
| official_batched | 0.00 | 0.00 | 0/64 | 0 |
| official_budget | 0.00 | -1.15 | 0/64 | 15 |
| cap_only | -0.10 | -0.97 | 0/64 | 14 |
| estimate_only | -4.51 | 0.27 | 3/64 | 13 |
| cost_only | -0.21 | -0.04 | 0/64 | 11 |
| synmem_air | -0.44 | 3.18 | 5/64 | 12 |

Engineering feasibility screen: {'criteria': {'latency': False, 'bytes': False, 'joint': False, 'regressions': False}, 'union_regressions_over_10pct': 26, 'pass_all': False}

Pilot only: inspect strata and all ablations, including losses. Two seeds and a batched loopback emulation cannot establish general superiority.

# s03_before vs s03_after

Workload: custom_orders; runs: 3 / 3

## Aggregate performance

| Metric | Unit | Before | After | Change (%) | Status |
|---|---|---:|---:|---:|---|
| TPS | transactions/s | 121.685 | 8644.407 | 7003.922 | improved |
| Average latency | ms | 82.305 | 1.158 | -98.593 | improved |
| Mean of run p95 latencies | ms | 132.140 | 1.693 | -98.719 | improved |
| Cache hit ratio | % | 100.000 | 100.000 | 0.000 | unchanged |
| Shared blocks hit | blocks/run | 50557842.300 | 17472078.000 | -65.441 | context-dependent |
| Shared blocks read | blocks/run | 31.300 | 29.700 | -5.112 | context-dependent |
| Temporary bytes | bytes/run | 0.000 | 0.000 | N/A | unchanged |

## Query execution times

| Query | Before (ms) | After (ms) | Change (%) | Status |
|---|---:|---:|---:|---|
| Q1_status_date_filter | 27.112 | 0.542 | -98.001 | improved |
| Q2_priority_cancelled_agg | 20.760 | 0.923 | -95.554 | improved |
| Q3_region_segment_join | 53.659 | 59.585 | 11.044 | regressed |
| Q4_customer_email_lookup | 0.514 | 0.069 | -86.576 | improved |
| Q5_region_top_orders_sort | 23.932 | 1.022 | -95.730 | improved |
| Q6_vip_top_spenders | 6.403 | 4.952 | -22.661 | improved |

## Interpretation notes

- Percent change = 100 × (after − before) / before; unavailable for zero or missing baselines.
- Shared block counts and temp bytes are totals per run, not normalized per transaction; the harness includes diagnostic queries in database stats.
- The p95 metric is the mean of individual run p95 values, not a pooled percentile.
- Matching parameters do not prove identical hardware, data, logging or configuration; verify experiment records.

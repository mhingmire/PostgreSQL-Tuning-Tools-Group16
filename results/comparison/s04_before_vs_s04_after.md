# s04_before vs s04_after

Workload: custom_orders; runs: 3 / 3

## Aggregate performance

| Metric | Unit | Before | After | Change (%) | Status |
|---|---|---:|---:|---:|---|
| TPS | transactions/s | 114.713 | 8755.511 | 7532.536 | improved |
| Average latency | ms | 87.686 | 1.143 | -98.697 | improved |
| Mean of run p95 latencies | ms | 142.161 | 1.591 | -98.881 | improved |
| Cache hit ratio | % | 100.000 | 100.000 | 0.000 | unchanged |
| Shared blocks hit | blocks/run | 63486882.300 | 17692396.700 | -72.132 | context-dependent |
| Shared blocks read | blocks/run | 0.000 | 27.700 | N/A | context-dependent |
| Temporary bytes | bytes/run | 0.000 | 0.000 | N/A | unchanged |

## Query execution times

| Query | Before (ms) | After (ms) | Change (%) | Status |
|---|---:|---:|---:|---|
| Q1_status_date_filter | 24.437 | 0.468 | -98.085 | improved |
| Q2_priority_cancelled_agg | 21.300 | 1.479 | -93.056 | improved |
| Q3_region_segment_join | 57.295 | 66.091 | 15.352 | regressed |
| Q4_customer_email_lookup | 0.076 | 0.051 | -32.895 | improved |
| Q5_region_top_orders_sort | 35.296 | 0.902 | -97.445 | improved |
| Q6_vip_top_spenders | 8.304 | 6.747 | -18.750 | improved |

## Interpretation notes

- Percent change = 100 × (after − before) / before; unavailable for zero or missing baselines.
- Shared block counts and temp bytes are totals per run, not normalized per transaction; the harness includes diagnostic queries in database stats.
- The p95 metric is the mean of individual run p95 values, not a pooled percentile.
- Matching parameters do not prove identical hardware, data, logging or configuration; verify experiment records.

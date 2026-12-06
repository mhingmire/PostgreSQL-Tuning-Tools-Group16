# s02_before vs s02_after

Workload: custom_orders; runs: 3 / 3

## Aggregate performance

| Metric | Unit | Before | After | Change (%) | Status |
|---|---|---:|---:|---:|---|
| TPS | transactions/s | 131.109 | 8904.321 | 6691.541 | improved |
| Average latency | ms | 76.534 | 1.131 | -98.522 | improved |
| Mean of run p95 latencies | ms | 122.599 | 1.728 | -98.591 | improved |
| Cache hit ratio | % | 99.676 | 99.999 | 0.324 | improved |
| Shared blocks hit | blocks/run | 54259189.300 | 17985208.300 | -66.853 | context-dependent |
| Shared blocks read | blocks/run | 184812.300 | 188.000 | -99.898 | context-dependent |
| Temporary bytes | bytes/run | 0.000 | 0.000 | N/A | unchanged |

## Query execution times

| Query | Before (ms) | After (ms) | Change (%) | Status |
|---|---:|---:|---:|---|
| Q1_status_date_filter | 21.410 | 0.638 | -97.020 | improved |
| Q2_priority_cancelled_agg | 18.079 | 1.132 | -93.739 | improved |
| Q3_region_segment_join | 49.118 | 84.768 | 72.580 | regressed |
| Q4_customer_email_lookup | 0.064 | 0.151 | 135.938 | regressed |
| Q5_region_top_orders_sort | 27.399 | 1.481 | -94.595 | improved |
| Q6_vip_top_spenders | 6.827 | 9.018 | 32.093 | regressed |

## Interpretation notes

- Percent change = 100 × (after − before) / before; unavailable for zero or missing baselines.
- Shared block counts and temp bytes are totals per run, not normalized per transaction; the harness includes diagnostic queries in database stats.
- The p95 metric is the mean of individual run p95 values, not a pooled percentile.
- Matching parameters do not prove identical hardware, data, logging or configuration; verify experiment records.

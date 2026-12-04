# Before vs. After Performance Comparison: `exp1_s01_before` -> `exp1_s01_after`

## Workload Aggregate Metrics

| Metric | Before | After | Delta (%) | Improved? |
|---|---:|---:|---:|:---:|
| TPS (higher is better) | 86.786 | 1742.740 | +1908.09% | Yes |
| Average Latency ms (lower is better) | 115.541 | 5.741 | -95.03% | Yes |
| p95 Latency ms (lower is better) | 184.290 | 7.003 | -96.20% | Yes |
| Cache Hit Ratio % (higher is better) | 99.844 | 100.000 | +0.16% | Yes |
| Shared Blocks Hit (mean) | 71905042.300 | 7169582.700 | -90.03% | No |
| Shared Blocks Read (lower is better) | 104763.700 | 0.700 | -100.00% | Yes |
| Temp Bytes (lower is better) | 0.000 | 0.000 | +0.00% | No |

## Individual Query Execution Time & Buffer Reads

| Query ID | Before Mean (ms) | After Mean (ms) | Delta (%) | Before Blks Read | After Blks Read |
|---|---:|---:|---:|---:|---:|
| `Q1_status_date_filter` | 50.631 | 1.125 | -97.78% | 0.0 | 0.0 |
| `Q2_priority_cancelled_agg` | 57.044 | 34.821 | -38.96% | 0.0 | 0.0 |
| `Q3_region_segment_join` | 159.600 | 154.778 | -3.02% | 0.0 | 0.0 |
| `Q4_customer_email_lookup` | 0.374 | 0.151 | -59.63% | 0.0 | 0.0 |
| `Q5_region_top_orders_sort` | 71.599 | 71.663 | +0.09% | 0.0 | 0.0 |
| `Q6_vip_top_spenders` | 21.231 | 20.140 | -5.14% | 0.0 | 0.0 |

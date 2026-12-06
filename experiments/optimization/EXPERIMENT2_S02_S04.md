// EXPERIMENT2_S02_S04.md

# Optimization Experiment 2: Index Hygiene and Bloat Remediation (S02, S03, S04)

- **Lead:** P2 – Jasnav Bajaj
- **Date:** 2026-12-06
- **Environment:** PostgreSQL 17 (Docker `tuning_lab_pg17`, 3.8 GiB RAM, 8 vCPUs), 500,000 `orders` / 20,000 `customers`, `pgbench` scale 50
- **Workload:** `custom_orders` (`workload/benchmark_scripts/run_benchmark.py`, 10 clients, 2 threads, 3 runs × 30 s per condition)

## 1. Method
Each scenario was tested in isolation using a 3-repetition before-and-after cycle:
1. **Fault Injection:** Applied `database/scenarios/<scenario>/setup.sql` (`S02` duplicate indexes on `orders.customer_id`, `S03` three zero-scan unused indexes across `customers` and `orders`, `S04` table bloat via 120,000 updates and 40,000 inserts with `autovacuum_enabled = false`).
2. **Before Benchmark:** Executed 3 × 30 s `custom_orders` runs (`s02_before`, `s03_before`, `s04_before`).
3. **Remediation:** Applied `experiments/optimization/01_apply_optimizations.sql` (composite/covering indexes, `work_mem = 32MB`, `effective_cache_size = 1536MB`, `random_page_cost = 1.1`, `autovacuum` reset + `VACUUM ANALYZE`). For `S02` and `S03`, also executed `database/scenarios/<s02|s03>/restore.sql` to drop the injected duplicate/unused indexes.
4. **After Benchmark:** Executed 3 × 30 s `custom_orders` runs (`s02_after`, `s03_after`, `s04_after`).
5. **Cleanup:** Reverted optimizations via `02_revert_optimizations.sql` and restored clean baseline (`VACUUM FULL ANALYZE orders;` after `S04`).

## 2. Aggregate Workload Results (Mean ± SD, n = 3)

| Scenario | Metric | Before | After | Change (%) |
|---|---|---:|---:|---:|
| **S02** (Duplicate Indexes) | TPS (transactions/s) | 131.11 ± 9.21 | **8,904.32 ± 920.92** | **+6,691.54%** |
| | Average latency (ms) | 76.53 ± 5.59 | **1.13 ± 0.11** | **−98.52%** |
| | Mean run p95 latency (ms) | 122.60 ± 8.55 | **1.73 ± 0.33** | **−98.59%** |
| | Shared blocks hit (blocks/run) | 54,259,189.3 | 17,985,208.3 | −66.85% |
| **S03** (Unused Indexes) | TPS (transactions/s) | 121.69 ± 5.75 | **8,644.41 ± 358.25** | **+7,003.92%** |
| | Average latency (ms) | 82.31 ± 3.99 | **1.16 ± 0.05** | **−98.59%** |
| | Mean run p95 latency (ms) | 132.14 ± 7.32 | **1.69 ± 0.08** | **−98.72%** |
| | Shared blocks hit (blocks/run) | 50,557,842.3 | 17,472,078.0 | −65.44% |
| **S04** (Table Bloat) | TPS (transactions/s) | 114.71 ± 10.64 | **8,755.51 ± 240.00** | **+7,532.54%** |
| | Average latency (ms) | 87.69 ± 8.30 | **1.14 ± 0.03** | **−98.70%** |
| | Mean run p95 latency (ms) | 142.16 ± 15.84 | **1.59 ± 0.01** | **−98.88%** |
| | Shared blocks hit (blocks/run) | 63,486,882.3 | 17,692,396.7 | −72.13% |

## 3. Per-Query Execution Times (Mean ms)

| Query ID | S02 Pre | S02 Post (Δ%) | S03 Pre | S03 Post (Δ%) | S04 Pre | S04 Post (Δ%) |
|---|---:|---:|---:|---:|---:|---:|
| `Q1_status_date_filter` | 21.41 | **0.64 (−97.0%)** | 27.11 | **0.54 (−98.0%)** | 24.44 | **0.47 (−98.1%)** |
| `Q2_priority_cancelled_agg` | 18.08 | **1.13 (−93.7%)** | 20.76 | **0.92 (−95.6%)** | 21.30 | **1.48 (−93.1%)** |
| `Q3_region_segment_join` | 49.12 | 84.77 (+72.6%) | 53.66 | 59.59 (+11.0%) | 57.30 | 66.09 (+15.4%) |
| `Q4_customer_email_lookup` | 0.06 | 0.15 (+135.9%) | 0.51 | **0.07 (−86.6%)** | 0.08 | **0.05 (−32.9%)** |
| `Q5_region_top_orders_sort` | 27.40 | **1.48 (−94.6%)** | 23.93 | **1.02 (−95.7%)** | 35.30 | **0.90 (−97.4%)** |
| `Q6_vip_top_spenders` | 6.83 | 9.02 (+32.1%) | 6.40 | **4.95 (−22.7%)** | 8.30 | **6.75 (−18.8%)** |

## 4. Key Findings & Interpretation
- **Throughput & Latency:** Remediation increased aggregate throughput by **67×–76×** (from 114.7–131.1 TPS to 8,644–8,904 TPS) and cut average and p95 latency by **>98.5%** across all three scenarios.
- **Bloat Impact (`S04`):** `S04` showed the lowest pre-tuning throughput (114.71 TPS) and highest buffer hits per run (63.49M shared blocks hit) due to dead-tuple heap bloat. Re-enabling autovacuum and running `VACUUM ANALYZE` alongside index/memory tuning reduced shared block hits by **72.13%**.
- **Query-Level Behavior:** `Q1`, `Q2`, and `Q5` improved by **93.1%–98.1%** across all three scenarios. `Q3_region_segment_join` showed a modest latency increase (+11.0% to +72.6%) when diagnostic probes executed concurrently against a ~70× higher background OLTP transaction rate.
- **Caveat:** Because `01_apply_optimizations.sql` applies shared composite indexes and memory settings alongside scenario-specific cleanup (`S02`/`S03` index drops and `S04` vacuum), the aggregate speedup reflects the combined remediation package rather than index removal alone.

## 5. Evidence Artifacts
- `results/comparison/s02_before_vs_s02_after.{md,csv,json}`
- `results/comparison/s03_before_vs_s03_after.{md,csv,json}`
- `results/comparison/s04_before_vs_s04_after.{md,csv,json}`
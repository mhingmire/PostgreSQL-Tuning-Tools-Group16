# Optimization Experiment 1: Query Performance (S01 Missing Index, S08 Sort Spills)

- **Lead:** P1 – Mrida Hingmire
- **Date:** 2026-12-04
- **Script:** `experiments/optimization/run_experiment1.py`
- **Canonical run:** `exp1_20261204T183535Z` (clean dataset; see §5 for the two earlier passes used as reproducibility checks)
- **Environment:** PostgreSQL 17.12 (Docker `postgres:17`), `shared_buffers=256MB`, baseline `work_mem=4MB`, 500,000 `orders` / 20,000 `customers`, `log_min_duration_statement=0` (the same as the baseline, so absolute numbers include logging overhead).

## 1. Method
| Step | S01 | S08 |
|---|---|---|
| Original state | `s01_missing_index/setup.sql` (no `idx_orders_status_date`) | `work_mem=256kB` (scenario) and `4MB` (lab baseline) |
| Original plan captured | yes | yes |
| Optimization | `CREATE INDEX idx_orders_status_date ON orders (order_status, order_date DESC)` (19 MB) | **v1:** `work_mem=32MB`. **v2:** `idx_orders_amount_date (total_amount DESC, order_date DESC)` (15 MB) + `idx_orders_region_amount_id (shipping_region, total_amount DESC, order_id) INCLUDE (customer_id, order_date)` (28 MB), `work_mem` back at 4MB |
| Query-level measurement | 3 independent runs × 5 `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` executions per query, after 1 unrecorded warm-up | same |
| Workload-level measurement | `run_benchmark.py --workload custom_orders`, 3 runs × 60 s, 10 clients / 2 threads, before and after (the OLTP script contains the S01 query) | n/a (the S08 queries are analytical, not part of the OLTP mix) |
| Restore | `s01_missing_index/restore.sql` | `ALTER SYSTEM RESET work_mem` and drop the v2 indexes |

`orders` is `VACUUM (ANALYZE)`d once before the S08 conditions, so all four conditions see the same visibility map (v2's index-only scan depends on it).

## 2. S01: Missing Composite Index

### 2.1 Query level (mean of 3 run-means, ms; ± = std-dev across runs; p95 over all 15 executions)
| Query | Before (Seq Scan) | After (Index Scan) | Speed-up | Rows removed by filter | Buffers |
|---|---:|---:|---:|---|---|
| Q1 `RETURNED` since 2025, top 100 | 49.58 ± 6.04 (p95 57.5) | **1.07 ± 0.05** (p95 1.19) | **46.6×** | 166,035 → 0 | 13,601 → 104 |
| Q2 `CANCELLED` + priority aggregate | 55.01 ± 5.44 (p95 73.6) | **36.04 ± 3.48** (p95 44.0) | 1.5× | 166,275 → 13,760 | 13,527 → 15,011 |
| Q3 `PENDING` in June 2024 | 51.76 ± 5.56 (p95 59.8) | **5.77 ± 0.20** (p95 6.03) | 9.0× | 166,375 → 0 | 13,527 → 882 |

Plan change: `Limit → Sort (top-N heapsort) → Seq Scan on orders (Filter …)` becomes `Limit → Index Scan using idx_orders_status_date`. The index already returns rows in `order_date DESC` order, so the sort node disappears.

### 2.2 Workload level (custom_orders pgbench, 3 × 60 s)
| Metric | Before | After | Change |
|---|---:|---:|---:|
| TPS | 86.8 | **1,742.7** | **+1,908% (20.1×)** |
| Avg latency (ms) | 115.54 | **5.74** | −95.0% |
| p95 latency (ms) | 184.29 | **7.00** | −96.2% |
| Shared blocks read | 104,764 | 0.7 | −100% |

Per-run TPS: before 81.1 / 87.1 / 92.1, after 1,787.5 / 1,752.5 / 1,688.3. Full table: `results/comparison/exp1_s01.md`.

### 2.3 Interpretation
**The expected improvement occurred.** Each call to the OLTP workload's status/date query read all ~13.5k heap pages and discarded 166k rows. That one statement dominated the workload (pgBadger independently attributed 92% of DB time to it in the S01 window). With the index, it reads ~100 buffers.
Q2 improves least. `priority_flag` is not in the index, so ~13.8k CANCELLED rows are still fetched and filtered, and the buffer count actually rises because of random heap access. The partial covering index `idx_orders_cancelled_priority` in `01_apply_optimizations.sql` targets this residual cost.
The other benchmark queries (Q3–Q6) changed by ≤ ±6%, which is within run-to-run noise, so the index produced no measurable regression elsewhere. Limitation: the only UPDATE in the OLTP mix touches `customers`, so this experiment does not measure index-maintenance cost on `orders` writes.

## 3. S08: Sorts Spilling to Temporary Files

### 3.1 Query level (mean of 3 run-means, ms ± std-dev; p95 over all 15 executions)
| Condition | Q1 deep-OFFSET sort | Q1 temp files / run | Q2 window + rank | Q2 temp files / run |
|---|---:|---:|---:|---:|
| Before: `work_mem=256kB` | 709.4 ± 10.2 (p95 738) | 15 (46,280 temp blocks ≈ 362 MB written per execution, multi-pass merge) | 1,019.0 ± 4.5 (p95 1,034) | 5 |
| Lab baseline: `work_mem=4MB` | 522.5 ± 5.8 (p95 554) | 15 (11,440 blocks ≈ 89 MB) | 934.9 ± 5.7 (p95 955) | 5 |
| **v1** `work_mem=32MB` | 758.6 ± 3.0 (p95 814) | **15 (still spills, 29.5 MB sort)** | 983.6 ± 28.1 (p95 1,035) | **0** (15.4 MB in-memory quicksort) |
| **v2** indexes, `work_mem=4MB` | **271.9 ± 15.9 (p95 304)** | **0** | **323.3 ± 3.4 (p95 332)** | **0** |

Plan changes in v2:
- Q1: `Sort (external merge, Disk ≈ 30 MB)` over `Seq Scan` becomes `Incremental Sort (presorted: total_amount, order_date)` over `Index Scan idx_orders_amount_date`. Only ties on `notes` are still sorted, in small in-memory groups.
- Q2: `Sort (external merge, Disk 7.6 MB)` → `WindowAgg` becomes `Index Only Scan idx_orders_region_amount_id` (heap fetches 0) → `WindowAgg`. The partition sort is gone.

### 3.2 Interpretation
- **The textbook fix (raise `work_mem`) did not produce the expected improvement.**
  - Q1's sort needs more than 32 MB, so it still spills. It was **slower than at 4MB in all three passes** (+45% here; +29% and +29% in the earlier passes). A likely explanation is that the larger in-memory runs built before each merge cost more CPU/cache time than they save in I/O. We did not investigate further.
  - Q2's spill disappears, but runtime does not improve (935 → 984 ms, within noise of the earlier passes). At 4MB the spill was only ~7.6 MB. Sorting 212k rows is the real cost, wherever it happens.
- **Removing the sort is what worked.** Order-providing indexes cut Q1 by **1.9× vs baseline (2.6× vs scenario)** and Q2 by **2.9× vs baseline (3.2× vs scenario)**, with zero temp files. The cost is 43 MB of extra index storage plus write maintenance on `orders`.
- Q1 still walks ~100k index entries because of `OFFSET 100000`. The remaining fix is a query rewrite to keyset pagination (`WHERE (total_amount, order_date) < ($1, $2) ORDER BY … LIMIT 500`), which no index or setting alone can match.
- **Tool implication:** a "spills to disk" signal (pgBadger temp files, pgMustard "operations on disk") correctly flags the symptom. The obvious remedy (`work_mem`) was wrong for one query and useless for the other. The plan details (sort keys, rows sorted) pointed to the fix that worked.

## 4. Did the Expected Improvement Occur?
| Scenario | Expected | Observed |
|---|---|---|
| S01 | Index scan replaces seq scan; large latency/TPS gain | **Yes.** Q1 46.6×, workload TPS 20.1×, p95 latency −96.2% |
| S08 v1 (`work_mem` 32MB) | Spills disappear, queries faster | **No.** Q1 still spills and is slower; Q2 spill removed with no speed-up |
| S08 v2 (indexes) | Sorts avoided | **Yes.** 1.9–2.9× faster than baseline, 0 temp files |

## 5. Reproducibility
The experiment was executed three times. The conclusions agree across all three passes.

| Pass | Dataset state | S01 TPS before → after | S08 Q1 4MB / 32MB / v2 (ms) | S08 Q2 4MB / 32MB / v2 (ms) |
|---|---|---|---|---|
| `exp1_20261204T060645Z` | `notes` lengthened by earlier S04 runs | 92.2 → 1,819.8 | 544 / 702 / – | 944 / 937 / – |
| `exp1_20261204T061817Z` (S08 only) | same | – | 526.1 / 676.6 / 227.4 | 905.5 / 907.4 / 316.4 |
| **`exp1_20261204T183535Z`** (canonical) | **clean** (S04 residue removed) | **86.8 → 1,742.7** | **522.5 / 758.6 / 271.9** | **934.9 / 983.6 / 323.3** |

The independent `baseline_clean` run that morning gave 91.99 / 104.39 / 105.78 TPS (run 1 cold cache), which is consistent with the "before" state.

**Data-integrity issue found and fixed:** `s04_table_bloat/setup.sql` appends `' [bloat-pass-1]'` to `notes` for 120,000 rows, and the original `restore.sql` never removed it. After four S04 runs, every affected row carried the suffix four times. That changes the data that S08 sorts and returns. `restore.sql` now strips the suffix, and the canonical pass was run after that cleanup.

## 6. Evidence and Reproduction
```text
python experiments/optimization/run_experiment1.py                 # S01 + S08 (~10 min)
python experiments/optimization/run_experiment1.py --scenario s08  # S08 only (~3 min)
python results/comparison/compare_before_after.py --before results/processed/exp1_s01_before_20261204T183617Z_summary.json --after results/processed/exp1_s01_after_20261204T184041Z_summary.json --out-prefix exp1_s01
```
| Artifact | Path |
|---|---|
| Query-level summary / per-run (canonical) | `results/processed/exp1_query_level_20261204T183535Z_{summary,per_run}.csv`, `…_summary.json` |
| S01 workload benchmarks | `results/processed/exp1_s01_before_20261204T183617Z_summary.{json,csv}`, `exp1_s01_after_20261204T184041Z_summary.{json,csv}`; raw in `results/raw/exp1_s01_*_20261204T18*` |
| Before/after comparison | `results/comparison/exp1_s01.{md,csv,json}` |
| Execution plans (JSON, first execution of each condition) | `results/raw/exp1_20261204T183535Z/plans/` |
| Figures (PNG + SVG) | `reports/figures/experiment1/`: `s01_workload_tps_p95`, `s01_query_times`, `s08_conditions`. Regenerate with `python reports/figures/plot_experiment1.py` |
| Tool view of the same plans | pgMustard: `reports/screenshots/pgmustard/pgmustard_s01_*`, `pgmustard_s08_*` (its top S08 tips ranked the index fix above the disk spill, matching §3) |

Each per-run CSV row records every individual execution time (`samples_ms`), so all means and p95s above can be recomputed.

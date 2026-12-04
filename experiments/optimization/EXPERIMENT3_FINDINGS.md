# Experiment 3 — Configuration and query behaviour (P3)

COMPSCI 4411/9538, Group 16. Run: `20261204T202741094192Z` (4 December 2026 UTC).

## Scope and method

This experiment covers repository scenarios S05 (configuration), S06 (sequential scans) and S07 (joins). S08 is assigned to Experiment 1 and is excluded here. The testbed used PostgreSQL 17.12, 20,000 customers and 500,000 orders, with initial shared_buffers = 256 MB, work_mem = 4 MB, effective_cache_size = 768 MB and random_page_cost = 1.1. The five initial indexes and exact queries/settings are recorded in `results/raw/exp3_20261204T202741094192Z/initial_state.json` and `protocol.json`.

Each of six cases used three measured executions per condition, with one warm-up per measurement, alternating condition order across repetitions. The runner used EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON) in transactions with rollback, UTC timezone and temporary changes. Execution time excludes planning time and is not end-to-end client latency. The analysis script verified all 36 execution plans against the per-run CSV and independently recomputed the summary. Reduction = 100 × (before mean − after mean) / before mean. Error bars are sample standard deviations, not confidence intervals.

## Results

| Case | Before mean ± SD (ms) | After mean ± SD (ms) | Reduction |
|---|---:|---:|---:|
| S05 memory | 161.225 ± 11.053 | 132.535 ± 15.185 | 17.80% |
| S05 planner cost | 118.081 ± 4.865 | 105.146 ± 8.968 | 10.95% |
| S06 email | 8.983 ± 0.731 | 0.029 ± 0.013 | 99.68% |
| S06 year | 34.195 ± 3.881 | 25.107 ± 2.649 | 26.58% |
| S07 cast join | 42.705 ± 3.474 | 5.354 ± 0.524 | 87.46% |
| S07 hash memory | 102.951 ± 11.184 | 86.133 ± 2.031 | 16.34% |

## Interpretation

- **S05 memory:** Increasing work_mem from 256 kB to 4 MB reduced hash batches from four to one and mean temporary blocks written from 2,151.33 to zero. The same general operator structure remained. The first paired run was slightly slower after tuning, showing variability even when spilling disappeared.
- **S05 planner cost:** Changing random_page_cost from 4.0 to 1.1 yielded a lower mean time, but operator structure, shared buffer hits (14,859) and temporary blocks did not change. The observed timing difference alone does not establish a causal improvement. This is an inconclusive recommendation for this query.
- **S06 email:** An expression index on LOWER(email) replaced the sequential scan with bitmap index and heap scans, reducing shared hits from 430 to four; one result row was returned in both conditions. Index creation time, storage and write maintenance overhead were not included in the execution-time comparison.
- **S06 year:** Replacing EXTRACT(YEAR FROM order_date) with a half-open UTC timestamp range reduced mean execution time, while shared hits remained 13,597 and the sequential scan remained. The rewrite is consistent with avoiding per-row year extraction, not with an observed index scan. UTC was fixed to preserve year-boundary semantics.
- **S07 cast join:** Removing text casts from integer customer IDs enabled a nested loop with idx_orders_customer_id on orders, replacing the prior hash join. Shared hits fell from 14,863 to 3,371. The selective VIP condition benefits from this access path; nested loops are not universally preferable.
- **S07 hash memory:** Raising work_mem from 512 kB to 4 MB reduced hash batches from two to one and mean temporary blocks written from 782.33 to zero, retaining the hash join.

All measured plans recorded zero shared blocks read; results primarily represent warmed-cache behaviour. Root result row counts matched between conditions for each test, but this is not a full result-equivalence test.

## Figures and reproducibility

From the repository root:

```powershell
python experiments/optimization/analyze_experiment3.py --stamp 20261204T202741094192Z
```

The verified comparison is `results/comparison/exp3_20261204T202741094192Z_verified.csv`. Figures are under `reports/figures/experiment3/`: execution_time.png (log scale to show the email result; error bars are sample SD), time_reduction.png, shared_buffers.png and temporary_blocks.png.

## Limitations and remaining validation

Only three measured executions per condition, one Docker testbed, warm caches and possible host contention limit generalization. S05 isolates session-level settings; it does not reproduce the whole degraded server configuration (including shared_buffers or checkpoints). The query-level experiment did not itself measure concurrent TPS or latency; the targeted follow-up below covers three representative cases. Existing team benchmarks must not be treated as matched before/after results for these six cases. No claim of production scalability or statistically established speedup is made. Cross-tool scoring requires separate tool evidence; the SQL plans do not establish automatic dbForge recommendations.

## Concurrent workload validation (December 4)

Three representative Experiment 3 cases were tested using PostgreSQL 17.12, 20,000 customers and 500,000 orders. Each transaction executed one read-only scenario query. Each condition used 10 clients, two threads, a five-second warm-up and 60 seconds of measurement, with three repetitions and alternating before/after order. Memory and time zone settings were session scoped. S05 compared 256 kB with 4 MB work_mem, S06 compared year extraction with a half-open UTC date range at 4 MB, and S07 compared text-cast and direct integer joins at 512 kB. The recorded initial server configuration included shared_buffers=256 MB, work_mem=4 MB, random_page_cost=1.1 and full statement-duration logging. No server-wide tuning was applied.

All 18 measured pgbench outputs and 100,183 transaction log samples were cross-checked against the per-run CSV; all measured runs reported zero failed transactions. The summary was independently recomputed. The p95 is the mean of three run-specific percentiles, not a pooled percentile. Error bars represent sample standard deviation (n=3).

| Case | Metric | Before mean ± SD | After mean ± SD | Improvement |
|---|---|---:|---:|---:|
| S05_memory | TPS (higher better) | 5.31 ± 0.06 | 6.32 ± 0.21 | 19.06% |
| S05_memory | Average latency (ms) | 1882.52 ± 19.51 | 1582.23 ± 53.08 | 15.95% |
| S05_memory | Mean run p95 (ms) | 3374.13 ± 38.19 | 3012.00 ± 145.22 | 10.73% |
| S06_year | TPS (higher better) | 25.84 ± 0.28 | 32.29 ± 2.30 | 24.96% |
| S06_year | Average latency (ms) | 387.04 ± 4.24 | 310.80 ± 23.01 | 19.70% |
| S06_year | Mean run p95 (ms) | 679.93 ± 13.61 | 557.41 ± 63.09 | 18.02% |
| S07_cast_join | TPS (higher better) | 21.10 ± 0.37 | 465.07 ± 36.29 | 2103.99% |
| S07_cast_join | Average latency (ms) | 474.01 ± 8.47 | 21.59 ± 1.76 | 95.44% |
| S07_cast_join | Mean run p95 (ms) | 827.07 ± 28.78 | 42.27 ± 6.57 | 94.89% |

The S05 memory change improved throughput by 19.06% and reduced mean run p95 by 10.73%. The earlier query-level plans show reduced hash batching and temporary writes, consistent with the observed improvement. S06 improved throughput by 24.96%; the earlier plan retained its sequential scan, so the gain should not be attributed to a new index. S07 improved throughput from 21.10 to 465.07 TPS (22.04 times the original rate); the earlier plans show that removal of text casts enabled indexed nested-loop access for the selective VIP join. All three cases also reduced mean latency. These observations apply to the specified queries and testbed, not arbitrary workloads.

Evidence: `results/raw/exp3_concurrent_20261204T203749519302Z/`, `results/processed/exp3_concurrent_20261204T203749519302Z_*`, and `results/comparison/exp3_concurrent_20261204T203749519302Z_verified.csv`. Figures: `reports/figures/experiment3/concurrent_tps.png`, `concurrent_latency_avg_ms.png`, and `concurrent_latency_p95_ms.png` (each scenario has its own y-axis scale). Reproduce the analysis with:

```powershell
python experiments/optimization/analyze_experiment3_concurrent.py --stamp 20261204T203749519302Z
```

Limitations: three runs per condition, one host, warm cache, fixed concurrency, read-only scenario-specific workloads and full logging. Not directly comparable with the mixed OLTP baseline or teammates' different machines. Concurrent plans and resource utilization were not measured, so causal explanations rely on the separate query-level plans. No full server configuration experiment or full result-set equivalence test was performed. Only three of six query-level optimizations received concurrent validation; no statistical significance or production scalability is claimed. No S08 formal experiment was repeated by P3.

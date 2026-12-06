# P3 report evidence and writing notes — Group 16

Updated December 4, 2026. Working notes, not the final report. Attribute teammates' results to their owners. Repository IDs govern experiment ownership: P1 S01/S08, P2 S02–S04, P3 S05–S07. Earlier P3 handout describes S06/S07 differently; confirm mapping in final team documentation.

## Workload and testbed
- PostgreSQL 17.12 Docker testbed, container tuning_lab_pg17, database tuning_lab; local host port 5433 (internal 5432). Windows local PostgreSQL conflicted with 5432. DBeaver and dbForge connected successfully. No credentials should be committed.
- 20,000 customers, 500,000 orders; pgbench scale 50. Verified status counts: CANCELLED 14,936; DELIVERED 324,711; PENDING 25,344; PROCESSING 50,034; RETURNED 10,119; SHIPPED 74,856. Q1 matching orders 1,895; VIP customers 108.
- Shared OLTP script uses a customer/order aggregate lookup, status/date top-25 retrieval and loyalty-points update; it does not insert orders despite its original comment. Diagnostic suite Q1–Q6 includes filtering, aggregation, joins, sorting and indexed retrieval. Keep existing workload consistent with teammate benchmarks.
- P3 added 02_verify_workload.sql, improved comparison and visualization scripts, and passed five unit tests on Windows. Initial P3 work committed as 680d130; P1 finalbranch merged as fc6830e. Do not assume later work is already committed.

## Preliminary baseline (November 26)
- `results/processed/p3_baseline_clean_20261126T055325Z_summary.json` and CSV, corresponding raw directory. 10 clients, 2 threads, 60 s, 3 runs. TPS 74.025, 64.730, 50.230 (mean 62.995); mean latency 162.887 ms; mean run p95 279.658 ms (not pooled p95).
- Q3 join/aggregation slowest diagnostic query, 97.101 ms; Q4 email lookup 0.066 ms. Concurrent status/date query dominant in pg_stat_statements. Near-100% shared-buffer hit ratio, no temp files; throughput declined across trials. Cause not proven. Do not compare directly to different workloads/machines.

## dbForge preliminary demonstrations (November 29–December 2)
- Professional trial, PostgreSQL 17 connection and graphical Plan Diagram, Plan Tree, Top Operations. Separate tool capabilities from PostgreSQL SQL/extension outputs.
- S01: sequential scan + sort became index scan after manually designed (order_status, order_date DESC) index; root-node time 248.780 to 0.654 ms, estimated cost 17673.77 to 23.86. Single observation, not formal benchmark. No automatic index recommendation observed.
- S02: manually inspected redundant indexes, 7,552 kB additional index storage. S03: demonstration index 11 MB, zero scans; not evidence to remove production indexes or primary keys.
- S04: pgstattuple on copied table after update showed 20,000 dead tuples, 44.95%; original customers 22 dead tuples, 0.10%. Separate tables, not matched before/after measurement.
- S05: manually inspected settings; no degraded-configuration diagnosis established. S06: full-name sequential scan, 14.503 ms, zero matching rows; illustrative query, not official probe. S07: hash join visualized, 558.905 ms root-node time; inefficiency not established by plan alone.
- S08: full sort of 500,000 rows, external merge 20,608 kB disk, 2,576 temp blocks read and 2,584 written; manual EXPLAIN execution 1040.986 ms. At session-local work_mem 64 MB, quicksort with no temp spill, 849.501 ms. Single illustrative observation; not P3 formal S08 optimization.
- Screenshots supplied in conversation; repository paths and filenames still need verification. No automatic warnings observed for duplicates, unused indexes, bloat or configuration during these tests; do not infer unsupported capabilities solely from absence of observation. Exact scenario validation, reporting feature, current licensing/paid features and evidence organization remain.

## Formal Experiment 3 (December 4)
- See `experiments/optimization/EXPERIMENT3_FINDINGS.md` for detailed verified results. Raw plans `results/raw/exp3_20261204T202741094192Z/`, processed per-run and summary CSV/JSON, verified comparison CSV `results/comparison/exp3_20261204T202741094192Z_verified.csv`, four figures `reports/figures/experiment3/`.
- Six tests, three runs per condition, 36 plans verified, alternating condition order and one warm-up per measurement. Session-local settings/transaction rollback, UTC; no persistent changes. Reductions in mean execution time: S05 memory 17.80%, planner cost 10.95%; S06 expression index 99.68%, date predicate 26.58%; S07 cast join 87.46%, hash memory 16.34%.
- S05 memory reduced hash batches 4 to 1 and eliminated temp writes. Planner cost timing improvement inconclusive: same plan and buffer counts. S06 email bitmap index access and shared hits 430 to 4; year rewrite still sequential scan. S07 direct integer join enabled indexed nested loop; hash memory reduced batches 2 to 1 and eliminated temp writes. No production scalability or statistical significance claims. S05 isolated settings, not whole server configuration. Index creation/maintenance costs excluded. Same root row counts do not prove full result equivalence.

## Targeted concurrent validation protocol
- New P3 supplement reuses P1 pgbench output parser, not a replacement harness. One read-only official probe per transaction, representative S05 memory, S06 year predicate, S07 cast join. Same client/thread count, duration, alternating order and per-condition warm-up. Session-only memory settings, no writes or persistent indexes. Record TPS, avg latency and mean run p95; compare only matched conditions within each test, not mixed OLTP baseline. Live results collected and independently checked; see below. Existing six query-level comparisons need not be repeated.

## Final writing checklist
- Workload design and comparison methodology; dbForge profile, setup effort, compatibility, licensing, reporting and limits; architecture/data-source diagram; Experiment 3 results, variability and limitations; cross-tool matrix (0–2 per scenario, 1–5 per capability, preserve existing scoring rubric); combined workflow; final figures and reproducibility. Obtain actual pgBadger/pgMustard/postgresqltuner evidence from teammates; never fill missing scores by guessing. P1/P2 own their experiments and monitoring overhead; distinguish tool inspection from manual SQL and formal controlled experiments.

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

## Official dbForge validation — December 6, 2026
Proposed detection 4/16; capabilities 3/2/1/3 (9/20). See tools/dbForge/EVALUATION.md §7 for exact metrics and screenshot references. Manual SQL findings are not automatic tool recommendations. S05 pagination warning is a methodological caveat; S06–S08 used pagination disabled. Residual S03 index initially changed S06 access path; corrected date screenshot shows parallel sequential scan. Record final S08 restore and verify baseline work_mem and configuration overrides before claiming cleanup. S07/S08 setting confirmations were not supplied. S04 restore reported UPDATE 0; suffix cleanup cannot be inferred from that output. No new formal optimization benchmark is needed. Keep preliminary baseline separate from P1 formal baseline. P3 review supports pgBadger 5/16 based on P1 narrative; pgMustard and postgresqltuner scores await owners.

## Final cross-review — repository 1e4cb092

All four tool scores are now 5/16 (pgBadger), 7/16 (pgMustard), 4/16 (dbForge), and 4/16 (postgresqltuner). Use the canonical `exp2_20261206T183136Z` summary and `EXPERIMENT2_S02_S04.md`, never the superseded S02–S04 TPS comparisons. S02/S03 insert time reductions were 25.9%/37.0%; S04 scan timing did not improve beyond variability, despite 25% smaller heap and buffer footprint. Full statement logging reduced mean TPS by 4.6% relative to minimal logging (canonical interleaved run `overhead_20261206T183549Z`: 102.1 ± 4.1, 101.7 ± 4.3, 97.5 ± 9.1 TPS); the difference is within run-to-run variation. The earlier 8.32% figure (`overhead_20261206T145736Z`) is superseded because its baseline drifted from 143 to 115 TPS. Group-wide plots retain separate query-time, concurrent, and targeted-write metrics. LaTeX `main.tex` is authoritative. The local database fingerprint and final presentation recording must still be performed by group members.

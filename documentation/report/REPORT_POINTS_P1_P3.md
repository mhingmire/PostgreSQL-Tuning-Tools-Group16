> **Superseded (2026-12-06).** The submitted report is `documentation/report/latex/main.tex`. This file predates the postgresqltuner cross-review (4/16, not 10/16), the corrected Experiment 2 and the interleaved overhead run, so some numbers and claims here are out of date. Do not copy from it.

# Report points: P1 (Mrida) and P3 (Atika) sections

Bullet points to turn into report prose. Every number is from a committed file; the source is in brackets so it can be checked or cited. P2 (Jasnav) sections are not covered here: dataset generation, scenario implementation, overhead, postgresqltuner, licensing overview, Experiment 2.

Suggested report order, mapped to the marking rubric:

| # | Section | Owner | Rubric row |
|---|---|---|---|
| 1 | Introduction, background and significance | Shared (draft below) | Background & Significance |
| 2 | Goals, objectives and our extensions | Shared (draft below) | Goals & Extension |
| 3 | Experimental methodology and database setup | P1 | Reproduction |
| 4 | Workload design | P3 | Reproduction |
| 5 | Benchmark methodology and baseline results | P1 (+ P3 comparison method) | Reproduction |
| 6 | Tool evaluations: pgBadger, pgMustard (P1), dbForge (P3), postgresqltuner (P2), statistics views (P3) | per tool | Reproduction |
| 7 | Cross-tool comparison and ground-truth matrix | P3 | Extension |
| 8 | Optimization experiments 1 (P1), 2 (P2), 3 (P3) | per lead | Extension |
| 9 | Challenges | Shared (P1 + P3 points below) | Challenges |
| 10 | Limitations, conclusion, references | Shared | Clarity / Format |

---

## 1. Background and significance (shared draft)
- Performance tuning keeps response times and throughput acceptable as data and load grow. For a DBA, the hard part is knowing **where** time goes and **what** to change.
- The readings cover five different kinds of help, each built on a different data source:
  - **PostgreSQL's statistics system** (cumulative statistics views, `pg_stat_statements`): built-in counters. In PostgreSQL 15+ the separate statistics collector process was replaced by shared-memory statistics; the views are the same idea, updated differently. [documentation/methodology/postgresql_statistics_views.md]
  - **pgBadger**: offline analyzer of server **logs**.
  - **pgMustard**: web analyzer of one **execution plan** at a time.
  - **dbForge Studio for PostgreSQL**: commercial **IDE** with a visual query profiler.
  - **postgresqltuner**: script that audits **configuration and catalog** state.
- **Significance / central idea of the report:** *a tool can only find problems that its data source can see.* Logs show which queries were slow; plans show why one query is slow; catalogs and settings show structural problems that never appear in a single query. Picking a tool means picking a data source, and no single source covers everything.
- Why compare under controlled conditions: vendor pages describe what a tool *can* do. Without a known answer, you cannot tell whether a tool found the real problem, a symptom, or nothing.

## 2. Goals, objectives and extensions (shared draft)
- **Goal:** give DBAs an evidence-based view of what each tool detects, what it recommends, and what it costs to use.
- **Reproduction:** run each tool the way its documentation describes, on PostgreSQL 17, against the same workload and the same eight controlled problems (S01–S08).
- **Extensions beyond the readings:**
  1. **Ground truth.** Each scenario is created on purpose, so the correct answer is known before any tool runs. Every tool is scored 0–2 per scenario on the same rubric (max 16).
  2. **Testing the advice, not just the detection.** For the main scenarios we applied the fix and re-measured 3 times before and after. This exposed advice that sounds right but is not (the `work_mem` result in Experiment 1).
  3. **Separating "identified" from "recommended a useful fix"** for every tool.
  4. **Monitoring overhead** of the logging the tools require (P2, pending).
  5. **A combined workflow** showing how the tools complement each other.

---

## 3. Experimental methodology and database setup (P1)
- **Environment:** PostgreSQL 17.12 in Docker (`postgres:17`), one container, configuration mounted from `database/initialization/postgresql.conf`. Same setup on every member's machine via `docker compose`. [docker-compose.yml]
- **Key settings:** `shared_buffers=256MB`, `effective_cache_size=768MB`, `work_mem=4MB`, `maintenance_work_mem=64MB`, `max_wal_size=1GB`, `random_page_cost=1.1`, `effective_io_concurrency=200`, `track_io_timing=on`. [postgresql.conf]
- **Extensions:** `pg_stat_statements` (preloaded, `track=all`), `pgstattuple`, `pg_buffercache`. [01_extensions.sql]
- **Logging for pgBadger:** `log_min_duration_statement=0` (every statement), `log_checkpoints`, `log_lock_waits`, `log_temp_files=0`, `log_autovacuum_min_duration=0`, fixed `log_line_prefix`, `lc_messages=C`. [postgresql.conf; tools/pgBadger/EVALUATION.md §2.1]
- **Data:** 20,000 customers and 500,000 orders (deterministic seed, so every machine gets identical data), plus `pgbench` tables at scale 50. Data identity can be checked with one fingerprint query (row counts, `sum(total_amount)`, MD5 over the rows). [database/seed/]
- **Scenario isolation:** one scenario at a time: `setup.sql` → probe → tool analysis → `restore.sql`. [database/scenarios/README.md]
- **Statistics captured before and after each run:** `pg_stat_statements`, `pg_stat_database`, table and index statistics. [database/statistics/collect_stats.sql]

## 4. Workload design (P3)
- Custom OLTP pgbench script: customer/order aggregate lookup, status/date retrieval with `ORDER BY … LIMIT`, and a single-row loyalty-points update. No explicit transaction block, so pgbench TPS = completed script iterations. It is **not** an insert workload. [documentation/methodology/p3_workload_review.md]
- Six diagnostic queries Q1–Q6 cover filtering, aggregation, joins, sorting and indexed lookup:
  - Q1 status/date filter + order + limit (S01 index opportunity)
  - Q2 filtered aggregate
  - Q3 integer-key join, grouped aggregate, sort
  - Q4 exact email lookup (SARGable reference for S06)
  - Q5 region filter, top-N sort
  - Q6 VIP/delivered join and aggregate
  [workload/custom_queries/01_benchmark_queries.sql]
- Verified against the seeded data (`02_verify_workload.sql`): status counts CANCELLED 14,936; DELIVERED 324,711; PENDING 25,344; PROCESSING 50,034; RETURNED 10,119; SHIPPED 74,856; VIP customers 108. [P3_REPORT_NOTES.md]
- Design point: the update changes data, so it slowly creates dead tuples. Data is reseeded before each independently measured condition, never in the middle of one experiment.

## 5. Benchmark methodology and baseline (P1; comparison method P3)
- **Harness:** `run_benchmark.py` runs pgbench with 10 clients, 2 threads, 60 s per run, **3 runs per condition**, optional warm-up. It records TPS, average/p50/p95/p99 latency from per-transaction logs, buffer hits/reads, cache hit ratio and temp files. Output: CSV + JSON per run and per condition. [workload/benchmark_scripts/run_benchmark.py]
- **p95 definition:** the mean of the three per-run p95 values, not a pooled percentile. State this in the report.
- **Baseline (clean dataset, 2026-12-04):** TPS 91.99 / 104.39 / 105.78, mean **100.7 ± 7.6 TPS**; average latency 99.7 ms; mean p95 147.2 ms; cache hit 99.7%; no temp files. Run 1 is lower because it starts with a cold cache (746,673 blocks read vs ~1 in runs 2–3). [results/processed/baseline_clean_20261204T053721Z_summary.csv]
- Diagnostic query times at baseline: Q3 join 218.7 ms is the slowest; Q4 email lookup 0.18 ms. [same file]
- **Comparison method (P3):** `compare_before_after.py` reads the harness output, computes deltas per metric, and keeps units consistent; `generate_figures.py` plots them; 5 unit tests pass. [results/comparison/, reports/figures/, tests/]
- **Cross-machine note:** P3's preliminary baseline on a different machine measured 74.0 → 64.7 → 50.2 TPS, declining across runs (cause unconfirmed). Present it as a separate validation run only. **Never compare absolute numbers across machines; compare before vs after on the same machine.**

## 6a. pgBadger evaluation (P1)
- What it is: offline Perl log analyzer → one self-contained HTML (and JSON) report. Never connects to the database. Open source, $0, logs never leave the machine.
- **Setup effort: medium.** Needs WSL/Linux on Windows; logging changes need a restart; the `log_line_prefix` must match pgBadger's `-p` exactly. A mismatch gives an empty report with **no error**.
- **Cost of running it:** full statement logging produced a **364 MB** log in one day. One report took **148 s** (~31 MB RAM), because even a 15-second window parses the whole file. [EVALUATION.md §2.3]
- **Results (5/16):**
  - S01: the status/date query was **#1 by total time, 55.3 s of 59.8 s (92%)**, over 780 calls at 70.8 ms average. This is something per-query tools cannot show: it is not the slowest query, but it runs so often it dominates.
  - S05: 5 checkpoint warnings, **all 5 checkpoints caused by WAL volume** → points straight at `max_wal_size`; 72 temp files / 70.2 MB.
  - S08: temp files of ~30–33 MiB each, attributed to the deep-OFFSET sort query.
  - S06, S07: slow queries surfaced, but the function/cast causes are invisible without a plan.
  - S02, S03, S04: missed. Index definitions, index usage and dead tuples never appear in logs. In S04, disabling autovacuum removes the only log signal pgBadger could have used.
- Ratings: bottleneck 4, index analysis 1, recommendations 1, reporting 5.
- Key limitation: production systems log only slow statements (e.g. >250 ms), which would hide the S01 query (70 ms each).
- Figures: `reports/screenshots/pgbadger/pgbadger_s01_time_consuming_queries.png`, `pgbadger_s05_checkpoint_causes.png`, `pgbadger_s08_temp_file_queries.png`.

## 6b. pgMustard evaluation (P1)
- What it is: web (SaaS) analyzer for one `EXPLAIN ANALYZE` plan at a time. It draws the plan tree, attributes time per node, and ranks "tips" 0–5 stars.
- **Access:** sign-in required; free trial = **5 plans**, which was exactly enough for the five plan-visible scenarios. Pro €95/year, Team €500/year. Plans contain SQL and table names and are sent to an external service.
- Export with `EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS, FORMAT JSON)` so it can see non-default settings.
- **Results (7/16; the highest of the tools evaluated so far):**
  - **S01 (2):** Index Potential 5.0 on the seq scan that discarded 166,035 rows; that index gave 46.5× in Experiment 1.
  - **S08 (2):** Rows Discarded 100,000 (5.0, the deep OFFSET), Index Potential on the sort (5.0), Operation on Disk (4.6). Its ranking **matched our measured result**: the index fix worked (1.9–2.9×), the `work_mem` fix did not.
  - **S04 (1):** Read Efficiency (2.4) is the bloat signal, but it is ranked below a misleading Index Potential tip (4.5) for a scan that keeps 20% of rows.
  - **S06 (1):** Index Potential, but an index on `email` already exists. It does not say an *expression* index on `LOWER(email)` is needed. Row estimate off by 100× is the real clue.
  - **S07 (1):** row estimate off by 130× on the hash join, caused by the `::text` cast. The cast itself is never named.
  - S02, S03, S05: not visible in a single plan (0).
- Noise: a "Scope for increased parallelism" tip appeared on **all five** plans and was never the real fix.
- Ratings: bottleneck 4, index 3, recommendations 3, reporting 3.
- Figures: `reports/screenshots/pgmustard/pgmustard_s01_overview.png`, `pgmustard_s08_overview.png` (best two), plus `pgmustard_trial_limit.png` for the licensing point.

## 6c. dbForge Studio evaluation (P3)
- Commercial Windows IDE (Devart). Express free; Query Profiler in Standard (from $89.95/yr) and Professional (from $139.95/yr); Professional trial 30 days. Evaluated with the Professional trial against PostgreSQL 17 in Docker. [tools/dbForge/EVALUATION.md §10]
- Features used: Plan Diagram, Plan Tree, Top Operations, SQL editor, schema/index browsing.
- **Results (4/16):** plan views made the scan/join/sort visible for S01, S06, S07 and S08 (1 each). S02–S05 findings came from SQL typed by the evaluator (catalog queries, `pgstattuple`, `pg_settings`), so they earn 0. No native warnings were observed for duplicates, unused indexes, bloat or configuration.
- Caution for readers: "Percent Cost" is the planner's *estimated* share, not measured time.
- Ratings: bottleneck 3, index 2, recommendations 1, reporting 3.
- Figures: `reports/screenshots/dbforge/official_S01_plan.png`, `official_S07_typecast_join.png`, `official_S08_offset_sort.png`.

## 6d. PostgreSQL statistics views (P3, the fifth reading)
- Used as the **ground truth** for every scenario: `pg_stat_statements` (frequency, time, buffers), `pg_stat_database` (temp files, cache), `pg_stat_checkpointer` (S05), `pg_stat_user_tables` (seq scans, dead tuples; S01/S04/S06), `pg_stat_user_indexes` (`idx_scan`; S03), `pg_index` (S02), `pg_settings` (S05), `pgstattuple` (S04), `EXPLAIN (ANALYZE, BUFFERS)`.
- Point to make: they detect everything in S01–S08, but only if you know what to query. The tools package this knowledge; the views are where it comes from.
- Cautions: counters are cumulative, so compare deltas over equal windows; zero `idx_scan` in a window does not prove an index is unnecessary; `EXPLAIN ANALYZE` executes the query. [postgresql_statistics_views.md]

## 7. Cross-tool comparison (P3)
- Use the tables in `experiments/tool_evaluations/CROSS_TOOL_COMPARISON.md` §2–§3 directly (detection scores and capability ratings; postgresqltuner pending).
- **Main findings:**
  - The tools see different things, and their scores follow their data source: pgBadger (logs) is strongest on workload-wide symptoms (S01 frequency, S05 checkpoints); pgMustard (plans) is strongest on single-query causes (S01, S08); dbForge (interactive plans) shows the same plan evidence without advice.
  - **S02/S03 were missed by all three** and S04 almost entirely. These need catalog/statistics access (and postgresqltuner, pending).
  - **Identifying ≠ recommending:** pgBadger gives evidence but no advice; dbForge gave no native advice; pgMustard gave advice that was right in S01/S08, incomplete in S06/S07, and misleading in S04.
  - **No tool named the S07 cast**, yet fixing it gave the largest gain in the project: 21 → 465 TPS (22×).
- Practical workflow: pgBadger finds the query → pgMustard/dbForge explains it → statistics views / postgresqltuner audit what no query shows → before/after benchmark verifies the fix. Diagram: `reports/figures/architecture/combined_tuning_workflow.png`.

## 8a. Optimization Experiment 1: S01 and S08 (P1)
- **Method:** 3 independent runs × 5 `EXPLAIN (ANALYZE, BUFFERS)` executions per query after a warm-up; S01 also measured at workload level (3 × 60 s pgbench). Whole experiment run 3 times; conclusions agree across all three. [EXPERIMENT1_S01_S08.md]
- **S01 (missing composite index):**
  - Fix: `CREATE INDEX idx_orders_status_date ON orders (order_status, order_date DESC)` (19 MB).
  - Q1: 49.6 → **1.07 ms (46.5×)**; rows removed by filter 166,035 → 0; buffers 13,601 → 104. Q2 only 1.5× (aggregate over many rows); Q3 9.0×.
  - Plan change: Seq Scan + top-N sort → Index Scan; the index already returns rows in date order, so the sort disappears.
  - Workload: **86.8 → 1,742.7 TPS (20.1×)**, p95 latency 184.3 → 7.0 ms (−96.2%).
  - **Expected improvement: yes.**
- **S08 (sorts spilling to disk):**
  - v1 "textbook" fix, `work_mem` 4MB → 32MB: Q1 (deep OFFSET) **still spilled and got slower** (522 → 759 ms); Q2 (window) spill gone but **no speed-up** (935 → 984 ms).
  - v2 order-providing indexes (43 MB total), `work_mem` left at 4MB: Q1 **272 ms (1.9× faster)**, Q2 **323 ms (2.9×)**, zero temp files.
  - **Expected improvement:** v1 no, v2 yes. Lesson: the spill was a symptom; the cost was the sort itself. Remaining fix for Q1 is keyset pagination instead of `OFFSET 100000`.
- Figures: `reports/figures/experiment1/s01_workload_tps_p95.png`, `s01_query_times.png`, `s08_conditions.png`.

## 8c. Optimization Experiment 3: S05, S06, S07 (P3)
- Method: 6 cases, 3 runs per condition, one warm-up per measurement, alternating before/after order; session-local settings inside rolled-back transactions; 36 plans verified. Concurrent check for 3 cases: 10 clients, 60 s, 3 runs, 100,183 transactions logged, 0 failures. [EXPERIMENT3_FINDINGS.md; P3_REPORT_NOTES.md]
- Query-level results (mean execution time reduction):
  - S05 `work_mem` 256kB → 4MB: **17.8%**; hash batches 4 → 1, temp writes eliminated.
  - S05 `random_page_cost` 4.0 → 1.1: 11.0% but same plan and buffers → **inconclusive**.
  - S06 expression index on `LOWER(email)`: **99.7%** (8.98 → 0.03 ms), shared hits 430 → 4.
  - S06 year predicate rewritten as a date range: 26.6%, still a seq scan (less per-row work, not a new access path).
  - S07 remove `::text` casts: **87.5%** (42.7 → 5.4 ms); hash join → indexed nested loop.
  - S07 hash `work_mem` 512kB → 4MB: 16.3%; batches 2 → 1.
- Concurrent results: S07 cast fix **21.1 → 465.1 TPS (22×)**, p95 827 → 42 ms; S06 +25.0% TPS; S05 +19.1% TPS.
- Figures: `reports/figures/experiment3/` (execution_time, concurrent_tps, concurrent_latency_p95_ms).

---

## 9. Challenges (P1 + P3 points)
- **Silent data corruption between scenarios:** the S04 restore script did not remove the `' [bloat-pass-1]'` text it appended to `notes`. After four runs, 120,000 rows carried it four times, which changed what S08 sorts. Found during Experiment 1, fixed in `restore.sql`, and the canonical run was repeated on clean data. (P1)
- **pgBadger fails silently:** a `log_line_prefix` mismatch produces an empty report, not an error. (P1)
- **Log volume:** full statement logging grew one day's log to 364 MB, so each report took ~2.5 minutes even for a 15-second window. (P1)
- **Port conflict:** a Windows-installed PostgreSQL also listened on 5432, so GUI clients connected to the wrong server ("password authentication failed" for a correct password). Solved by stopping the service (P1) or mapping Docker to 5433 (P3).
- **Trial limits:** pgMustard's 5-plan trial forced choosing which scenarios to test and left no room for before/after control plans. dbForge needed the 30-day Professional trial for the profiler.
- **Separating tool detection from analyst knowledge:** typing catalog SQL inside dbForge is not dbForge detecting the problem. A strict rule was needed to keep scores comparable. (P3)
- **Advice that backfired:** raising `work_mem`, the standard fix for spills, made one S08 query slower. Without the before/after benchmark this would have been recorded as a success. (P1)
- **Cold vs warm cache:** the first benchmark run is consistently lower (746k blocks read vs ~0); a warm-up option was added to the harness. One exported plan (S07) was cold, which produced a misleading pgMustard cache tip. (P1)
- **Baseline drift across machines:** 74 → 65 → 50 TPS on one machine vs ~100 TPS on another; absolute numbers are not comparable across laptops. (P3)
- **Scenario numbering mismatch** between the task division and the repository; resolved by following repository IDs (S05–S07 for Experiment 3). (P3)
- **GUI caveats:** dbForge pagination mode affected an early timing; a residual S03 index changed the S06 plan until restored. (P3)

## 10. Limitations (for the shared section)
- One machine per experiment, 3 runs per condition, warm cache, fixed concurrency; no statistical significance testing.
- Synthetic data and workload; tools may behave differently on production data and mixed workloads.
- Full statement logging was on for all benchmarks, so absolute numbers include logging overhead (quantified in P2's overhead experiment).
- Tool versions and pricing as observed in November–December 2026.
- pgMustard tip bodies were not expanded, so scores rely on tip names and the node they attach to.

## References to cite
- pgBadger: https://pgbadger.darold.net/
- pgMustard: https://www.pgmustard.com/ (pricing page as of November 2026)
- dbForge Studio for PostgreSQL: https://www.devart.com/dbforge/postgresql/studio/
- postgresqltuner: https://github.com/jfcoz/postgresqltuner
- PostgreSQL 17 documentation, Monitoring Database Activity (cumulative statistics): https://www.postgresql.org/docs/17/monitoring-stats.html
- PostgreSQL 17 documentation, Run-time Statistics settings: https://www.postgresql.org/docs/17/runtime-config-statistics.html
- PostgreSQL 17 documentation, `pg_stat_statements`: https://www.postgresql.org/docs/17/pgstatstatements.html

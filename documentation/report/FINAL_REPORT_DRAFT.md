> **Superseded (2026-12-06).** The submitted report is `documentation/report/latex/main.tex`. This file predates the postgresqltuner cross-review (4/16, not 10/16), the corrected Experiment 2 and the interleaved overhead run, so some numbers and claims here are out of date. Do not copy from it.

# Evaluating PostgreSQL Performance-Tuning Tools Against Controlled Ground Truth

**COMPSCI 4411/9538 – Group 16**
Mrida Hingmire (P1) · Jasnav Bajaj (P2) · Atika Hussain (P3)

> **Draft status.** Sections written by P1 and P3 are complete text. Sections owned by P2 are marked **[P2 – to write]** with the points they need to cover. Numbers marked **[P2]** must be filled from P2's committed results; nothing in them has been estimated. Section ownership is shown in each heading's note so marks can be attributed; remove the notes before submission.

---

## Abstract
*(Shared. Finalize once P2's results are in.)*

Database administrators can choose from many tools that promise to find PostgreSQL performance problems, but these tools read different data and are rarely compared on equal terms. We built a reproducible PostgreSQL 17 laboratory with a 500,000-order dataset and eight deliberately injected performance problems (S01–S08) whose correct diagnosis was known in advance. Four tools from the assigned readings — pgBadger, pgMustard, dbForge Studio for PostgreSQL and postgresqltuner — were scored against this ground truth on a common 0–2 scale per scenario, and PostgreSQL's own cumulative statistics views served as the reference. We then extended the evaluation by applying the fixes the problems called for and re-measuring each one at least three times before and after. Of the tools evaluated so far, pgMustard scored highest (7/16), followed by pgBadger (5/16) and dbForge (4/16) [postgresqltuner: P2]. Each tool's coverage followed its data source: log analysis found the workload's most expensive query (92% of database time in S01), plan analysis explained individual slow queries, and none of the three found duplicate or unused indexes. The before/after experiments showed why detection alone is not enough: a composite index raised throughput 20.1× (S01), removing a type cast in a join raised it 22× (S07, a cause no tool named), while the standard advice for sorts spilling to disk — raising `work_mem` — made one query slower (S08).

---

## 1. Introduction
*(Shared.)*

Performance tuning is the work of keeping a database's response time and throughput acceptable as data volume and load grow. In PostgreSQL the levers are well known — indexes, query shape, memory and checkpoint settings, vacuuming — but knowing *which* lever matters for a given system is difficult. A slow application rarely announces whether the cause is a missing index, a bloated table, an undersized memory setting or a query that defeats the planner.

A range of tools exists to help. Some analyse server logs, some analyse a single query's execution plan, some are full graphical development environments, and some audit the server's configuration. Their documentation describes what each tool *can* detect, but a DBA choosing between them needs to know what each tool *does* detect, how often its advice is right, and what it costs to run.

This project evaluates the tools named in the course readings — **dbForge Studio for PostgreSQL**, **postgresqltuner**, **pgBadger**, **pgMustard** and **PostgreSQL's statistics collector** — under controlled conditions. Rather than run each tool on an arbitrary workload and describe its output, we created eight performance problems on purpose, so that the correct diagnosis was known before any tool was run, and scored every tool against that known answer using the same rules. We then went further than the readings by applying fixes and measuring whether they actually improved performance.

The rest of this report is organised as follows. Section 2 describes the five readings and the data each tool depends on. Section 3 states our goals and the extensions we made. Sections 4–7 describe the laboratory, dataset, workload and benchmark method. Section 8 evaluates each tool, Section 9 compares them, and Sections 10–11 report the optimization and overhead experiments. Sections 12–14 discuss the challenges we met, the limitations of our results, and our conclusions.

## 2. Background: the Readings and Their Significance
*(Shared.)*

The five readings represent four different *kinds* of tool plus the database's own instrumentation. The most useful way to understand them is by the data each one reads, because a tool cannot detect a problem that its data does not contain.

**PostgreSQL's statistics collector (cumulative statistics system).** PostgreSQL continuously counts activity: statements executed and their time (`pg_stat_statements`), table scans and dead tuples (`pg_stat_user_tables`), index usage (`pg_stat_user_indexes`), checkpoints (`pg_stat_checkpointer`), temporary files and cache hits (`pg_stat_database`). Before PostgreSQL 15 a separate *statistics collector* process gathered these counters; since version 15 they are kept in shared memory, but the views and their meaning are the same. These views are not a tuning tool in themselves — they report numbers and leave interpretation to the reader — but every other tool in this study either reads them or reads data derived from the same activity. We therefore used them as the reference ("ground truth") against which the tools were judged.

**pgBadger** is an open-source log analyser. It reads PostgreSQL's server log files after the fact and produces a single HTML report ranking queries by total and average time, and summarising checkpoints, temporary files, locks, connections and vacuum activity. It never connects to the database. Its view of the system is exactly what PostgreSQL chose to log.

**pgMustard** is a commercial web service that analyses one query execution plan at a time. The user runs `EXPLAIN (ANALYZE, BUFFERS)` and pastes the output; pgMustard draws the plan as a tree, attributes time to each operation, and ranks "tips" by how much time they might save. It sees one query in depth and nothing else.

**dbForge Studio for PostgreSQL** is a commercial Windows development environment from Devart. Alongside SQL editing and schema browsing it offers a visual Query Profiler that displays execution plans as diagrams and ranks operations by estimated cost. It connects to the live database and can run any query the user writes.

**postgresqltuner** is an open-source Perl script, modelled on MySQLTuner, that connects to a server and audits its configuration, statistics and catalog, printing warnings and recommendations about memory settings, cache ratios, indexes and vacuum. It is the only tool of the four designed to look at the server as a whole rather than at queries.

**Significance.** Read together, the readings describe a central idea that this report tests: *a tool can only find problems that its data source can see.* Logs show which statements were slow and how often they ran; a plan shows why one statement is slow; the catalog and settings show structural problems — redundant indexes, unused indexes, bloated tables, poor configuration — that may never appear in any single query or log line. Choosing a tool is therefore choosing a data source, and no single source covers every kind of problem. This is significant for DBAs because tool marketing tends to describe capabilities in general terms ("finds slow queries", "recommends indexes") that hide these blind spots.

## 3. Goals, Objectives and Extensions
*(Shared.)*

**Goal.** Provide DBAs with an evidence-based comparison of what each tool detects, what it recommends, how accurate that advice is, and what the tool costs to set up and run.

**Objectives.**
1. Reproduce each tool's intended use, as described in its documentation, on a common PostgreSQL 17 installation and workload.
2. Create eight isolated, reproducible performance problems with known correct diagnoses.
3. Score every tool against every problem using one rubric, and rate each on four criteria: bottleneck identification, index analysis, tuning recommendations and reporting.
4. Record setup effort, cost and licensing, compatibility and limitations for each tool.

**Extensions beyond the readings.** The readings describe what the tools do; they do not test whether the tools are right. We extended the work in four ways:
1. **Known ground truth.** Because each scenario is created deliberately, a tool's output can be judged as correct, partial or missing, rather than merely described.
2. **Testing the advice, not only the detection.** For the main scenarios we applied the appropriate fix and measured performance at least three times before and after. This distinguishes advice that sounds right from advice that works — and, as Section 10 shows, the two are not always the same.
3. **Separating identification from recommendation.** For every tool we record separately whether it surfaced a symptom, whether it named the root cause, and whether it suggested a fix that our experiments confirmed.
4. **Measuring the cost of observation.** pgBadger depends on detailed logging; we measured the throughput cost of that logging [P2: overhead experiment].

---

## 4. Experimental Methodology and Database Setup
*(P1 – Mrida Hingmire.)*

### 4.1 Laboratory
All experiments ran on PostgreSQL 17.12 in a single Docker container (`postgres:17`), defined in `docker-compose.yml`. Running the database in Docker meant that every team member started from an identical server version and configuration on their own machine; the configuration file, schema and extension scripts are mounted into the container at start-up, so a fresh container is configured automatically. Table 1 lists the settings that matter for performance.

**Table 1. Server configuration used for all baseline measurements.**

| Setting | Value | Purpose |
|---|---|---|
| `shared_buffers` | 256 MB | PostgreSQL's own page cache |
| `effective_cache_size` | 768 MB | planner's estimate of total cache (PostgreSQL + OS) |
| `work_mem` | 4 MB | memory per sort/hash operation before spilling to disk |
| `maintenance_work_mem` | 64 MB | memory for `VACUUM`, `CREATE INDEX` |
| `max_wal_size` | 1 GB | WAL volume between checkpoints |
| `random_page_cost` | 1.1 | planner cost of random I/O (SSD-appropriate) |
| `effective_io_concurrency` | 200 | prefetch depth for bitmap scans |
| `track_io_timing` | on | I/O time in statistics and plans |
| `shared_preload_libraries` | `pg_stat_statements` | per-statement statistics |

The extensions `pg_stat_statements` (with `track = all`), `pgstattuple` (physical tuple and free-space statistics) and `pg_buffercache` are installed when the container is first created.

### 4.2 Logging for log-based tools
pgBadger can only report what PostgreSQL logs, so logging was configured for it explicitly: every statement is logged with its duration (`log_min_duration_statement = 0`), together with checkpoints, lock waits, temporary files (`log_temp_files = 0`) and all autovacuum activity. The log line prefix was fixed to `%t [%p]: [%l-1] user=%u,db=%d,app=%a,client=%h ` and messages were forced to English (`lc_messages = C`), both of which pgBadger requires to parse the log. Because full logging adds overhead, this setting was kept on for every benchmark, so all absolute numbers in this report include it and before/after comparisons are made under identical logging; its cost is quantified separately in Section 11.

### 4.3 Controlled scenarios
Eight scenarios (S01–S08) each introduce one performance problem. Each has a `setup.sql` that creates the problem, a `probe.sql` that exercises it, and a `restore.sql` that returns the database to its clean state. Scenarios were run one at a time — setup, probe, tool analysis, restore — so that no problem could mask or amplify another. Their implementation is described in Section 5; Table 2 summarises them.

**Table 2. Scenarios and the evidence that defines the correct diagnosis.**

| ID | Problem | Ground-truth evidence |
|---|---|---|
| S01 | Missing index on frequently filtered columns (`order_status`, `order_date`) | sequential scan, rows removed by filter, high `seq_tup_read` |
| S02 | Duplicate indexes on `orders(customer_id)` | identical definitions in `pg_index` |
| S03 | Unused indexes | `idx_scan = 0` in `pg_stat_user_indexes` |
| S04 | Table bloat from unvacuumed updates/deletes | dead tuples in `pg_stat_user_tables` and `pgstattuple` |
| S05 | Poor configuration (`work_mem`, checkpoints) | `pg_settings`, checkpoint and temp-file statistics |
| S06 | Non-SARGable predicates forcing sequential scans | `LOWER(email)` / `EXTRACT(YEAR …)` filters in plans |
| S07 | Inefficient joins (text-cast join, hash spill) | cast join condition, hash batches > 1 |
| S08 | Sorts spilling to temporary files | `external merge Disk` in plans, temp-file statistics |

### 4.4 Statistics capture and isolation
Before each measured condition, PostgreSQL's statistics were reset (`pg_stat_reset()`, `pg_stat_statements_reset()`), and a snapshot of `pg_stat_statements`, `pg_stat_database` and table and index statistics was taken before and after each run (`database/statistics/collect_stats.sql`). Data was regenerated from the deterministic seed before each independently measured condition, but never in the middle of an experiment, so that "before" and "after" always ran on the same data.

### 4.5 Scoring rules
Each tool received a score of 0–2 per scenario (maximum 16):
- **2** — the tool itself identifies the root cause *and* points to a fix that is correct;
- **1** — the tool surfaces a symptom (a slow query, a spill, a misestimate) without the cause or the fix;
- **0** — the tool reports nothing relevant.

Findings produced by SQL typed by the evaluator — for example a catalog query run inside a tool's editor — earn no credit, because they show the analyst's knowledge rather than the tool's. Each tool was also rated 1–5 on bottleneck identification, index analysis, tuning recommendations and reporting. Scores were proposed by the evaluating member and cross-reviewed by another.

---

## 5. Dataset and Scenario Implementation
**[P2 – to write]** *(Jasnav Bajaj.)* Cover:
- Schema: `customers` (20,000 rows) and `orders` (500,000 rows), keys and constraints; pgbench tables at scale 50.
- Deterministic generation (`setseed(0.44119538)`), so every machine has identical data; integrity checks (row counts, PK/FK) and the fingerprint check (identical MD5 on all three machines — see Appendix A).
- How each scenario S01–S08 is created and restored, and the evidence that each problem was actually present (probe outputs). Note the S02–S04 probe outputs must be re-captured.
- The S04 restore defect and fix (shared with Section 12).

## 6. Workload Design
*(P3 – Atika Hussain.)*

The workload has two parts: a repeatable transactional script used for throughput measurements, and a fixed set of diagnostic queries used for query-level comparisons.

**Transactional script.** The pgbench script `workload/pgbench/custom_order_oltp.sql` models an order-management application. Each iteration runs a customer/order aggregate lookup, a status-and-date filtered retrieval of recent orders with `ORDER BY … LIMIT`, and a single-row loyalty-points update. The script has no explicit transaction block, so each statement commits on its own and the throughput reported by pgbench (TPS) counts completed script iterations rather than business transactions. It reads far more than it writes and does not insert orders; we describe it accordingly. Because the update modifies rows, repeated runs slowly create dead tuples; for this reason data was reseeded before each independently measured condition.

**Diagnostic queries.** Six queries, Q1–Q6, cover the main query patterns of an OLTP system (Table 3). They are deliberately distinct from the scenario probes: a good result on Q1–Q6 does not show that a scenario's problem was reproduced, so scenario plans were always captured separately.

**Table 3. Diagnostic queries.**

| Query | Pattern | Role |
|---|---|---|
| Q1 | status/date filter, `ORDER BY`, `LIMIT` | S01 composite-index opportunity |
| Q2 | filtered aggregate | S01 selectivity comparison |
| Q3 | integer-key join, grouped aggregate, sort | join reference (not the S07 cast join) |
| Q4 | exact email lookup | SARGable reference for S06 |
| Q5 | region filter, top-N sort | sort reference |
| Q6 | VIP/delivered join and aggregate | join reference |

**Validation.** The queries were validated against the seeded data with `workload/custom_queries/02_verify_workload.sql`. The order-status distribution — CANCELLED 14,936; DELIVERED 324,711; PENDING 25,344; PROCESSING 50,034; RETURNED 10,119; SHIPPED 74,856 — gives a mix of highly selective values (RETURNED, about 2%) and unselective ones (DELIVERED, about 65%), which is what makes index choice matter. There are 108 VIP customers, which makes the VIP join in S07 highly selective.

---

## 7. Benchmark Methodology and Baseline Results
*(P1 – Mrida Hingmire; comparison method by P3 – Atika Hussain.)*

### 7.1 Benchmark harness
All throughput measurements used one harness, `workload/benchmark_scripts/run_benchmark.py`. It runs pgbench with the transactional script at 10 clients and 2 threads for 60 seconds per run, and repeats each condition **three times**. For every run it records:
- throughput (TPS);
- average, p50, p95 and p99 latency, computed from pgbench's per-transaction log rather than from summary output;
- shared-buffer hits and reads, cache hit ratio, and temporary files and bytes from `pg_stat_database`;
- per-statement statistics from `pg_stat_statements`;
- execution time and buffer use of the six diagnostic queries via `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`.

Results are written as raw per-run files, a per-condition CSV and a JSON summary, so every reported mean can be recomputed from the underlying runs. The p95 latency we report for a condition is the **mean of the three per-run p95 values**, not a percentile pooled across runs. An optional warm-up run, added after we observed the cold-cache effect described below, can be executed before the measured runs and is not recorded.

Query-level measurements in the optimization experiments used a stricter method: each condition was measured in three independent runs, each consisting of five `EXPLAIN ANALYZE` executions after one unrecorded warm-up execution.

### 7.2 Comparison method
*(P3.)* `results/comparison/compare_before_after.py` reads two harness summaries, aligns them metric by metric, and reports the absolute values and percentage change with a consistent direction (higher-is-better for throughput, lower-is-better for latency and I/O). `reports/figures/generate_figures.py` plots the comparison with separate figures for each unit, so that throughput and latency are never placed on one axis. Five unit tests (`tests/test_p3_comparison.py`) check the comparison logic.

### 7.3 Baseline
Table 4 shows the clean baseline, measured on the freshly seeded dataset with no scenario applied.

**Table 4. Clean baseline (custom workload, 10 clients, 3 × 60 s).**

| Run | TPS | Avg latency (ms) | p95 latency (ms) | Blocks read from disk |
|---|---:|---:|---:|---:|
| 1 | 91.99 | 108.7 | 176.9 | 746,673 |
| 2 | 104.39 | 95.8 | 133.2 | 2 |
| 3 | 105.78 | 94.5 | 131.6 | 1 |
| **Mean** | **100.7 ± 7.6** | **99.7** | **147.2** | |

The cache hit ratio averaged 99.7% and no temporary files were written. Run 1 is about 12% slower than runs 2 and 3 because it starts with a cold cache: it read 746,673 blocks from disk, while the next two read almost none. This is why the warm-up option was added and why we always report all three runs rather than only their mean.

Among the diagnostic queries, the Q3 join was the slowest (218.7 ms) and the indexed email lookup Q4 the fastest (0.18 ms). The baseline schema has no index on `(order_status, order_date)`, so Q1, which the transactional script also runs, performs a full sequential scan on every call; Section 10.1 shows how much of the baseline's cost that one query represents.

**Comparability across machines.** A preliminary baseline on a different team member's machine measured 74.0, 64.7 and 50.2 TPS — both lower and declining across runs, for reasons we could not confirm. We therefore never compare absolute numbers between machines; every before/after comparison in this report is made on one machine, under identical settings, within one session.

---

## 8. Tool Evaluations

### 8.1 PostgreSQL Statistics Views (Reference)
*(P3 – Atika Hussain.)*

PostgreSQL's cumulative statistics views provided the ground truth for every scenario (Table 5). Every problem in S01–S08 is visible in at least one of them, which is why they make a good reference — but only to someone who knows which view to query and how to read it.

**Table 5. Statistics sources used as ground truth.**

| Source | Evidence | Scenarios | Caution |
|---|---|---|---|
| `pg_stat_statements` | calls, total/mean time, buffers, temp blocks per statement | S01, S06–S08 | aggregates, not per-transaction percentiles |
| `pg_stat_database` | buffer hits/reads, temp files and bytes | S05, S08 | database-wide; not attributable to one query without isolation |
| `pg_stat_checkpointer` | timed vs requested checkpoints, buffers written | S05 | cluster-wide; compare deltas |
| `pg_stat_user_tables` | sequential/index scans, live/dead tuples, vacuum history | S01, S04, S06 | dead-tuple counts are estimates |
| `pg_stat_user_indexes` | `idx_scan` per index | S03 | zero scans in one window does not prove an index is unnecessary |
| `pg_index`, `pg_get_indexdef` | index definitions | S02 | compare keys, predicates and uniqueness before calling indexes duplicates |
| `pg_settings` | value and source of each setting | S05 | a value alone does not prove a problem |
| `pgstattuple` | physical dead-tuple and free-space fractions | S04 | scans the whole relation |
| `EXPLAIN (ANALYZE, BUFFERS)` | operators, actual rows and times, sort methods, hash batches | S01, S05–S08 | executes the query |

Counters are cumulative, so we compared snapshots taken before and after equal windows rather than absolute values. The views require no installation and add negligible overhead, but they offer no interpretation: they say that an index has never been scanned, not whether it should be dropped. The tools evaluated below can be understood as different ways of packaging this information for a DBA.

### 8.2 pgBadger
*(P1 – Mrida Hingmire.)*

**Setup and cost.** pgBadger 12.4 is open source and free, needs no account, and never sends data off the machine. It is a Perl program that is not packaged for Windows, so we ran it under WSL (Ubuntu). Setup effort was **medium**: PostgreSQL's logging had to be reconfigured and the server restarted (Section 4.2), and the log line prefix passed to pgBadger (`-p`) had to match PostgreSQL's `log_line_prefix` exactly. A mismatch does not produce an error — pgBadger simply produces an empty or near-empty report — which made the first configuration slow to get right. To produce one report per scenario from a single daily log, we recorded each scenario's start and end time and passed them to pgBadger's `-b`/`-e` options.

**Cost of running it.** Full statement logging produced a 364 MB log in a single day of experiments. Generating one report took **148 seconds** and about 31 MB of memory, and a report for a 15-second scenario window took as long as one for the whole day, because pgBadger parses the entire file before filtering by time.

**Results.** Table 6 summarises what pgBadger reported for each scenario.

**Table 6. pgBadger results (score 5/16).**

| Scenario | What pgBadger reported | Score |
|---|---|---:|
| S01 | The status/date query ranked **first by total time: 55.3 s of 59.8 s (92%)** over 780 calls, averaging 70.8 ms (Figure 1). | 1 |
| S02, S03 | Nothing distinguishable from the baseline. Index definitions and index usage are never logged. | 0 |
| S04 | The bloated scan was listed but unremarkable (58 ms). Because the scenario disables autovacuum, the autovacuum section — the only log evidence of dead tuples — was empty. | 0 |
| S05 | Five "checkpoints occurring too frequently" warnings; **all five checkpoints were triggered by WAL volume** (Figure 2), plus 72 temp files (70.2 MB). | 1 |
| S06 | Both non-SARGable queries appeared among the slowest (108.7 ms and 24.3 ms average), with no indication why. | 1 |
| S07 | 30 temp files attributed to the join queries; the join queries ranked slowest. The text cast that disables the index is invisible in a log. | 1 |
| S08 | Temp files of 30–33 MiB each, attributed to the deep-`OFFSET` sort query by text and timestamp (Figure 3). | 1 |

> **Figure 1.** `reports/screenshots/pgbadger/pgbadger_s01_time_consuming_queries.png` — S01 query ranked first by total time.
> **Figure 2.** `reports/screenshots/pgbadger/pgbadger_s05_checkpoint_causes.png` — all S05 checkpoints caused by WAL volume.
> **Figure 3.** `reports/screenshots/pgbadger/pgbadger_s08_temp_file_queries.png` — temp files attributed to the S08 sort.

**Assessment.** pgBadger's distinctive strength is ranking queries by *total* time — frequency multiplied by duration. The S01 query was not slow in isolation (about 70 ms), yet it consumed 92% of database time because it ran 780 times; a tool that examines one query at a time would not reveal this. Its temp-file and checkpoint sections diagnose S08 and S05 almost directly. It scored no 2s because it never recommends anything: it shows evidence and leaves the conclusion to the reader. It is blind to S02–S04 because index definitions, index usage and dead tuples do not appear in logs. One limitation matters particularly in practice: production servers usually log only statements slower than a threshold (for example 250 ms), and at such a threshold the S01 query would not have been logged at all.

Ratings: bottleneck identification 4, index analysis 1, tuning recommendations 1, reporting 5.

### 8.3 pgMustard
*(P1 – Mrida Hingmire.)*

**Setup and cost.** pgMustard runs in the browser and requires sign-in with a GitHub or Google account. Its free trial allows reviews of **five of the user's own plans**; after that, a Pro licence costs €95 per year, a Team licence €500 per year, and a free licence can be requested for non-commercial or student use. Plans are submitted to an external service, which matters in production because they contain SQL text and table names. Plans were exported with `EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS, FORMAT JSON)` so that pgMustard could see any non-default settings. Installation effort is negligible, but each analysis is manual, covers one query, and requires the slow query to have been found first by other means.

**Choice of plans.** The trial's five reviews were spent on the five scenarios that are visible in a single plan: S01, S04, S06, S07 and S08. S02, S03 and S05 concern catalog and configuration state that does not appear in a query plan.

**Results.** Table 7 lists pgMustard's top tips and our assessment.

**Table 7. pgMustard results (score 7/16).**

| Scenario | Top tips (stars out of 5) | Assessment | Score |
|---|---|---|---:|
| S01 | **Index Potential 5.0** on the sequential scan of `orders`; parallelism 2.5; row estimate off 16× 2.4 | Correct node and correct fix. The filter it flags is exactly the composite index that gave a 46.5× speed-up in Experiment 1. The row-estimate tip is an artefact of `LIMIT`. | 2 |
| S04 | **Index Potential 4.5**; parallelism 2.6; **Read Efficiency 2.4** | Read Efficiency is pgMustard's bloat signal and correctly detects the extra pages read (18,087 blocks against about 13,600 for the healthy table) — but it ranks third, below an index tip that would not help a scan returning 20% of the table. `VACUUM` is never suggested. | 1 |
| S06 | **Index Potential 5.0**; row estimate off 100× 3.9 | Right operation, incomplete fix: an index on `email` already exists and is unusable only because of `LOWER()`. The tool does not say that an expression index or rewrite is needed. | 1 |
| S07 | **Row estimate off 130× 3.8** on the hash join; cache 10.6% 3.5; parallelism 2.8 | The misestimate is caused by the `::text` cast, so the right node is flagged, but the cast itself is never named. The cache tip reflected how our plan was captured, not the scenario. | 1 |
| S08 | **Rows Discarded 100,000 5.0** (the deep `OFFSET`); **Index Potential 5.0** on the sort; **Operation on Disk 4.6** | All three tips are genuine, and their order matches what we measured in Experiment 1: the order-providing index (ranked higher) gave 1.9–2.9×, while more memory for the on-disk sort did not help. | 2 |
| S02, S03, S05 | not submitted | outside a single plan | 0 |

> **Figure 4.** `reports/screenshots/pgmustard/pgmustard_s01_overview.png` — S01 plan and top tips.
> **Figure 5.** `reports/screenshots/pgmustard/pgmustard_s08_overview.png` — S08 tips ranking the index fix above the disk spill.

**Assessment.** pgMustard was the most useful tool for explaining *why* a known slow query is slow. In S01 and S08 its top-ranked advice matched the fixes our experiments confirmed, and in S08 its ranking even agreed with the measured outcome. It was weaker when the root cause lay in the shape of a predicate (the function in S06, the cast in S07): it marked the right operation but described a symptom. Some tips are noise — a "scope for increased parallelism" tip appeared on all five plans and was never the right fix — so its output still requires judgement. It finds nothing on its own initiative: a user must first know which query to analyse.

Ratings: bottleneck identification 4, index analysis 3, tuning recommendations 3, reporting 3.

### 8.4 dbForge Studio for PostgreSQL
*(P3 – Atika Hussain.)*

**Setup and cost.** dbForge Studio is a commercial Windows application from Devart. Its free Express edition does not include the Query Profiler, which is available in the Standard edition (from US$89.95 per year) and Professional edition (from US$139.95 per year); we evaluated it with the 30-day Professional trial. Setup consisted of installing the application, activating the trial and creating a connection profile to the Docker database. Because a Windows installation of PostgreSQL already occupied port 5432 on the evaluating machine, the container was mapped to host port 5433. Its AI Assistant is licensed separately and was not evaluated.

**Method.** The official probe for each scenario was run in the SQL editor and examined with the Query Profiler's Plan Diagram, Plan Tree and Top Operations views. Where a scenario's evidence lies in the catalog (S02–S05), we noted whether the tool raised any warning by itself; catalog queries we typed into the editor were recorded as manual evidence and earned no score.

**Table 8. dbForge results (score 4/16).**

| Scenario | Observation | Score |
|---|---|---:|
| S01 | Plan view shows the parallel sequential scan carrying 94% of estimated cost; no index suggestion. | 1 |
| S02 | Duplicate indexes visible only through a catalog query we wrote (each duplicate 3,776 kB); no native warning. | 0 |
| S03 | Zero-scan indexes visible only through a statistics query we wrote; no native warning. | 0 |
| S04 | Bloat (159,978 dead tuples, 22.7% dead space) visible only through `pgstattuple`. | 0 |
| S05 | Degraded settings visible through `pg_settings`; the profiler showed no configuration diagnosis. | 0 |
| S06 | Plan shows the sequential scan and a 100-vs-1 row misestimate for `LOWER(email)`. | 1 |
| S07 | Plan shows the cast join and hash node times; no indication that the cast is the cause. | 1 |
| S08 | Plan shows the large sorts; temp-file totals visible only through database statistics. | 1 |

> **Figure 6.** `reports/screenshots/dbforge/official_S07_typecast_join.png` — dbForge plan for the S07 cast join.

**Assessment.** dbForge's profiler makes plans easy to read and explore interactively, and having the editor, schema browser and plan viewer in one application is convenient for investigation. However, it offered no native advice in any scenario: every diagnosis came from the evaluator reading a plan or writing catalog SQL. Its "Percent Cost" column is the planner's *estimated* share of cost, not measured time, and can be misleading if read as elapsed time. Setup time, export features and the tool's own overhead were not measured.

Ratings: bottleneck identification 3, index analysis 2, tuning recommendations 1, reporting 3.

### 8.5 postgresqltuner
**[P2 – to write]** *(Jasnav Bajaj.)* Cover: setup (Perl and `DBD::Pg`, or a container), what it can and cannot see when PostgreSQL runs in Docker (host memory, CPU and kernel settings), raw output per scenario, recommendations classified as useful / inaccurate / not applicable, score 0–2 per scenario and 1–5 ratings, licence (GPLv3, free). Particularly important: whether it detects S02, S03, S04 and S05, which none of the other three tools did.

---

## 9. Cross-Tool Comparison
*(P3 – Atika Hussain.)*

**Table 9. Detection scores (0–2 per scenario).**

| Scenario | pgBadger | pgMustard | dbForge | postgresqltuner |
|---|---:|---:|---:|---:|
| S01 Missing index | 1 | **2** | 1 | [P2] |
| S02 Duplicate indexes | 0 | 0 | 0 | [P2] |
| S03 Unused indexes | 0 | 0 | 0 | [P2] |
| S04 Table bloat | 0 | 1 | 0 | [P2] |
| S05 Poor configuration | **1** | 0 | 0 | [P2] |
| S06 Non-SARGable scan | 1 | 1 | 1 | [P2] |
| S07 Inefficient joins | 1 | 1 | 1 | [P2] |
| S08 Sort spills | 1 | **2** | 1 | [P2] |
| **Total / 16** | **5** | **7** | **4** | **[P2]** |

**Table 10. Capability ratings (1–5).**

| Criterion | pgBadger | pgMustard | dbForge | postgresqltuner |
|---|---:|---:|---:|---:|
| Bottleneck identification | 4 | 4 | 3 | [P2] |
| Index analysis | 1 | 3 | 2 | [P2] |
| Tuning recommendations | 1 | 3 | 1 | [P2] |
| Reporting | 5 | 3 | 3 | [P2] |
| **Total / 20** | **11** | **13** | **9** | **[P2]** |

> **Figure 7.** A heat-map of Table 9 is recommended once the postgresqltuner column is complete.

**Each tool's coverage follows its data source.** pgBadger, which reads logs, was strongest on workload-wide symptoms: it alone revealed that the S01 query consumed 92% of database time, and it alone tied S05's checkpoints to WAL volume. pgMustard, which reads plans, was strongest on single-query causes and the only tool to score 2 in any scenario. dbForge showed the same plan evidence as pgMustard in a more interactive form, but without advice.

**Shared blind spot.** S02 (duplicate indexes) and S03 (unused indexes) were missed by all three tools, and S04 (bloat) almost entirely. These are properties of the catalog and storage, not of any query, and in our evaluation they were visible only through the statistics views of Section 8.1 [P2: and/or postgresqltuner]. A DBA relying only on log or plan analysis would never see them.

**Identifying a problem is not recommending a fix.** pgBadger never recommends; dbForge offered no native recommendation; pgMustard's recommendations were confirmed by experiment in S01 and S08, incomplete in S06 and S07, and pointed in the wrong direction in S04. The clearest example of the gap is S07: every tool flagged the join, but **no tool named its cause — a `::text` cast that prevents the use of an index — yet removing that cast produced the largest improvement measured in the whole project** (Section 10.3).

**A combined workflow.** The tools are complementary rather than interchangeable: (1) use pgBadger (or `pg_stat_statements`) to *find* which statements consume the most time; (2) use pgMustard or dbForge to *explain* the top statement's plan; (3) use the statistics views [and postgresqltuner] to *audit* what no query reveals — duplicate and unused indexes, bloat and configuration; (4) *verify* every change with a before/after benchmark.

> **Figure 8.** `reports/figures/architecture/combined_tuning_workflow.png` — combined tuning workflow.

---

## 10. Optimization Experiments

### 10.1 Experiment 1: Missing Index (S01) and Sorts Spilling to Disk (S08)
*(P1 – Mrida Hingmire.)*

**Method.** For each condition, every query was measured in three independent runs of five `EXPLAIN (ANALYZE, BUFFERS)` executions after one unrecorded warm-up, giving 15 timed executions per query. S01 was also measured at workload level with the benchmark harness (3 × 60 s, 10 clients), because its query is part of the transactional script. The whole experiment was executed three times; Table 14 shows that the conclusions agree across all three passes. The canonical results come from the final pass on the clean dataset.

#### S01: missing composite index
The baseline schema has no index supporting the S01 filter, so each query scanned all 13,500 pages of `orders` and discarded about 166,000 rows to return a handful. The fix was a composite index whose column order matches the filter and the sort:

```sql
CREATE INDEX idx_orders_status_date ON orders (order_status, order_date DESC);  -- 19 MB
```

**Table 11. S01 query-level results (mean of 3 runs ± SD, ms).**

| Query | Before (Seq Scan) | After (Index Scan) | Speed-up | Rows removed by filter | Buffers |
|---|---:|---:|---:|---|---|
| Q1 RETURNED since 2025, top 100 | 49.58 ± 6.04 | **1.07 ± 0.05** | **46.5×** | 166,035 → 0 | 13,601 → 104 |
| Q2 CANCELLED + priority aggregate | 55.01 ± 5.44 | 36.04 ± 3.48 | 1.5× | 166,275 → 13,760 | 13,527 → 15,011 |
| Q3 PENDING in June 2024 | 51.76 ± 5.56 | 5.77 ± 0.20 | 9.0× | 166,375 → 0 | 13,527 → 882 |

The plan for Q1 changed from *Limit → Sort (top-N) → Sequential Scan* to *Limit → Index Scan*: because the index stores rows in `order_date DESC` order within each status, the sort disappears and the scan stops after 100 rows. Q2 improved only 1.5× because it aggregates every CANCELLED order with a priority flag; the index narrows the rows to visit but must still fetch many of them, so it actually touched more buffers than the sequential scan.

**Table 12. S01 workload-level results (3 × 60 s, 10 clients).**

| Metric | Before | After | Change |
|---|---:|---:|---:|
| Throughput (TPS) | 86.8 | **1,742.7** | **20.1×** |
| Average latency (ms) | 115.5 | 5.7 | −95.0% |
| p95 latency (ms) | 184.3 | 7.0 | −96.2% |
| Blocks read from disk (mean per run) | 104,764 | 0.7 | −100% |

Per-run throughput was 81.1 / 87.1 / 92.1 TPS before and 1,787.5 / 1,752.5 / 1,688.3 TPS after, so the ranges do not overlap.

> **Figure 9.** `reports/figures/experiment1/s01_workload_tps_p95.png` — S01 throughput and p95 latency, with individual runs.
> **Figure 10.** `reports/figures/experiment1/s01_query_times.png` — S01 query execution times.

**Did the expected improvement occur? Yes.** The single unindexed statement dominated the whole workload — consistent with pgBadger attributing 92% of database time to it — so indexing it raised throughput twenty-fold.

#### S08: sorts spilling to disk
S08 runs two analytical queries that sort large result sets: Q1 orders all 500,000 orders and skips the first 100,000 (`LIMIT 500 OFFSET 100000`), and Q2 ranks orders within each region using a window function. Under the scenario's `work_mem` of 256 kB both sorts spill to temporary files. We compared four conditions: the scenario (256 kB), the lab baseline (4 MB), the textbook fix of raising memory (**v1**, 32 MB), and an alternative fix (**v2**) that adds indexes which return rows already in the required order, leaving `work_mem` at 4 MB:

```sql
CREATE INDEX idx_orders_amount_date ON orders (total_amount DESC, order_date DESC);                 -- 15 MB
CREATE INDEX idx_orders_region_amount_id ON orders (shipping_region, total_amount DESC, order_id)
    INCLUDE (customer_id, order_date);                                                            -- 28 MB
```

**Table 13. S08 results (mean of 3 runs ± SD, ms; temp files per run).**

| Condition | Q1 deep-OFFSET sort | Q1 temp files | Q2 window sort | Q2 temp files |
|---|---:|---:|---:|---:|
| Scenario, `work_mem` 256 kB | 709.4 ± 10.2 | 15 | 1,019.0 ± 4.5 | 5 |
| Baseline, `work_mem` 4 MB | 522.5 ± 5.8 | 15 | 934.9 ± 5.7 | 5 |
| **v1**, `work_mem` 32 MB | 758.6 ± 3.0 | **15 (still spills)** | 983.6 ± 28.1 | **0** |
| **v2**, indexes, `work_mem` 4 MB | **271.9 ± 15.9** | **0** | **323.3 ± 3.4** | **0** |

> **Figure 11.** `reports/figures/experiment1/s08_conditions.png` — S08 execution time under the four conditions.

**The textbook fix did not produce the expected improvement.** Q1's sort needs more than 32 MB, so it still spilled — and it was *slower* than at 4 MB in all three passes. A likely explanation is that larger in-memory sort runs cost more CPU and cache time than they save in I/O; we did not investigate further. For Q2 the extra memory removed the spill entirely, yet runtime did not improve, because the spill at 4 MB was small (about 7.6 MB) and the real cost was sorting 212,000 rows, wherever it happened.

**Avoiding the sort is what worked.** With v2, Q1's plan became an *Incremental Sort* over an index scan (only ties are sorted, in small groups in memory) and Q2's became an *Index Only Scan* feeding the window function with no sort at all. Q1 ran 1.9× faster than baseline and Q2 2.9× faster, with zero temporary files. The cost is 43 MB of extra index storage and extra work on every write to `orders`. Q1 still walks about 100,000 index entries because of its `OFFSET`; the remaining fix is a query rewrite to keyset pagination (`WHERE (total_amount, order_date) < (…) ORDER BY … LIMIT 500`), which no index or setting can replace.

**Implication for the tools.** A "spill to disk" signal — pgBadger's temp-file report or pgMustard's "Operation on Disk" — correctly identified the symptom, but the obvious remedy for it was wrong for one query and useless for the other. pgMustard's ranking, which placed the index tip above the disk tip, agreed with our measurements.

**Table 14. Reproducibility across three passes.**

| Pass | Dataset | S01 TPS before → after | S08 Q1: 4 MB / 32 MB / v2 (ms) | S08 Q2: 4 MB / 32 MB / v2 (ms) |
|---|---|---|---|---|
| 1 | `notes` altered by earlier S04 runs | 92.2 → 1,819.8 | 544 / 702 / – | 944 / 937 / – |
| 2 (S08 only) | same | – | 526 / 677 / 227 | 906 / 907 / 316 |
| **3 (canonical)** | **clean** | **86.8 → 1,742.7** | **523 / 759 / 272** | **935 / 984 / 323** |

**Table 15. Did the expected improvement occur?**

| Scenario | Expected | Observed |
|---|---|---|
| S01 | Index scan replaces sequential scan; large latency and throughput gain | **Yes**: Q1 46.5×, throughput 20.1×, p95 −96.2% |
| S08 v1 (`work_mem` 32 MB) | Spills disappear, queries faster | **No**: Q1 still spills and is slower; Q2's spill removed with no speed-up |
| S08 v2 (indexes) | Sorts avoided | **Yes**: 1.9–2.9× faster than baseline, no temp files |

### 10.2 Experiment 2: Duplicate Indexes, Unused Indexes and Bloat (S02–S04)
**[P2 – to write]** *(Jasnav Bajaj.)* Cover: initial condition and evidence (after re-capturing valid S02–S04 probes); the optimization for each (drop duplicates, drop unused indexes, `VACUUM`/`VACUUM FULL`); before/after measurements, 3 runs each — write throughput and index/table size for S02/S03, scan buffers and time for S04; whether the expected improvement was measurable.

### 10.3 Experiment 3: Configuration, Sequential Scans and Joins (S05–S07)
*(P3 – Atika Hussain.)*

**Method.** Six cases were tested, two per scenario. Each condition was measured three times with one warm-up execution per measurement, alternating the order of "before" and "after" between repetitions to avoid systematic drift. All changes were session-local or made inside transactions that were rolled back, so no global configuration was altered; all 36 measured plans were retained and checked. Index creation time and write overhead were not included in the measured times. Three representative cases were then repeated under concurrent load (10 clients, 2 threads, 60 s, 3 repetitions per condition, each transaction running one scenario query); all 100,183 logged transactions completed without failure.

**Table 16. Experiment 3, query level (mean of 3 runs ± SD, ms).**

| Case | Change | Before | After | Reduction |
|---|---|---:|---:|---:|
| S05 memory | `work_mem` 256 kB → 4 MB | 161.2 ± 11.1 | 132.5 ± 15.2 | 17.8% |
| S05 planner cost | `random_page_cost` 4.0 → 1.1 | 118.1 ± 4.9 | 105.1 ± 9.0 | 11.0% |
| S06 email | expression index on `LOWER(email)` | 8.98 ± 0.73 | **0.03 ± 0.01** | **99.7%** |
| S06 year | `EXTRACT(YEAR …)` → half-open date range | 34.2 ± 3.9 | 25.1 ± 2.6 | 26.6% |
| S07 cast join | remove `::text` casts | 42.7 ± 3.5 | **5.4 ± 0.5** | **87.5%** |
| S07 hash memory | `work_mem` 512 kB → 4 MB | 103.0 ± 11.2 | 86.1 ± 2.0 | 16.3% |

**Table 17. Experiment 3, concurrent workload (3 × 60 s, 10 clients).**

| Case | TPS before → after | Avg latency (ms) | Mean run p95 (ms) |
|---|---|---|---|
| S05 memory | 5.31 → 6.32 (+19.1%) | 1,882.5 → 1,582.2 | 3,374.1 → 3,012.0 |
| S06 year | 25.84 → 32.29 (+25.0%) | 387.0 → 310.8 | 679.9 → 557.4 |
| S07 cast join | **21.10 → 465.07 (22.0×)** | 474.0 → 21.6 | 827.1 → 42.3 |

> **Figure 12.** `reports/figures/experiment3/execution_time.png` — query-level execution time.
> **Figure 13.** `reports/figures/experiment3/concurrent_tps.png` — concurrent throughput.

**Interpretation.**
- **S05 memory.** Raising `work_mem` reduced the hash join from four batches to one and eliminated temporary writes (2,151 blocks per execution to zero), with the same plan structure otherwise. The improvement is consistent with removing the spill, although the first paired run was slightly slower after the change, a reminder of run-to-run variability.
- **S05 planner cost.** Lowering `random_page_cost` produced a lower mean time, but the plan, the buffer counts and the temporary blocks were all unchanged. Since nothing in the execution changed, the timing difference cannot be attributed to the setting; this result is **inconclusive**.
- **S06 email.** The expression index replaced the sequential scan with an index lookup, and buffer hits fell from 430 to 4. This is the fix pgMustard's "index potential" tip hinted at without specifying that an *expression* index was needed.
- **S06 year.** Rewriting the predicate as a date range reduced execution time but the sequential scan remained; the gain comes from avoiding per-row date extraction, not from a new access path.
- **S07 cast join.** Comparing integers directly let the planner use the existing index on `orders.customer_id` through a nested loop over the 108 VIP customers, reducing buffer hits from 14,863 to 3,371. Under concurrent load throughput rose 22-fold — the largest improvement measured in the project, for a cause none of the evaluated tools named.
- **S07 hash memory.** More memory removed the hash join's second batch and its temporary writes while keeping the hash join.

**Did the expected improvements occur?** Yes for the S05 memory change, both S06 changes and both S07 changes; inconclusive for the S05 planner-cost change. These results apply to the specific queries and laboratory tested; isolated session settings are not a full server-configuration experiment, and no statistical significance is claimed from three runs.

---

## 11. Monitoring Overhead
**[P2 – to write]** *(Jasnav Bajaj.)* Cover: the three logging profiles (`minimal_obs`, `stats_and_slow_logs`, `full_pgbadger_logging`); TPS and latency under each, 3 runs; the cost of full statement logging that pgBadger needs; on-demand tools (pgMustard, dbForge, postgresqltuner) as one-off costs; limitations of the measurement. Useful context from P1: full logging produced a 364 MB log in one day (Section 8.2).

---

## 12. Challenges
*(Shared. P1 and P3 items written; add P2's.)*

**Silent contamination between scenarios.** The S04 bloat scenario appends a marker to the `notes` column of 120,000 rows, and its original restore script did not remove it. After four S04 runs every affected row carried the marker four times — and S08 sorts on `notes`, so S08's data had silently changed. We found this only because Experiment 1's first two passes gave slightly different numbers from expectations. The restore script was fixed to strip the marker, and the canonical Experiment 1 pass was repeated on clean data. The lesson is that "restore" scripts must be verified, not assumed.

**Tools that fail without errors.** pgBadger produced an empty report, not an error, whenever its log-prefix setting did not exactly match PostgreSQL's. Diagnosing this took longer than any other part of its setup.

**Log volume.** Logging every statement, which pgBadger needs to see frequent fast queries, produced 364 MB of logs in one day and made each report take about two and a half minutes even for a 15-second window.

**Two PostgreSQL servers on one port.** On two team members' machines a Windows installation of PostgreSQL also listened on port 5432. GUI clients connected to it instead of the Docker database and reported "password authentication failed" for a correct password, while our Python scripts, which run commands inside the container, worked normally. The fix was to stop the Windows service on one machine and map the container to port 5433 on another.

**Trial limits shaped the evaluation.** pgMustard's five free reviews forced us to choose which scenarios to submit and left none for before/after control plans. dbForge's profiler required the 30-day Professional trial.

**Separating the tool from the analyst.** It is easy to credit a tool with a finding that the evaluator produced — for example by typing a catalog query into dbForge's editor. We had to define and apply a strict rule (Section 4.5) so that scores remained comparable between tools.

**Advice that backfired.** Raising `work_mem`, the standard response to a sort spilling to disk, made one S08 query slower. Without a before/after measurement this would have been recorded as a success.

**Cold caches.** The first run of every benchmark was noticeably slower because it read the table from disk. We added a warm-up option to the harness. One exported plan (S07) was captured cold, which caused a misleading cache tip in pgMustard; we report it as such rather than hiding it.

**Different machines, different numbers.** A baseline on one machine ran at 50–74 TPS and declined across runs, while another ran at about 100 TPS. We stopped comparing absolute numbers between machines and made every comparison within one machine and session.

**Inconsistent scenario numbering.** The task division and the repository numbered some scenarios differently (for example, which ID meant joins). We resolved this by following the repository's IDs throughout.

**Interactive GUI caveats.** An early dbForge timing was affected by its result-pagination mode, and a leftover S03 index changed the S06 plan until the S03 restore was repeated.

[P2: add challenges from dataset generation, postgresqltuner in Docker, Experiment 2 and the overhead experiment.]

## 13. Limitations
*(Shared.)*
- Each experiment ran on one machine with three runs per condition, warm caches and fixed concurrency. Three runs show consistency but are not enough for formal significance testing.
- Data and workload are synthetic. Real workloads mix many more query types and data distributions, and tools may behave differently on them.
- Full statement logging was enabled during all benchmarks, so absolute numbers include its overhead; comparisons are valid because both sides of each comparison used the same setting.
- Tool versions, features and prices are as observed in November–December 2026.
- pgMustard's tips were assessed from their titles and the operations they were attached to; tip details were not expanded. Only five plans could be reviewed.
- dbForge was evaluated with a trial edition; features of other editions were not tested.
- Experiment 3 isolated individual settings within sessions; it is not a full server-configuration study.

## 14. Conclusion
*(Shared. Revisit once postgresqltuner's results are in.)*

We evaluated the PostgreSQL tuning tools from the course readings against eight problems whose correct diagnosis was known, and tested the fixes those problems called for. Three conclusions stand out.

First, **what a tool can detect is determined by the data it reads.** pgBadger, reading logs, is best at showing where a workload spends its time; pgMustard, reading plans, is best at explaining a single slow query; neither can see problems that live in the catalog — duplicate and unused indexes, and bloat — which only the statistics views [and postgresqltuner] revealed.

Second, **detection is not diagnosis, and diagnosis is not a fix.** The tools pointed to the right place more often than they named the right cause, and the advice they implied was not always correct. The largest improvement we measured, a 22-fold throughput increase from removing a type cast in a join, was for a cause no tool named, and the textbook remedy for sorts spilling to disk made one query slower.

Third, **the tools are complementary.** A practical approach uses a log analyser to find what is expensive, a plan analyser to explain it, catalog and statistics checks to find what no query reveals, and a before/after benchmark to confirm that each change actually helps.

---

## References
*(Format to the course's citation style.)*
1. Devart. *dbForge Studio for PostgreSQL*. https://www.devart.com/dbforge/postgresql/studio/ (accessed December 2026).
2. jfcoz. *postgresqltuner*. https://github.com/jfcoz/postgresqltuner (accessed December 2026).
3. Darold, G. *pgBadger: a fast PostgreSQL log analysis report*. https://pgbadger.darold.net/ (accessed December 2026).
4. pgMustard. *pgMustard: PostgreSQL query plan visualisation and tips*. https://www.pgmustard.com/ (pricing accessed December 2026).
5. PostgreSQL Global Development Group. *PostgreSQL 17 Documentation: The Cumulative Statistics System*. https://www.postgresql.org/docs/17/monitoring-stats.html
6. PostgreSQL Global Development Group. *PostgreSQL 17 Documentation: Run-time Statistics*. https://www.postgresql.org/docs/17/runtime-config-statistics.html
7. PostgreSQL Global Development Group. *PostgreSQL 17 Documentation: pg_stat_statements*. https://www.postgresql.org/docs/17/pgstatstatements.html
8. PostgreSQL Global Development Group. *PostgreSQL 17 Documentation: pgbench*. https://www.postgresql.org/docs/17/pgbench.html

---

## Appendix A. Reproducing the Results
All code, scenario scripts, raw results and figures are in the project repository. From a clean machine with Docker and Python 3.10+:

```powershell
git clone https://github.com/mhingmire/PostgreSQL-Tuning-Tools-Group16.git
cd PostgreSQL-Tuning-Tools-Group16
Copy-Item .env.example .env          # then set POSTGRES_PASSWORD
docker compose up -d                 # wait for "healthy"
Get-Content database\seed\01_generate_order_data.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
python database\seed\02_init_pgbench.py
python workload\benchmark_scripts\run_benchmark.py --label baseline --workload custom_orders --runs 3
python experiments\optimization\run_experiment1.py
python experiments\optimization\run_experiment3.py --runs 3
python reports\figures\plot_experiment1.py
```

**Dataset fingerprint.** Because the seed is deterministic, every machine should produce identical data. The query in `documentation/reproducibility/clean_machine_reproducibility.md` returns, for the clean dataset: `orders` 500,000 rows, `sum(total_amount)` 628,388,933.59, MD5 `8484001e7f8b34d4ccd53290deda2002`; `customers` 20,000 rows, MD5 `bc9ab82f458241dcd58d2351f1f65754`. A clean-environment test on 2026-12-06 — a fresh clone into an empty folder with a new container and volume — reproduced identical fingerprints and a baseline of 88.6 / 101.1 / 93.7 TPS (3 × 30 s), consistent with Table 4. [Add the fingerprint results from the other two machines.]

## Appendix B. Evidence Index

| Evidence | Location |
|---|---|
| Tool evaluations | `tools/{pgBadger,pgMustard,dbForge,postgresqltuner}/EVALUATION.md` |
| Ground-truth matrix and cross-tool comparison | `experiments/tool_evaluations/` |
| pgBadger HTML reports | `reports/tool_reports/pgbadger_*.html` |
| pgMustard plans and screenshots | `tools/pgMustard/exported_plans/`, `reports/screenshots/pgmustard/` |
| dbForge screenshots | `reports/screenshots/dbforge/` |
| Experiment write-ups | `experiments/optimization/EXPERIMENT1_S01_S08.md`, `EXPERIMENT3_FINDINGS.md` |
| Processed and raw benchmark results | `results/processed/`, `results/raw/` |
| Figures | `reports/figures/experiment1/`, `reports/figures/experiment3/`, `reports/figures/architecture/` |

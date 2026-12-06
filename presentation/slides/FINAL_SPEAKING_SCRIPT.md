# Group 16 — presentation speaking script

**Target duration: 14 minutes 10 seconds, including demo.** Add a short transition buffer; rehearse to stay below 15 minutes. Slides 20–23 are backup only.

Source: finalbranch archive 2d1ac213. Bracketed demo actions are not spoken. The live timing is illustrative; use actual output.

## Slide 1 — Mrida (0:25)

Hello everyone. We are Group 16: Mrida Hingmire, Jasnav Bajaj and Atika Hussain. Our project evaluates PostgreSQL tuning tools against controlled ground truth. Instead of accepting vendor claims, we deliberately created eight performance problems, observed what four tools could detect, and measured whether the fixes actually improved performance. We will explain the architecture, methodology, findings and a practical demonstration.

## Slide 2 — Mrida (0:35)

We chose PostgreSQL because it is an open-source relational database with a sophisticated optimizer, transactional storage, and extensive observability. A database administrator can use logs, execution plans, or catalog statistics, but each gives only part of the picture. Our question is not simply which product has the most features. It is which tool can identify a known problem, explain the cause, and suggest an intervention that works under controlled conditions. This combines architectural analysis with a practical case study.

## Slide 3 — Mrida (0:55)

Follow the arrows in this diagram. A client sends SQL to a PostgreSQL backend process. The parser checks syntax and builds a query tree; rewriting applies rules and the planner compares alternative scans, joins and sorts using statistics and estimated costs. The executor follows the chosen plan and accesses heap or index pages through shared buffers. If a page is not cached, the operating system or storage supplies it. Work memory is allocated for individual sort or hash operations, so multiple operations and clients can multiply memory demand. Writes generate write-ahead log records before dirty data pages are persisted. Checkpoints flush pages, while background maintenance such as autovacuum handles obsolete tuple versions. This architecture explains why missing indexes, poor memory settings and bloat manifest in different ways.

## Slide 4 — Mrida (0:40)

PostgreSQL stores rows in heap pages and uses indexes such as B-trees to locate rows efficiently. Indexes reduce read work but must also be maintained when rows change. MVCC uses tuple versions and snapshots to allow concurrent transactions, while WAL supports durability and recovery. ANALYZE supplies planner statistics; VACUUM makes obsolete tuple space reusable. For scalability PostgreSQL supports parallel query execution, partitioning and replication. Authentication, role privileges and access controls support security. Our lab investigates the storage and query mechanisms directly, but we did not benchmark replication or perform security penetration tests. Those are architectural capabilities, not experimental conclusions.

## Slide 5 — Jasnav (0:40)

Our case study uses PostgreSQL 17 in Docker with deterministic synthetic retail data: twenty thousand customers and five hundred thousand orders, alongside pgbench scale fifty. The custom workload combines order retrieval, customer aggregation and loyalty updates. For the concurrent experiments we used ten clients, two threads and sixty seconds, with three runs per condition. We also measured individual plans and targeted writes where appropriate. We saved raw logs, plans, configuration evidence and processed summaries, allowing the results to be traced to the original measurements.

## Slide 6 — Jasnav (0:40)

We created eight problems one at a time: missing, duplicate and unused indexes; table bloat; degraded configuration; non-SARGable predicates; inefficient joins; and sorts that spill to disk. For each scenario the setup introduces a known defect, the probe confirms it, tools collect evidence, and the restore script returns the database to the intended state. We use three levels of detection: zero for missed, one for a symptom or partial finding, and two for a correct cause with a useful fix. SQL written manually is ground truth, not automatic tool detection.

## Slide 7 — Atika (0:40)

The four tools have very different evidence sources. pgBadger aggregates PostgreSQL server logs and reveals expensive statements across a workload. pgMustard examines one execution plan and ranks tips. dbForge Studio is a desktop SQL environment with visual profiling and actual execution statistics. postgresqltuner is a lightweight catalog and configuration audit. We also used PostgreSQL statistics views independently to verify the evidence. For example, pg_stat_user_indexes shows recorded index scans, while pgstattuple measures dead tuples. The key idea is that an interface cannot diagnose a problem that its underlying data does not reveal.

## Slide 8 — Mrida (0:40)

Here are two examples. pgBadger found that the S01 query accounted for ninety-two percent of captured database time: roughly seven hundred eighty calls at seventy-one milliseconds each. This shows why frequency matters as much as individual latency. pgMustard then examined the execution plan and identified index potential. It also ranked the index remedy for S08 above the disk-spill remedy, which agreed with our measurements. However, its parallelism tips appeared repeatedly and were not the actual solution. The free trial also limited us to five plans. These tools complement one another rather than replace each other.

## Slide 9 — Atika / Jasnav (0:45)

ATIKA: In my dbForge evaluation, the visual plan exposed expensive scans, joins and sorts. Here the costly hash join is visible, but the tool did not name the text cast as its root cause. I also checked catalog evidence for duplicate indexes and bloat manually; I did not award automatic detection credit for SQL I wrote myself.

JASNAV: postgresqltuner flagged unused indexes and a partial effective-cache-size problem. It did not directly recognize duplicates or bloat. Its warnings can also reflect a statistics reset or deliberate lab settings, so we compared each scenario report with the healthy baseline.

## Slide 10 — Atika (0:40)

This heatmap summarizes our final evidence-reviewed results: pgBadger five out of sixteen, pgMustard seven, dbForge four, and postgresqltuner four. The latter earns one for the generic warning in S02, two for unused indexes and removal advice in S03, and one for partial configuration evidence in S05. We credit symptoms separately from correct causes. No scenario earned a full score from more than one tool. Notice that none of the tools diagnosed the actual type cast in S07, even though that turned out to be one of our most important optimizations.

## Slide 11 — Mrida (0:40)

Experiment One tests a missing composite index. The query filters by order status and date, orders by date descending, and returns one hundred rows. Without the supporting index, PostgreSQL scans and sorts many rows. With the composite index, it can seek into the matching range and return rows in the required order. Mean query time fell from 49.58 to 1.07 milliseconds, and mixed workload throughput rose from 86.8 to 1,742.7 transactions per second. The trade-off is extra index storage and write maintenance. This workload mainly measures reads, so we evaluate index write cost separately.

## Slide 12 — Mrida (0:35)

In S08 we tried more work memory because the plans spilled to disk. Raising it from four to thirty-two megabytes did not consistently improve time: the deep-offset query actually became slower. Indexes that provide the required ordering performed better, reducing the offset query from about 523 to 272 milliseconds and the window query from 935 to 323. The additional indexes required about forty-three megabytes. This is an important negative result: removing a spill does not guarantee a speedup.

## Slide 13 — Jasnav (0:55)

Experiment Two investigates index maintenance and table bloat. The original before-and-after workload was confounded by a status/date index from S01, so the team retained those results for transparency but did not use them for causal conclusions. Mrida reran the experiment using targeted measurements. We measured twenty-thousand-row inserts in rolled-back transactions, with three paired runs and five measured executions after warm-up. Removing duplicates reduced insert time from 643.3 to 476.6 milliseconds and WAL by forty-one percent. Removing unused indexes reduced time from 726.2 to 457.3 milliseconds and WAL by thirty-three percent. For bloat, VACUUM FULL reduced heap size and buffers touched by around twenty-five percent, but scan time barely changed and was within run-to-run variation. This shows that storage and latency improvements are separate outcomes.

## Slide 14 — Atika (0:50)

For Experiment Three, I evaluated six paired query optimizations across S05, S06 and S07. Each was measured three times before and after, using EXPLAIN ANALYZE and buffer evidence. Higher work memory removed hash batching and temporary writes in the memory tests. For S06, an expression index on lower email changed a sequential scan into indexed access, reducing execution time by almost ninety-nine point seven percent. Rewriting the year predicate as a date range reduced time by twenty-six point six percent even though the sequential scan remained. Removing a text cast improved the join by eighty-seven point five percent. The planner-cost experiment retained the same plan and buffer counts, so its timing difference is inconclusive rather than a confirmed optimization.

## Slide 15 — Atika (0:45)

Let me explain the S07 result in more detail. The original query compared customer IDs after converting both sides to text. This prevented direct use of the existing integer customer-ID index for this join. Comparing integers directly enabled a nested loop with indexed access for the one hundred eight VIP customers, reducing buffer hits from 14,863 to 3,371. In the targeted concurrent workload, mean throughput rose from twenty-one to four hundred sixty-five TPS, roughly twenty-two times, while mean run p95 latency fell from 827 to 42 milliseconds. These are scenario-specific read-query measurements, not a claim that the entire database becomes twenty-two times faster. None of our four tools named the cast itself.

## Slide 16 — Jasnav (0:35)

We measured what pgBadger's full statement logging costs. Each logging profile ran three times for sixty seconds, and we rotated the order so that drift over time affected every profile equally. Minimal logging averaged 102.1 TPS, slow-query logging 101.7, and full statement logging 97.5. Full logging was 4.6 percent slower on average, but that difference is smaller than the variation between runs: in the second run, full logging was actually the fastest profile. The cost we could measure clearly was elsewhere: 364 megabytes of log per day, and 148 seconds to build each pgBadger report. An earlier run had suggested an 8 percent cost, but its own baseline drifted from 143 to 115 TPS, so we repeated it with the order rotated. We recommend full logging only for short diagnostic windows, and pg_stat_statements for continuous monitoring.

## Slide 17 — Mrida / Atika (1:50)

MRIDA [show isolated lab terminal]: Our demonstration uses the same missing-index query from S01. First confirm the lab is clean and the status/date index is absent. Run presentation/demo/sql/01_s01_before.sql. Point to the sequential scan, sort, rows removed by filter, actual time and buffer counts. Now run 02_s01_fix.sql to create the composite index, analyze orders and repeat the same query.

ATIKA [point to new plan]: We can now see the indexed access path and the disappearance of unnecessary sorting. The query and dataset are unchanged; only the index intervention changed. Compare the actual time and buffers shown on screen. The recorded canonical result was 49.58 to 1.07 milliseconds, but the live time may vary. That is why we compare plans and repeated measurements, not just one timing.

MRIDA [cleanup]: Remove only the demonstration index, run ANALYZE, and verify the original state. If live execution fails, show the saved Experiment One figures and explain the same plan change without inventing a live result.

## Slide 18 — Jasnav / Atika (0:45)

JASNAV: We faced data-state contamination and learned that restoring the same state matters more than merely using Docker. The original Experiment Two run contained an unintended index; we corrected the protocol and used the canonical rerun.

ATIKA: We also handled port conflicts, logging configuration and commercial trial limits. The repository includes deterministic data generation, source code, scenario scripts, raw outputs, processed results and figures. Our limitations are synthetic data, different workstations, short runs and restricted tool trials. Before submission, we must check the local environment, compile the report and record the presentation with the demo.

## Slide 19 — Atika (0:35)

Our conclusion is that no single tuning tool provides complete coverage. Find expensive queries through logs or statistics; explain them with plans; audit catalog and configuration evidence; and verify each change with before-and-after measurements. Our negative memory result, inconclusive bloat scan and undetected cast all show that automated recommendations cannot substitute for understanding the database architecture. The combination of controlled experiments and cross-tool evidence is the practical contribution of this project. Thank you.

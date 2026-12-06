# Tool Evaluation: pgMustard

- **Evaluator:** P1 – Mrida Hingmire (cross-reviewed by P2/P3)
- **Tool Category:** Web-based (SaaS) PostgreSQL execution-plan analyzer
- **Official Site:** https://www.pgmustard.com/
- **Evaluation date:** 2026-12-04 (vendor pricing page "last updated November 2026")
- **Status:** complete. Five plans reviewed in the pgMustard web UI on 2026-12-06 (the whole free trial). Proposed score **7/16**, pending P3 cross-review.

## 1. Purpose and Architecture
pgMustard takes the output of `EXPLAIN (ANALYZE …)` for **one query at a time** (text or JSON). It draws the plan as a tree, attributes time to each operation and ranks "tips" by how much time they could save (score 0–5; the top three tips above a threshold are shown). It never connects to the database. It cannot see logs, catalogs, other queries or server configuration beyond what the plan itself contains.

Tip categories advertised by the vendor (relevant to our scenarios in bold):
**High index potential**, Poor index efficiency, Index-only scan potential, **Operations on disk (spills)**, **Poor row estimates**, Low cache hit rate, **Poor read efficiency (possible bloat)**, Excessive heap fetches, Lossy bitmap scans, Late filters, Slow counts, Excessive planning time, Parallelism, JIT, Trigger time.

## 2. Installation and Setup
| Step | Effort |
|---|---|
| Install | None (browser only) |
| Account | **Sign-in required** (GitHub or Google). This must be done by a group member. Claude does not create accounts. |
| Export plans | `python tools/pgMustard/export_scenario_plans.py` (~1 min). It runs each scenario's setup/restore and writes JSON plans to `exported_plans/`. |
| Submit | Paste the JSON (plus the optional query text) into the web UI. One plan per review. |

Recommended EXPLAIN options (per vendor docs): `ANALYZE, BUFFERS, VERBOSE, SETTINGS` (+ `WAL`, `SERIALIZE`, `MEMORY` on PG 17). The export script was updated to use `ANALYZE, BUFFERS, VERBOSE, SETTINGS, FORMAT JSON`, so non-default `work_mem` is visible to the tool.

**Setup effort rating:** Low to install. Each analysis has **medium friction**: it is manual and per query, and the bottleneck query has to be found first with another tool (pgBadger / pg_stat_statements).

## 3. Cost, Licensing and Access (observed 2026-12-04)
| Tier | Price | Limits |
|---|---|---|
| Free trial | €0 | **5 of your own plans**, no time limit, no billing details. Example plans are unlimited. |
| Free licence | €0 | Available on request for students / non-commercial use (needs a trial first, then contact the vendor). |
| Pro | €95 / year | 1 user, unlimited reviews, 1,000 API credits |
| Team | €500 / year | up to 20 users, private plan sharing |
| Company | €2,000 / year | unlimited users |

Annual billing only. No on-premise option. **Privacy:** plans are sent over TLS and, per the vendor, are not stored server-side unless explicitly saved. The 20 most recent plans are kept in browser local storage. Plans contain SQL text, table/column names and row counts, which matters for production use.

## 4. Plans Collected (ground-truth evidence)
All plans are in `tools/pgMustard/exported_plans/` (PG 17, 500k `orders`, 20k `customers`). The figures below come from the plans themselves and are the ground truth that pgMustard's tips are scored against.

| Plan file | Scenario | Exec time | What the plan shows (ground truth) | Tip we expect from pgMustard |
|---|---|---:|---|---|
| `S01_before_missing_index.json` | S01 | 41.5 ms | Seq Scan on orders, **166,035 rows removed by filter** to return 100 (13,601 buffers); top-N sort | High index potential |
| `S01_after_composite_index.json` | S01 fix | 1.3 ms | Index Scan `idx_orders_status_date`, 104 buffers | No major tip (control) |
| `S04_table_bloat_scan.json` | S04 | 66.7 ms | Seq Scan reads **18,087 buffers**, versus ~13,600 for a full scan of the healthy table (+33% pages from dead tuples) | Poor read efficiency (bloat) |
| `S06_non_sargable_email.json` | S06 | 25.4 ms | Seq Scan customers, `LOWER(email)` filter removes 19,999 rows. The unique index on `email` is unusable. | High index potential (expression index / rewrite) |
| `S06_non_sargable_year.json` | S06 | 74.8 ms | Seq Scan orders, `EXTRACT(YEAR …)` removes 153,159 rows | High index potential |
| `S07_typecast_join.json` | S07 | 105.2 ms | Hash join on `customer_id::text = customer_id::text`. The cast defeats the FK index. | Poor row estimates / index potential |
| `S07_low_workmem_hash_join.json` | S07 | 238.4 ms | Hash with **2 batches**, 782 temp blocks written (work_mem 512kB) | Operations on disk |
| `S08_before_disk_sort.json` | S08 | 746.9 ms | **External merge sort, ~31 MB on disk**, 46,277 temp blocks (work_mem 256kB) | Operations on disk |
| `S08_before_window_sort.json` | S08 | 1,043.8 ms | WindowAgg input sort **external merge, 7.6 MB on disk** | Operations on disk |
| `S08_after_workmem_sort.json` | S08 v1 | 729.4 ms | **Still external merge (~32 MB)** at work_mem 32MB | Operations on disk (the v1 fix is insufficient) |
| `S08_after_workmem_window.json` | S08 v1 | 987.5 ms | Sort now in memory (15.4 MB quicksort), no faster | None? (tests whether it flags the sort cost itself) |
| `S08_after_v2_index_sort.json` | S08 v2 | 278.9 ms | Incremental Sort over `idx_orders_amount_date`, 0 temp (from Experiment 1; ANALYZE+BUFFERS only, no VERBOSE/SETTINGS) | Control |
| `S08_after_v2_index_window.json` | S08 v2 | 331.8 ms | Index Only Scan feeds WindowAgg, no sort (from Experiment 1) | Control |

All plans were captured after one unrecorded execution on the clean dataset, 2026-12-04. Exception: in `S07_typecast_join.json` the `orders` scan still read 12,087 of its 13,527 blocks from outside shared buffers (it ran straight after the S06 restore), which is why pgMustard reports low cache performance for it (§5). Experiment 1 (`experiments/optimization/EXPERIMENT1_S01_S08.md`) gives the repeated-run timings behind the S01/S08 plans.

### Recommended use of the 5 free-trial reviews
1. `S01_before_missing_index.json` (index potential)
2. `S06_non_sargable_email.json` (non-SARGable predicate)
3. `S07_typecast_join.json` (join / estimate problem)
4. `S08_before_disk_sort.json` (disk spill)
5. `S04_table_bloat_scan.json` (read efficiency / bloat)

The "after" plans are controls. If the group gets the student licence, submit them too.

## 5. Observations (pgMustard web UI, 2026-12-06)
Screenshots are in `reports/screenshots/pgmustard/` (`pgmustard_<sid>_overview.png` = summary and top tips, `pgmustard_<sid>_top_tip.png` = the flagged operation). Tip names and star scores are copied from the screenshots. The tip bodies were not expanded, so whether pgMustard proposes exact DDL is judged from the tip name and the operation it is attached to.

| Scenario | pgMustard top tips (score / 5) | Matches ground truth? | Useful / accurate / missing | Score |
|---|---|---|---|---:|
| **S01** missing index (42 ms) | **Index Potential 5.0** on #3 Seq Scan `orders` (34 ms, 81.5%); Scope for increased parallelism 2.5 on Gather Merge; Row estimate out by 16× 2.4 | **Yes.** Top tip is on the right node and is the right fix. | The filter it points at (`order_status`, `order_date`) is exactly the index built in Experiment 1, which gave 46.5×. The parallelism tip would not help. The 16× row estimate is an artefact of `LIMIT 100` stopping early (1,630 estimated vs 100 returned), not a statistics problem. | 2 |
| **S04** table bloat (67 ms) | **Index Potential 4.5** on #3 Seq Scan `orders`; Scope for increased parallelism 2.6; **Read Efficiency 2.4** on the same scan | **Partly.** The bloat signal is there but ranked third. | The scan reads 18,087 blocks (141 MB) for a table that is ~13,600 blocks when healthy. "Read Efficiency" is pgMustard's possible-bloat tip, so the symptom is caught. The top tip is misleading: the filter keeps 100k of 500k rows (20%), where an index would not beat a scan of a vacuumed table. The real fix (`VACUUM`) is never suggested. | 1 |
| **S06** `LOWER(email)` (26 ms) | **Index Potential 5.0** on #0 Seq Scan `customers` (96.9%); **Row estimate out by 100× 3.9** | **Partly.** Right node, incomplete fix. | A unique index on `email` already exists. The plan only skips it because of `LOWER()`. "Index potential" alone does not say an *expression* index or a predicate rewrite is needed. The 100× misestimate is a genuine clue (there are no statistics on `LOWER(email)`), but the tool does not connect it to the function. | 1 |
| **S07** type-cast join (107 ms) | **Row estimate out by 130× 3.8** on #6 Hash Join; Cache Performance 10.6% 3.5 on #7 Seq Scan `orders`; Scope for increased parallelism 2.8 | **Symptom only.** | The 130× misestimate (73,155 estimated vs 558 actual) is caused by the `customer_id::text` join, so the top tip is on the right node. It never says the cast is the cause or that removing it lets `idx_orders_customer_id` be used (Experiment 3: 42.7 → 5.4 ms). The cache tip reflects our cold capture (§4), not the scenario. | 1 |
| **S08** disk sort (748 ms) | **Rows Discarded 100,000 5.0** on #0 Limit; **Index Potential 5.0** on #2 Sort (577 ms, 77.2%); **Operation on Disk 4.6** on #2 Sort | **Yes, and ranked correctly.** | All three tips are real. The ranking matches what Experiment 1 measured: the order-providing index (v2) gave 1.9–2.9×, while raising `work_mem` (the "on disk" fix) did not help. "Rows discarded 100,000" is the deep `OFFSET`, whose fix (keyset pagination) Experiment 1 identified as the remaining step. | 2 |
| S02 / S03 / S05 | not submitted | **Out of scope by design.** Duplicate/unused indexes and server-wide settings do not appear in a single plan. | The free trial (5 plans) was spent on the plan-visible scenarios. A plan can carry non-default settings (`SETTINGS` option; shown under "Planner configuration", `pgmustard_s01_settings.png`), but pgMustard only lists them and does not judge them. | 0 |

Cross-cutting observations:
- **Every plan got a "Scope for increased parallelism" tip (2.5–2.8).** In none of the scenarios would more workers fix the real problem. Treat it as noise.
- **Row-estimate tips need judgement.** In S01 it was a harmless `LIMIT` artefact. In S06 and S07 it was the main clue to the root cause.
- pgMustard reads the plan's `Settings` block (`effective_cache_size 768MB`, `effective_io_concurrency 200`, `random_page_cost 1.1`), so exporting with `SETTINGS` is worth doing.
- The 5-plan trial was used up after this evaluation (`pgmustard_trial_limit.png`: "Your trial has 0 uses remaining"). Before/after control plans could not be submitted.

## 6. Four Core Evaluation Criteria
Capability ratings (1–5), on the same scale as the dbForge evaluation:

1. **Bottleneck identification: 4.** Within one query it is the clearest of the four tools: time per node, percentage bars and ranked tips put the slow operation first in all five plans. It has no workload view, so it cannot tell you *which* query matters. That has to come from pgBadger or `pg_stat_statements`.
2. **Index analysis: 3.** It flagged index potential correctly for S01 and S08 (order-providing index). It cannot detect duplicate (S02) or unused (S03) indexes, does not say when an *expression* index is needed (S06), and suggests an index where one would not help (S04).
3. **Tuning recommendations: 3.** Tips are prioritized and the top tip was the right direction in S01 and S08. It does not produce DDL, does not name the root cause in S06/S07, and adds a parallelism tip to every plan.
4. **Reporting: 3.** Very readable plan tree with time bars, and plans can be renamed. Sharing needs a paid Team plan, there is no export, and nothing aggregates across queries.

## 7. Ground-Truth Detection Score
- **Score: 7 / 16** (P1 proposal, pending P3 cross-review): S01 2, S02 0, S03 0, S04 1, S05 0, S06 1, S07 1, S08 2.
- Ceiling for a single-plan tool is 10/16 (S01, S04, S06, S07, S08 are plan-visible). pgMustard reached 7 of those 10 points.

## 8. Limitations
- One plan at a time. Finding the bottleneck query is a prerequisite.
- Requires `EXPLAIN ANALYZE`, which **executes** the query. That is risky for DML or long-running statements in production.
- External SaaS: SQL and schema names leave the network. Sign-in is required, and the free trial is capped at 5 plans.
- No catalog view, so no duplicate/unused index detection, bloat measurement or configuration audit.
- S08 lesson (Optimization Experiment 1): raising `work_mem` to 32MB did not fix the deep-OFFSET sort (still spilled, ran slower) and removing the window-query spill gave no speed-up. Avoiding the sort with order-providing indexes gave 1.9–2.9×. pgMustard ranked "Index Potential" (5.0) above "Operation on Disk" (4.6) for this plan, which agrees with the measured result.
- Tips are generic ("Index Potential") rather than concrete DDL. A DBA still has to work out which columns, whether an expression index is needed, and whether the index is worth its write cost.
- Not every tip is meaningful: a parallelism tip appeared on all five plans, and one tip (S07 cache performance) reflected how the plan was captured, not the scenario.

## 9. Final Assessment
pgMustard is the best of the four tools for explaining **why** a known slow query is slow. In S01 and S08 its top-ranked tips matched the fixes that worked in Experiment 1, and in S08 its ranking even agreed with the measured outcome (index before `work_mem`). It is weaker when the root cause is a predicate shape (S06 function, S07 cast): it marks the right node but describes a symptom. It cannot see duplicate/unused indexes or configuration (S02/S03/S05) at all. It finds nothing on its own: someone has to pick the query first, which is what pgBadger (or `pg_stat_statements`) is for. In practice the two pair naturally: pgBadger finds the slow query, pgMustard explains it. The 5-plan free trial is enough for a demonstration but not for regular use (Pro €95/year).

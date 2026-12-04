# Tool Evaluation: pgMustard

- **Evaluator:** P1 – Mrida Hingmire (cross-reviewed by P2/P3)
- **Tool Category:** Web-based (SaaS) PostgreSQL execution-plan analyzer
- **Official Site:** https://www.pgmustard.com/
- **Evaluation date:** 2026-12-04 (vendor pricing page "last updated November 2026")
- **Status:** plan collection and ground-truth analysis are complete. The rows marked **[SUBMIT]** still need pgMustard's own output. They are filled in after the plans are reviewed in the web UI. Nothing in the "pgMustard said" columns is filled in until it has actually been observed.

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

All plans were captured warm (one unrecorded execution first) on the clean dataset, 2026-12-04. Experiment 1 (`experiments/optimization/EXPERIMENT1_S01_S08.md`) gives the repeated-run timings behind the S01/S08 plans.

### Recommended use of the 5 free-trial reviews
1. `S01_before_missing_index.json` (index potential)
2. `S06_non_sargable_email.json` (non-SARGable predicate)
3. `S07_typecast_join.json` (join / estimate problem)
4. `S08_before_disk_sort.json` (disk spill)
5. `S04_table_bloat_scan.json` (read efficiency / bloat)

The "after" plans are controls. If the group gets the student licence, submit them too.

## 5. Observations (fill from the pgMustard UI) **[SUBMIT]**
| Scenario | Plan | pgMustard top tips (name + score) | Matches ground truth? | Useful / accurate / missing | Screenshot |
|---|---|---|---|---|---|
| S01 | S01_before | | | | `reports/screenshots/pgmustard_s01.png` |
| S04 | S04_bloat | | | | `reports/screenshots/pgmustard_s04.png` |
| S06 | S06_email | | | | `reports/screenshots/pgmustard_s06.png` |
| S07 | S07_typecast | | | | `reports/screenshots/pgmustard_s07.png` |
| S08 | S08_before_disk_sort | | | | `reports/screenshots/pgmustard_s08.png` |
| S02 / S03 / S05 | n/a | **Not detectable by design**: duplicate/unused indexes and server-wide configuration do not appear in a single query plan | Expected miss | | |

## 6. Four Core Evaluation Criteria
Structural assessment (from the tool's design and our plans). Finalize the scores after Section 5 is filled in.

1. **Bottleneck identification:** Strong *within one query*. It attributes time per node, which directly exposes seq scans (S01, S06), spills (S07, S08) and buffer-heavy scans (S04). It has no workload view, so it cannot tell you *which* query matters. That depends on pgBadger / pg_stat_statements.
2. **Index analysis:** Can point to missing indexes from "rows removed by filter" (S01, S06). It **cannot** detect duplicate (S02) or unused (S03) indexes, and it does not weigh write cost against an index's benefit.
3. **Tuning recommendations:** Plain-English, prioritized tips with links to docs. Whether it suggests concrete DDL (e.g. a composite or expression index) or only "index potential" is to be recorded in Section 5.
4. **Reporting:** Visual plan tree with time bars. Sharing is limited to Team/Company plans, and there is no exportable workload report.

## 7. Ground-Truth Detection Score
- **Score:** `TBD / 16` (scored in `experiments/tool_evaluations/ground_truth_matrix.md` after Section 5 is filled in).
- Expected ceiling: 5 of 8 scenarios are plan-visible (S01, S04, S06, S07, S08). S02, S03 and S05 fall outside a single-plan tool.

## 8. Limitations
- One plan at a time. Finding the bottleneck query is a prerequisite.
- Requires `EXPLAIN ANALYZE`, which **executes** the query. That is risky for DML or long-running statements in production.
- External SaaS: SQL and schema names leave the network. Sign-in is required, and the free trial is capped at 5 plans.
- No catalog view, so no duplicate/unused index detection, bloat measurement or configuration audit.
- S08 lesson (Optimization Experiment 1): a "spill to disk" tip suggests raising `work_mem`, but for the deep-OFFSET sort 32MB still spilled and ran *slower*, and for the window query removing the spill gave no speed-up. Avoiding the sort with order-providing indexes gave 1.9–2.9×. Record whether pgMustard's tip text points towards `work_mem` or towards avoiding the sort.

## 9. Final Assessment
_To be completed after Section 5._ Working hypothesis: pgMustard is the best of the four tools for explaining **why** a known slow query is slow (S01/S06/S07/S08). It is the least suited for finding which queries or configuration settings are the problem (S02/S03/S05), and it pairs naturally with pgBadger, which finds the queries.

# Cross-Tool Comparison (T-15)

- **Owner:** P3 (Atika). Assembled 2026-12-06 from the four tool evaluations, with P1 (Mrida) cross-review.
- **Status:** complete for all four tools. postgresqltuner's score was corrected in cross-review against its raw reports (`tools/postgresqltuner/EVALUATION.md` §13).
- **Sources:** `ground_truth_matrix.md`, `tools/*/EVALUATION.md`, `experiments/optimization/EXPERIMENT1_S01_S08.md`, `EXPERIMENT2_S02_S04.md`, `EXPERIMENT3_FINDINGS.md`.

## 1. Same rules for every tool
- **Detection score (0–2 per scenario, max 16):** 2 = the tool itself points at the root cause *and* a fix that is actually right; 1 = it surfaces the symptom (slow query, spill, misestimate) but not the cause or fix; 0 = nothing from the tool.
- **What does not count:** findings from SQL the evaluator typed (catalog queries, `pgstattuple`, `pg_settings`) earn 0, even when typed inside the tool's editor. For report-style tools, only output that **differs from the tool's report on the healthy baseline** counts.
- **Capability ratings (1–5):** bottleneck identification, index analysis, tuning recommendations, reporting (rubric in `ground_truth_matrix.md`).
- **"Right fix"** is judged against the before/after experiments where one exists, not against what sounds plausible.

## 2. Detection scores

| Scenario | pgBadger | pgMustard | dbForge | postgresqltuner | Best tool here |
|---|---:|---:|---:|---:|---|
| S01 Missing index | 1 | **2** | 1 | 0 | pgMustard |
| S02 Duplicate indexes | 0 | 0 | 0 | 1 | postgresqltuner (by accident: counted as unused) |
| S03 Unused indexes | 0 | 0 | 0 | **2** | postgresqltuner |
| S04 Table bloat | 0 | 1 | 0 | 0 | pgMustard (weak) |
| S05 Poor configuration | 1 | 0 | 0 | 1 | tie: pgBadger (checkpoints), postgresqltuner (`effective_cache_size`) |
| S06 Non-SARGable scan | 1 | 1 | 1 | 0 | tie |
| S07 Inefficient joins | 1 | 1 | 1 | 0 | tie |
| S08 Sort spills | 1 | **2** | 1 | 0 | pgMustard |
| **Total / 16** | **5** | **7** | **4** | **4** | |

No scenario was solved (scored 2) by more than one tool.

## 3. Capability ratings (1–5)

| Criterion | pgBadger | pgMustard | dbForge | postgresqltuner |
|---|---:|---:|---:|---:|
| Bottleneck identification | 4 | 4 | 3 | 2 |
| Index analysis | 1 | 3 | 2 | 2 |
| Tuning recommendations | 1 | 3 | 1 | 2 |
| Reporting | 5 | 3 | 3 | 2 |
| **Total / 20** | **11** | **13** | **9** | **8** |

## 4. Identifying a problem vs. recommending a fix

| Tool | Symptom surfaced | Root cause named | Fix suggested | Confirmed by our experiments? |
|---|---|---|---|---|
| pgBadger | S01, S05–S08 | Partly (S05 checkpoints caused by WAL; S08 temp files tied to the sort) | None | n/a |
| pgMustard | S01, S04, S06–S08 | S01, S08 | "Index Potential" (S01, S04, S06, S08), "Operation on Disk" (S08) | **S01** yes, 46.6× (Exp 1). **S08** its top-ranked index tip matched the fix that worked (1.9–2.9×); the `work_mem` route it ranked lower did not help. **S06** an index helped (99.7%, Exp 3) but it had to be an expression index, which it did not say. **S04** the index tip is wrong for a 20%-selective scan, and `VACUUM` gave no time gain anyway (Exp 2). |
| dbForge | S01, S06–S08 (plan views) | No | None observed | n/a |
| postgresqltuner | S02, S03, S05 | S03; S05 (one setting) | "remove unused indexes" (S02, S03); raise `effective_cache_size` (S05) | **S03** yes: dropping the unused indexes made inserts 37% faster and cut WAL by 33% (Exp 2). **S02** dropping the duplicates helped too (−26%), but the tool never recognised them as duplicates. |

**The clearest result of the project:** no tool named the S07 root cause (the `customer_id::text` cast). Fixing it gave the largest single improvement we measured: 21 → 465 TPS (22×) in Experiment 3's concurrent test.

## 5. False positives, misleading advice and missed issues

| Tool | Misleading / false positive | Missed |
|---|---|---|
| pgBadger | None as such (it does not advise). With `log_min_duration_statement` at a production-style threshold, S01's 70 ms query would not be logged at all. | S02, S03, S04. In S04, disabling autovacuum also removes the only log signal it could have used. |
| pgMustard | "Scope for increased parallelism" on all 5 plans (never the real fix). S04's top tip (Index Potential 4.5) points away from bloat. S01's row-estimate tip is an artefact of `LIMIT`. S07's cache tip reflects a cold capture, not the scenario. | S02, S03, S05 (not plan-visible). S06/S07 causes (function / cast) not named. |
| dbForge | "Percent Cost" is the planner's estimate, not measured time, and is easy to misread as elapsed share. | No native warning for duplicates, unused indexes, bloat or configuration (S02–S05). |
| postgresqltuner | On the healthy baseline: `wal_sync_method` "DANGER" (macOS advice; server is Linux), `log_min_duration_statement=0` flagged (deliberate), `random_page_cost=1.1` warned (right for SSDs), default partitionwise settings flagged. Its unused-index warning fired in every scenario after the setup scripts' `pg_stat_reset()`. Operating-system checks read the client laptop, not the container. | S01, S04 (reported "autovacuum is activated" while it was disabled on `orders`), S06–S08; most S05 settings (`work_mem`, `max_wal_size`, `checkpoint_timeout` shown only as INFO). No duplicate-index check at all. |

## 6. Coverage gap and what fills it
Only postgresqltuner reported anything for the catalog-level scenarios, and only for unused indexes (S03) and, by accident, duplicates (S02). Bloat (S04) was missed by every tool except pgMustard's weak read-efficiency tip. Duplicate indexes and bloat were fully visible only through PostgreSQL's own statistics views (`pg_index`, `pg_stat_user_indexes`, `pg_stat_user_tables`, `pgstattuple`; see `documentation/methodology/postgresql_statistics_views.md`).

## 7. Practical workflow (what we would tell a DBA)
1. **Find** what the database spends time on: pgBadger over the logs (or `pg_stat_statements` live). It found the S01 query as 92% of DB time.
2. **Explain** the top query: pgMustard (or dbForge's plan view) on its `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)`.
3. **Audit** what no query shows: postgresqltuner as a one-second first pass, confirmed and completed with the statistics views (duplicates, bloat).
4. **Verify** every change with a before/after benchmark. Experiment 1's `work_mem` result and Experiment 2's `VACUUM FULL` result show why.

The diagram is `reports/figures/architecture/combined_tuning_workflow.png`.

## 8. Cost and setup at a glance

| | pgBadger | pgMustard | dbForge | postgresqltuner |
|---|---|---|---|---|
| Licence / cost | Open source, $0 | Free trial (5 plans); Pro €95/year | Commercial; Express free, Standard from $89.95/yr, Professional from $139.95/yr (30-day trial) | Open source (GPLv3), $0 |
| Runs where | Offline on log files (WSL/Linux on Windows) | Browser (SaaS); plans leave the network | Windows desktop app | Perl script on any client with `DBD::Pg` |
| Setup effort | Medium: logging changes + restart, exact prefix | Low install, manual per query | Low–medium: installer, trial, connection | Low: two Perl modules |
| Overhead on the server | Full statement logging (see `experiments/overhead/`) | None beyond running `EXPLAIN ANALYZE` once | Runs queries on demand | None (about 1 s of catalog reads) |
| Main limitation | No plans or catalog; huge logs at full logging (364 MB/day, ~2.5 min per report) | One query at a time; trial cap | Manual; no native advice observed | Narrow checks; false alarms; sees the client, not the container |

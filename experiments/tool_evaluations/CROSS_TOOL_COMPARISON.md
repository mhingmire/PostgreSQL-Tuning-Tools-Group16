# Cross-Tool Comparison (T-15)

- **Owner:** P3 (Atika). Assembled 2026-12-06 from the four tool evaluations, with P1 (Mrida) cross-review.
- **Status:** complete for pgBadger, pgMustard and dbForge. **postgresqltuner (P2) is pending.** Its cells say *pending* and must be filled from its own evaluation, never estimated.
- **Sources:** `ground_truth_matrix.md`, `tools/*/EVALUATION.md`, `experiments/optimization/EXPERIMENT1_S01_S08.md`, `EXPERIMENT3_FINDINGS.md`.

## 1. Same rules for every tool
- **Detection score (0–2 per scenario, max 16):** 2 = the tool itself points at the root cause *and* a fix that is actually right; 1 = it surfaces the symptom (slow query, spill, misestimate) but not the cause or fix; 0 = nothing from the tool.
- **What does not count:** findings from SQL the evaluator typed (catalog queries, `pgstattuple`, `pg_settings`) earn 0, even when typed inside the tool's editor. This is the line between *the tool found it* and *the analyst found it*.
- **Capability ratings (1–5):** bottleneck identification, index analysis, tuning recommendations, reporting (rubric in `ground_truth_matrix.md`).
- **"Right fix"** is judged against the before/after experiments where one exists, not against what sounds plausible.

## 2. Detection scores

| Scenario | pgBadger | pgMustard | dbForge | postgresqltuner | Best tool here |
|---|---:|---:|---:|---:|---|
| S01 Missing index | 1 | **2** | 1 | pending | pgMustard |
| S02 Duplicate indexes | 0 | 0 | 0 | pending | none of the three (catalog only) |
| S03 Unused indexes | 0 | 0 | 0 | pending | none of the three (statistics only) |
| S04 Table bloat | 0 | 1 | 0 | pending | pgMustard (weak) |
| S05 Poor configuration | **1** | 0 | 0 | pending | pgBadger |
| S06 Non-SARGable scan | 1 | 1 | 1 | pending | tie |
| S07 Inefficient joins | 1 | 1 | 1 | pending | tie |
| S08 Sort spills | 1 | **2** | 1 | pending | pgMustard |
| **Total / 16** | **5** | **7** | **4** | **pending** | |

## 3. Capability ratings (1–5)

| Criterion | pgBadger | pgMustard | dbForge | postgresqltuner |
|---|---:|---:|---:|---:|
| Bottleneck identification | 4 | 4 | 3 | pending |
| Index analysis | 1 | 3 | 2 | pending |
| Tuning recommendations | 1 | 3 | 1 | pending |
| Reporting | 5 | 3 | 3 | pending |
| **Total / 20** | **11** | **13** | **9** | **pending** |

## 4. Identifying a problem vs. recommending a fix
The assignment asks to keep these apart. Across the three evaluated tools:

| Tool | Scenarios where a symptom was surfaced | Root cause named by the tool | Fix suggested by the tool | Suggested fix confirmed by our experiments |
|---|---|---|---|---|
| pgBadger | S01, S05, S06, S07, S08 | Partly (S05 checkpoints caused by WAL; S08 temp files tied to the sort query) | None | n/a |
| pgMustard | S01, S04, S06, S07, S08 | S01, S08 | "Index Potential" (S01, S04, S06, S08), "Operation on Disk" (S08) | **S01:** yes, 46.5× (Exp 1). **S08:** its top-ranked index tip matched the fix that worked (1.9–2.9×); the `work_mem` route it ranked lower did not help. **S06:** an index helped (99.7%, Exp 3) but it had to be an expression index, which the tool did not say. **S04:** index tip is wrong for a 20%-selective scan. |
| dbForge | S01, S06, S07, S08 (plan views) | No | None observed | n/a |
| postgresqltuner | pending | pending | pending | pending |

**The clearest result of the project:** no tool named the S07 root cause (the `customer_id::text` cast). Fixing it gave the largest single improvement we measured: 21 → 465 TPS (22×) in Experiment 3's concurrent test. Tools pointed at the right *node*, but a person reading the plan found the *cause*.

## 5. False positives, misleading advice and missed issues

| Tool | Misleading / false positive | Missed |
|---|---|---|
| pgBadger | None as such (it does not advise). With `log_min_duration_statement` set to a production-style threshold, S01's 70 ms query would not be logged at all. | S02, S03, S04. In S04, disabling autovacuum also removes the only log signal it could have used. |
| pgMustard | "Scope for increased parallelism" on all 5 plans (never the real fix). S04's top tip (Index Potential 4.5) points away from bloat. S01's row-estimate tip is an artefact of `LIMIT`. S07's cache tip reflects a cold capture, not the scenario. | S02, S03, S05 (not plan-visible). S06/S07 causes (function / cast) not named. |
| dbForge | "Percent Cost" is the planner's estimate, not measured time, and is easy to misread as elapsed share. | No native warning for duplicates, unused indexes, bloat or configuration (S02–S05). |
| postgresqltuner | pending | pending |

## 6. Coverage gap and what fills it
S02 (duplicate indexes) and S03 (unused indexes) were missed by all three evaluated tools, and S04 almost entirely. These are catalog and statistics problems, not query problems. In this project they were only visible through PostgreSQL's own statistics views (`pg_index`, `pg_stat_user_indexes`, `pg_stat_user_tables`, `pgstattuple`; see `documentation/methodology/postgresql_statistics_views.md`). postgresqltuner is the only one of the four tools designed to audit exactly this, so its results decide whether any tool covers S02–S04.

## 7. Practical workflow (what we would tell a DBA)
1. **Find** what the database spends time on: pgBadger over the logs (or `pg_stat_statements` live). It found the S01 query as 92% of DB time.
2. **Explain** the top query: pgMustard (or dbForge's plan view) on its `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)`. pgMustard ranks the fix; dbForge is better for interactive digging.
3. **Audit** what no single query shows (duplicate/unused indexes, bloat, configuration): statistics views, and postgresqltuner (pending).
4. **Verify** every change with a before/after benchmark. Experiment 1's `work_mem` result shows why: the obvious fix for a spill made one query slower.

The diagram is `reports/figures/architecture/combined_tuning_workflow.png`.

## 8. Cost and setup at a glance

| | pgBadger | pgMustard | dbForge | postgresqltuner |
|---|---|---|---|---|
| Licence / cost | Open source, $0 | Free trial (5 plans); Pro €95/year | Commercial; Express free, Standard from $89.95/yr, Professional from $139.95/yr (30-day trial) | Open source (GPLv3), $0 |
| Runs where | Offline on log files (WSL/Linux on Windows) | Browser (SaaS); plans leave the network | Windows desktop app | Perl script (pending: run details) |
| Setup effort | Medium: logging changes + restart, exact prefix | Low install, manual per query | Low–medium: installer, trial, connection | pending |
| Overhead on the server | Logging cost (measured in `experiments/overhead/`, pending P2) | None beyond running `EXPLAIN ANALYZE` once | Runs queries on demand | pending |
| Main limitation | No plans or catalog; huge logs at full logging (364 MB/day, ~2.5 min per report) | One query at a time; trial cap | Manual; no native advice observed | pending |

## 9. Still to fill (P2)
- postgresqltuner column in §2, §3, §4, §5 and §8, from `tools/postgresqltuner/EVALUATION.md` once it is committed.
- Overhead numbers in §8 from the overhead experiment.
- After that, re-check the "best tool" column in §2 (postgresqltuner may take S02–S05).

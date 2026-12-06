# Ground-Truth Evaluation Matrix

All four PostgreSQL tuning tools are scored against the exact same controlled scenarios (`S01`–`S08`) using a 0–2 detection scale per scenario:
- **2 – Full Detection & Actionable Diagnosis:** Tool identifies the root cause and provides an accurate, actionable recommendation.
- **1 – Partial Detection:** Tool surfaces a symptom (e.g., slow query or high I/O) without pinpointing the specific root cause or remediation.
- **0 – Not Detected / Out of Scope:** Tool does not detect the issue (e.g., log-only analyzers cannot inspect unused indexes).

| Scenario | Problem | Key Ground-Truth Evidence | pgBadger | pgMustard | dbForge Studio | postgresqltuner |
|---|---|---|---:|---:|---:|---:|
| **S01** | Missing index (`orders.order_status`, `order_date`) | `Seq Scan` + high `seq_tup_read` + slow logs | 1 | 2 | 1 | 0 |
| **S02** | Duplicate indexes (`orders.customer_id`) | Identical `pg_index.indkey` definitions | 0 | 0 | 0 | 1 |
| **S03** | Unused indexes (`idx_scan = 0`) | `pg_stat_user_indexes.idx_scan = 0` | 0 | 0 | 0 | 2 |
| **S04** | Table bloat (`orders` dead tuples) | `n_dead_tup` + `pgstattuple('orders')` | 0 | 1 | 0 | 0 |
| **S05** | Poor configuration settings | `pg_settings` + `pg_stat_checkpointer` | 1 | 0 | 0 | 1 |
| **S06** | Slow sequential scans (non-SARGable) | `Seq Scan` + `Rows Removed by Filter` | 1 | 1 | 1 | 0 |
| **S07** | Inefficient joins (cast + hash spill) | `Hash Join` `Batches > 1` + temp blocks | 1 | 1 | 1 | 0 |
| **S08** | Sorting & temporary-file activity | `external merge Disk` + `log_temp_files` | 1 | 2 | 1 | 0 |
| **Total** | **Max Score: 16** | | **5 / 16** | **7 / 16** | **4 / 16** | **4 / 16** |

## Scoring Notes
- **pgBadger (P1, 2026-12-04; P3 cross-review agreed, P2 pending):** 5/16. It surfaced symptoms for S01, S05, S06, S07 and S08: top time-consuming query, checkpoint warnings, temp files attributed to queries. It never gives a remedy, so no scenario reaches 2. It cannot see S02/S03/S04 from logs. S05 and S08 are the borderline cases: checkpoint warnings point straight at `max_wal_size`, and temp files are tied to a specific sort. Raise them to 2 only if the group decides that unambiguous root-cause evidence counts as "actionable" without an explicit recommendation. Evidence: `tools/pgBadger/EVALUATION.md` §4.

- **dbForge (P3, 2026-12-06):** 4/16; see `tools/dbForge/EVALUATION.md` §7 for official probe evidence and caveats. Manual SQL earns no native detection credit. P1 cross-review agreed (below).
- **pgMustard (P1, 2026-12-06, P3 cross-review requested):** 7/16. Top tip on the correct node in all five submitted plans. S01 (Index Potential 5.0 on the filtered seq scan) and S08 (Index Potential 5.0 on the sort ranked above Operation on Disk 4.6, matching Experiment 1) score 2. S04 (Read Efficiency 2.4, ranked below a misleading Index Potential tip), S06 (index potential without saying an expression index is needed) and S07 (130x row misestimate on the cast join, cause not named) score 1. S02/S03/S05 are not visible in a single plan (0). Evidence: `tools/pgMustard/EVALUATION.md` §5, `reports/screenshots/pgmustard/`.
- **P1 cross-review of dbForge:** Agree with 4/16. The screenshots show plan views and costs with no native advice, so no scenario can reach 2 under the same rule applied to pgBadger and pgMustard; S02-S05 evidence came from manual SQL and correctly earns 0. The S06 estimated-100-vs-actual-1 row count is the same clue pgMustard scored as a tip, so S06=1 is consistent across the two tools.
- **postgresqltuner (P2 proposed 10/16; P1 cross-review against raw output, 2026-12-06): 4/16.** The proposed 10/16 was the sum of the four capability ratings (2+3+3+2 out of 4), not this per-scenario score. Scored only on output that differs from the baseline report: S03 2 (unused-index count rises by the 3 injected indexes, with "remove them" advice), S02 1 (duplicates counted as unused; the tool has no duplicate check), S05 1 (flags `effective_cache_size` only; `work_mem`, `max_wal_size` and `checkpoint_timeout` appear as INFO only), S04 0 (no bloat output; reports autovacuum OK while it is disabled on `orders`), S01/S06–S08 0. Evidence: `tools/postgresqltuner/EVALUATION.md` §13.
- **P3 cross-review of pgBadger:** Retain P1’s proposed 5/16 under the explicit-recommendation rubric; S05 checkpoint warnings and S08 temp attribution identify symptoms, but no explicit tool remediation was documented. This is a review of the evaluation narrative, not independent rerunning of raw logs. P2 review remains pending.

## Four Core Evaluation Criteria Rubric (1–5 Scale)
1. **Bottleneck Identification:** Ability to surface slow queries, I/O waits, checkpoints, locks, and temp spills accurately.
2. **Index Analysis:** Detection of missing, duplicate, redundant, and unused indexes.
3. **Tuning Recommendations:** Specificity, safety, and empirical accuracy of suggested fixes (verified via before/after benchmarks).
4. **Reporting:** Clarity, exportability (HTML/PDF/JSON), visualization quality, and suitability for team workflows.

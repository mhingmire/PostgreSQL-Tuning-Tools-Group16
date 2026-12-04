# Ground-Truth Evaluation Matrix

All four PostgreSQL tuning tools are scored against the exact same controlled scenarios (`S01`–`S08`) using a 0–2 detection scale per scenario:
- **2 – Full Detection & Actionable Diagnosis:** Tool identifies the root cause and provides an accurate, actionable recommendation.
- **1 – Partial Detection:** Tool surfaces a symptom (e.g., slow query or high I/O) without pinpointing the specific root cause or remediation.
- **0 – Not Detected / Out of Scope:** Tool does not detect the issue (e.g., log-only analyzers cannot inspect unused indexes).

| Scenario | Problem | Key Ground-Truth Evidence | pgBadger | pgMustard | dbForge Studio | postgresqltuner |
|---|---|---|---:|---:|---:|---:|
| **S01** | Missing index (`orders.order_status`, `order_date`) | `Seq Scan` + high `seq_tup_read` + slow logs | 1 | TBD | TBD | TBD |
| **S02** | Duplicate indexes (`orders.customer_id`) | Identical `pg_index.indkey` definitions | 0 | TBD | TBD | TBD |
| **S03** | Unused indexes (`idx_scan = 0`) | `pg_stat_user_indexes.idx_scan = 0` | 0 | TBD | TBD | TBD |
| **S04** | Table bloat (`orders` dead tuples) | `n_dead_tup` + `pgstattuple('orders')` | 0 | TBD | TBD | TBD |
| **S05** | Poor configuration settings | `pg_settings` + `pg_stat_checkpointer` | 1 | TBD | TBD | TBD |
| **S06** | Slow sequential scans (non-SARGable) | `Seq Scan` + `Rows Removed by Filter` | 1 | TBD | TBD | TBD |
| **S07** | Inefficient joins (cast + hash spill) | `Hash Join` `Batches > 1` + temp blocks | 1 | TBD | TBD | TBD |
| **S08** | Sorting & temporary-file activity | `external merge Disk` + `log_temp_files` | 1 | TBD | TBD | TBD |
| **Total** | **Max Score: 16** | | **5 / 16** | **TBD / 16** | **TBD / 16** | **TBD / 16** |

## Scoring Notes
- **pgBadger (P1, 2026-12-04, pending P2/P3 cross-review):** 5/16. It surfaced symptoms for S01, S05, S06, S07 and S08: top time-consuming query, checkpoint warnings, temp files attributed to queries. It never gives a remedy, so no scenario reaches 2. It cannot see S02/S03/S04 from logs. S05 and S08 are the borderline cases: checkpoint warnings point straight at `max_wal_size`, and temp files are tied to a specific sort. Raise them to 2 only if the group decides that unambiguous root-cause evidence counts as "actionable" without an explicit recommendation. Evidence: `tools/pgBadger/EVALUATION.md` §4.

## Four Core Evaluation Criteria Rubric (1–5 Scale)
1. **Bottleneck Identification:** Ability to surface slow queries, I/O waits, checkpoints, locks, and temp spills accurately.
2. **Index Analysis:** Detection of missing, duplicate, redundant, and unused indexes.
3. **Tuning Recommendations:** Specificity, safety, and empirical accuracy of suggested fixes (verified via before/after benchmarks).
4. **Reporting:** Clarity, exportability (HTML/PDF/JSON), visualization quality, and suitability for team workflows.

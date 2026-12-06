# PostgreSQL statistics views and ground truth

The existing `database/statistics/collect_stats.sql` is the shared snapshot collector; no duplicate collector is needed. The following describes its evidence and interpretation in PostgreSQL 17.

| Source | Evidence | Interpretation / caution |
|---|---|---|
| pg_stat_statements | calls, total/mean/stddev execution time, shared and temporary blocks | Find frequent expensive statements; aggregates are not per-transaction p95; filter database and compare equivalent windows. |
| pg_stat_database | commits, rollbacks, buffer hits/reads, temp files/bytes, I/O time, deadlocks | Database-wide cumulative counters; not attributable to a single query without isolation. Cache hit ratio does not include OS cache hits. |
| pg_stat_checkpointer | timed/requested checkpoints, write/sync time, buffers written | Cluster-wide checkpoint activity, relevant to S05; compare deltas rather than absolute totals. |
| pg_stat_user_tables | sequential/index scans, live/dead tuple estimates, vacuum/analyze history | S01/S04/S06 evidence; estimates need corroboration by pgstattuple and plans. |
| pg_stat_user_indexes | idx_scan, idx_tup_read, idx_tup_fetch | S03 usage within measured window; zero scans does not justify dropping a constraint index. |
| pg_index / pg_get_indexdef | index definitions and key metadata | S02 compare keys, predicates, expressions, uniqueness and other properties before calling indexes redundant. |
| pg_settings | setting, unit, source | S05 configuration ground truth; a value alone does not prove poor performance. |
| pgstattuple | physical tuple counts and space fractions | S04 corroborates dead space; requires extension and can scan relation. |
| EXPLAIN (ANALYZE, BUFFERS) | plan operators, actual rows/times, hash batches, sort methods and buffers | S01/S05–S08 query-level evidence; executes the query; node costs are estimates, not elapsed-time percentages. |

Capture matching snapshots before and after each isolated run, keep reset policy constant, and allow statistics to update before reading. Resetting database counters does not automatically reset every cluster-wide counter. Avoid resetting shared production statistics. A plan with parallel workers needs care when interpreting rows and loops. Use pgbench logs for transaction latency percentiles. Sources: [PostgreSQL 17 monitoring statistics](https://www.postgresql.org/docs/17/monitoring-stats.html), [runtime statistics settings](https://www.postgresql.org/docs/17/runtime-config-statistics.html), and the repository collector.

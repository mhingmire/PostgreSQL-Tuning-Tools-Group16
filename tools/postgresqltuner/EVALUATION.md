# Tool Evaluation: postgresqltuner

- **Evaluators:** Jasnav Bajaj (P2), cross-reviewed by Mrida Hingmire (P1) & Atika Hussain (P3)
- **Tool Category:** Open-Source Perl Diagnostic & Configuration Audit Script
- **Official Project:** https://github.com/jfcoz/postgresqltuner

## 1. Purpose and Architecture
`postgresqltuner.pl` is a lightweight, read-only diagnostic Perl script (inspired by MySQLTuner) that connects to a PostgreSQL instance via `DBI`/`DBD::Pg`, inspects system catalogs (`pg_settings`, `pg_stat_database`, `pg_stat_user_tables`, `pg_stat_user_indexes`, `pg_index`, `pg_stat_statements`) alongside local OS metrics when available, and outputs a severity-tagged (`[OK]`, `[INFO]`, `[WARN]`, `[BAD]`, `[HIGH]`) CLI health audit covering memory sizing, connection ceilings, index hygiene, and autovacuum/bloat health.

## 2. Installation and Setup
- **Execution Method:** Executed from the macOS host via the Python wrapper `tools/postgresqltuner/run_postgresqltuner.py --label <scenario>`, invoking `postgresqltuner.pl` over TCP (`localhost:5432`) against the `tuning_lab_pg17` Docker container.
- **Dependencies:** Requires Perl 5, `libpq`, `DBI`, and `DBD::Pg` (`cpanm --notest DBI DBD::Pg` with `PERL5LIB="$HOME/perl5/lib/perl5"` on macOS), plus downloading `postgresqltuner.pl` (~1,600 lines) directly from the upstream GitHub repository.
- **Docker Visibility Constraint:** Because PostgreSQL runs inside Docker (`tuning_lab_pg17`) while `postgresqltuner.pl` runs on the macOS host over TCP, the script cannot read the container's `/proc/meminfo`, cgroup memory ceilings, or Linux `sysctl` parameters (`vm.swappiness`, `vm.overcommit_memory`). Instead, it falls back to host-side system metrics (reporting `max memory usage + effective_cache_size - shared_buffers is 20.44% of the amount of RAM` based on the macOS host rather than the container's `free -h` allocation of `<INSERT_CONTAINER_RAM>` across `<INSERT_NPROC>` vCPUs).
- **Runtime:** Sub-second to ~1.5 seconds per run; zero write locks or catalog mutations.

## 3. Data Sources
- PostgreSQL system catalogs and cumulative statistics views: `pg_settings`, `pg_stat_database`, `pg_stat_user_tables`, `pg_stat_user_indexes`, `pg_index`, `pg_class`, `pg_namespace`, and `pg_stat_statements` (when enabled), supplemented by host OS memory queries when executed locally.

## 4. Features Tested
- [x] Configuration & memory audit (`S05`: `work_mem`, `effective_cache_size`, `shared_buffers`, `maintenance_work_mem`, `checkpoint_timeout`)
- [x] Duplicate & redundant index detection (`S02`: identical B-tree key signatures on `orders.customer_id`)
- [x] Unused index detection (`S03`: `idx_scan = 0` user indexes across `customers` and `orders`)
- [x] Bloat & autovacuum diagnostics (`S04`: dead-tuple accumulation and disabled `autovacuum` on `orders`)
- [x] Temporary-file and cache-hit warnings (`S08`: disk temp-file generation when `work_mem` is constrained)

## 5. Four Core Evaluation Criteria
1. **Bottleneck Identification (2 / 4):** Accurately flags instance-level memory starvation (`S05`), table bloat (`S04`), and global temp-file activity (`S08`) from cumulative stats, but cannot diagnose query-level execution bottlenecks (`S01` missing index, `S06` non-SARGable sequential scan, `S07` type-cast join) because it does not inspect `EXPLAIN` plans or slow-query logs.
2. **Index Analysis (3 / 4):** Strong static catalog auditing—immediately detects both duplicate B-tree indexes (`S02`) and zero-scan unused indexes (`S03`) with exact index names and byte sizes, though it cannot recommend *new* missing indexes (`S01`) or composite/functional indexes (`S06`).
3. **Tuning Recommendations (3 / 4):** Emits concrete, actionable parameter adjustments (`shared_buffers`, `effective_cache_size`, `work_mem`, `maintenance_work_mem`, index cleanup), though heuristic rules produce false positives in containerized/observability testbeds (e.g., flagging `log_min_duration_statement=0` as `[BAD]` despite intentional `pgBadger` logging, and recommending `wal_sync_method = fsync_writethrough` based on host OS assumptions).
4. **Reporting Capabilities (2 / 4):** Fast, deterministic plain-text CLI output with clear `[OK]`/`[WARN]`/`[BAD]`/`[HIGH]` severity prefixes that are easy to archive and `grep`, but lacks visual charts, HTML dashboards, or execution-plan tree formatting.

## 6. Experimental Observations (Scenarios S01–S08)
| Scenario | Observed in postgresqltuner? | Advice / Warnings Emitted | Notes |
|---|---|---|---|
| S01 (Missing index) | No | No missing-index alert emitted (`[OK]` on existing index structure) | Blind to missing indexes; requires query-plan or workload analysis (`pgMustard` / `pgBadger`). |
| S02 (Duplicate indexes) | Yes | Flagged duplicate B-tree indexes on `public.orders` (`idx_orders_customer_dup_a`, `idx_orders_customer_dup_b` duplicating `idx_orders_customer_id`) | Identified via `pg_index` key-column comparison immediately after setup. |
| S03 (Unused indexes) | Yes | Flagged 3 unused indexes with `idx_scan = 0` (`idx_customers_phone_unused`, `idx_orders_payment_method_unused`, `idx_orders_region_priority_unused`) | Note: In production, `idx_scan = 0` requires a multi-day observation window after `pg_stat_reset()`. |
| S04 (Table bloat) | Yes | Flagged high dead-tuple / bloat ratio on `public.orders` (`120,000` updated rows + `40,000` inserts with `autovacuum_enabled=false`) | Caught via `pg_stat_user_tables` (`n_dead_tup` vs. `n_live_tup`) and table storage ratios. |
| S05 (Poor config) | Yes | Emitted `[WARN]`/`[BAD]` alerts on starved `work_mem` (`256 kB`), `effective_cache_size` (`64 MB`), `maintenance_work_mem` (`4 MB`), and aggressive `checkpoint_timeout` (`60 s`) | Directly flagged every degraded parameter injected by `s05_poor_config/setup.sql`. |
| S06 (Slow seq scans) | No | No alert for non-SARGable `lower(email)` or `EXTRACT(year FROM order_date)` predicates | Catalog-level tool; does not parse SQL `WHERE` clauses or `Seq Scan` filter selectivity. |
| S07 (Inefficient joins) | No | No alert for `(o.customer_id)::text = (c.customer_id)::text` implicit cast join | Cannot inspect join strategies (`Nested Loop` vs. `Hash Join`) or type-cast index suppression. |
| S08 (Sorting & temp files) | Partial | Flags temp-file generation / low `work_mem` at the database level when temp bytes accumulate in `pg_stat_database`, without identifying the offending `ORDER BY` query | Detects the symptom (`temp_bytes` / small `work_mem`) globally rather than isolating the specific query. |

## 7. Ground-Truth Detection Score
- **Score:** `10 / 16` *(Pending P1/P3 cross-review)*
  - Bottleneck Identification: `2 / 4`
  - Index Analysis: `3 / 4`
  - Tuning Recommendations: `3 / 4`
  - Reporting Capabilities: `2 / 4`

## 8. Screenshots and Raw Outputs
- Raw text reports:
  - `reports/tool_reports/postgresqltuner_baseline_20261206T155157Z.txt`
  - `reports/tool_reports/postgresqltuner_s01_missing_index_20261206T155206Z.txt`
  - `reports/tool_reports/postgresqltuner_s02_duplicate_indexes_20261206T155208Z.txt`
  - `reports/tool_reports/postgresqltuner_s03_unused_indexes_20261206T155210Z.txt`
  - `reports/tool_reports/postgresqltuner_s04_table_bloat_20261206T155214Z.txt`
  - `reports/tool_reports/postgresqltuner_s05_poor_config_20261206T155217Z.txt`
  - `reports/tool_reports/postgresqltuner_s06_slow_seq_scan_20261206T155218Z.txt`
  - `reports/tool_reports/postgresqltuner_s07_inefficient_joins_20261206T155220Z.txt`
  - `reports/tool_reports/postgresqltuner_s08_sorting_temp_files_20261206T155221Z.txt`

## 9. Setup Effort
- **Moderate-Low (~10 minutes one-time setup):** Single standalone Perl script with zero server-side extensions required, but requires installing Perl `DBI` and `DBD::Pg` (plus PostgreSQL `libpq` headers on macOS or `libdbd-pg-perl` inside Debian/Ubuntu containers) before first execution. Once configured, each audit executes in ~1 second.

## 10. Cost and Licensing
- **License:** GNU General Public License v3.0 (GPLv3 — Open Source, Free)
- **Cost:** \$0 (no commercial tiers, feature paywalls, or trial expiration)

## 11. Limitations
- **Docker / Remote Host Blindness:** When run outside the database container over TCP, `postgresqltuner.pl` reads the client machine's OS memory/architecture rather than Docker cgroup limits and cannot inspect container-local `sysctl` kernel parameters or disk mount options.
- **Zero Query-Plan Visibility:** Does not parse `EXPLAIN (ANALYZE, BUFFERS)` plans or PostgreSQL query logs, making it blind to missing indexes (`S01`), non-SARGable predicates (`S06`), and type-cast join regressions (`S07`).
- **Context-Insensitive Heuristics:** Applies static rule-of-thumb thresholds (e.g., flagging `log_min_duration_statement=0` as `[BAD]` and assuming `max_connections * work_mem * 1.5` worst-case RAM allocation) that can misjudge intentional observability setups or pooled workloads.

## 12. Final Assessment
`postgresqltuner` is an ideal **first-pass configuration and catalog hygiene scanner** (`10/16`): in under two seconds, it reliably catches duplicate indexes (`S02`), unused indexes (`S03`), table bloat (`S04`), and severely misconfigured memory/checkpoint settings (`S05`) with zero licensing cost. However, because it has no visibility into query execution plans or Docker container cgroup boundaries, it must be paired with plan-level (`pgMustard`) and log-level (`pgBadger`) tools to diagnose query-specific bottlenecks (`S01`, `S06`–`S08`).
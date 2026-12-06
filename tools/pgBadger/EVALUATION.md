# Tool Evaluation: pgBadger

- **Evaluator:** P1 – Mrida Hingmire (cross-reviewed by P2/P3)
- **Tool Category:** Offline PostgreSQL log analyzer
- **Official Project:** https://pgbadger.darold.net/
- **Version tested:** pgBadger 12.4 on Perl 5.38.2 (WSL Ubuntu), against PostgreSQL 17 logs
- **Evaluation date:** 2026-12-04

## 1. Purpose and Architecture
pgBadger is a Perl script that parses PostgreSQL server logs (stderr, csvlog, jsonlog or syslog) and produces a self-contained HTML report (and optionally JSON). The report covers normalized query rankings, slowest individual queries, temp files, checkpoints, autovacuum, locks, errors and connections. It works entirely **out-of-band**: it never connects to the database, so it sees only what PostgreSQL chose to log.

## 2. Setup
### 2.1 PostgreSQL logging (`database/initialization/postgresql.conf`)
| Setting | Value | Why pgBadger needs it |
|---|---|---|
| `logging_collector` / `log_destination` | on / `stderr` | file-based logs |
| `log_filename` | `postgresql-%Y-%m-%d.log` | daily files. The runner picks the file by window date. |
| `log_line_prefix` | `%t [%p]: [%l-1] user=%u,db=%d,app=%a,client=%h ` | must match pgBadger's `-p` exactly |
| `lc_messages` | `C` | pgBadger parses English messages only |
| `log_min_duration_statement` | `0` | log every statement with its duration. Overhead is measured in `experiments/overhead/`. |
| `log_checkpoints`, `log_lock_waits`, `log_autovacuum_min_duration=0`, `log_temp_files=0` | on | populate the checkpoint, lock, vacuum and temp-file sections |

### 2.2 Workflow
1. `python tools/pgBadger/run_pgbadger_scenarios.py [--scenarios s01,s08]`: for each scenario it runs `setup.sql`, records the UTC window start, then runs `probe.sql` ×N (+ optional pgbench), records the window end and runs `restore.sql`.
2. `tools/pgBadger/collect_logs.py` copies the logs out of the container into `logs/postgresql/` (gitignored, 41 MB for 2026-12-04).
3. pgBadger runs once per window: `pgbadger -p '<prefix>' -b '<begin>' -e '<end>' -O <dir> -o pgbadger_<sid>.html <log>`. A second run writes `.json` for machine-readable evidence.
4. Outputs: `reports/tool_reports/pgbadger_<sid>.html`, `results/raw/pgbadger_json/pgbadger_<sid>.json`, windows in `scenario_windows.json`.

### 2.3 Setup effort
- **Medium.** pgBadger is not packaged for Windows, so it needs WSL/Linux + Perl (`apt install pgbadger`). The PostgreSQL logging changes need a restart. The prefix has to match `-p` exactly. pgBadger does not validate it, so a mismatch shows up as an empty or near-empty report rather than an error.
- **Report generation time (measured 2026-12-06):** 148 s and ~31 MB peak memory for one report (S01 window) on WSL Ubuntu, single process (`/usr/bin/time`). The daily log was **364 MB**, because `log_min_duration_statement = 0` logs every statement. Even a 15-second `-b`/`-e` window still parses the whole file, so cost grows with log size, not window size. pgBadger's `-j` (parallel parsing) or per-hour log rotation would cut this. At that rate the eight scenario reports (HTML + JSON = 16 runs) take about 40 minutes (16 × 148 s, estimated, not separately timed).
- **Setup time:** not timed precisely. In practice it was one sitting: installing WSL + `apt install pgbadger`, editing `postgresql.conf` and restarting the container, then getting the `-p` prefix to match the log line format (the slowest part, because a mismatch gives an empty report with no error).

## 3. Cost and Licensing
PostgreSQL License (open source), $0. No account and no network access needed. Logs never leave the machine.

## 4. Scenario Results
Windows are from `results/raw/pgbadger_json/scenario_windows.json`. Numbers below are read from the pgBadger JSON output, not computed separately.

| Scenario | Detected? | What pgBadger reported | Root cause visible? |
|---|---|---|---|
| **S01 Missing index** | **Yes (symptom)** | The normalized query `select … from orders where order_status = ? and order_date >= …` was **#1 by total time: 55.3 s of 59.8 s (92%)** over 780 calls, avg 70.8 ms, max 224 ms. The two other S01 probe queries averaged 76 ms and 56 ms. | No. It shows *which* query is slow and how often it runs, but not that a seq scan is involved or which index to add. |
| **S05 Poor configuration** | **Yes (partial)** | **5 checkpoint warnings** ("checkpoints occurring too frequently") under `max_wal_size=96MB`, `checkpoint_timeout=1min`, 23,754 buffers written by checkpoints. **72 temp files / 70.2 MB** (`work_mem=256kB`). The pgbench `END` (commit) step ranked #1 at 81.5 s total, a WAL/fsync pressure signal. | Partly. Checkpoint frequency points directly at `max_wal_size`. Temp files point at `work_mem`. `effective_cache_size` / `random_page_cost` are invisible. |
| **S06 Slow seq scan** | **Yes (symptom)** | Top slowest: the `EXTRACT(YEAR FROM order_date) = 2024` query (avg 108.7 ms, max 125.9 ms) and the `LOWER(email)` lookup (avg 24.3 ms) | No. A 24 ms single-row lookup looks unremarkable unless you already know it should take <1 ms. |
| **S08 Sorting / temp files** | **Yes (strong)** | **20 temp files, 506 MB total, largest 34.7 MB**, each tied to its query text. The window query averaged 1,241 ms and the deep-OFFSET sort 959 ms. | Yes, largely. Temp files attributed to specific queries make the `work_mem` / sort problem obvious. |
| S02 Duplicate indexes | **No** | The report is indistinguishable from the baseline: the same top query (the unindexed status/date lookup, 55.8 s of 59.6 s). The only trace is the `CREATE INDEX` / `ANALYZE` DDL lines from setup, which reveal nothing about redundancy. | No. Index definitions and usage are never logged. |
| S03 Unused indexes | **No** | Same as S02. The report looks like the baseline. A tool that only sees executed statements cannot report an index that is never used. | No |
| S04 Table bloat | **No** | Probe queries are listed (the bloated seq scan averaged 58.3 ms, which is unremarkable without a reference point). The scenario disables autovacuum, so the autovacuum/autoanalyze sections are empty. Paradoxically, the misconfiguration removes the only log signal pgBadger could have used. | No. Dead tuples are visible only through `pgstattuple` / `pg_stat_user_tables`. |
| S07 Inefficient joins | **Partial (symptom)** | **30 temp files, 32.0 MB total, largest 2.0 MB**, attributed to the join queries (`work_mem=512kB` → multi-batch hash joins). The join queries rank as the slowest (avg 130.5 ms and 70.3 ms). | No. The `customer_id::text = customer_id::text` cast that defeats the FK index is invisible without a plan. |

Windows: S02 06:21:29–06:21:44, S03 06:21:50–06:22:05, S04 06:22:15–06:22:20, S07 17:13:42–17:13:48 UTC (the host slept between S04 and S07; each window is self-contained).

## 5. Four Core Evaluation Criteria
1. **Bottleneck identification: strong for workload-level symptoms.** It ranks queries by *total* time across the whole workload (frequency × duration). That is how S01's query surfaced as 92% of DB time even though each call took only 70 ms. Temp-file and checkpoint sections diagnose S08 and S05 directly.
2. **Index analysis: none.** pgBadger never sees plans or catalogs. It cannot say "seq scan", "missing index", "duplicate" or "unused". With `auto_explain` enabled it can display logged plans, but it still gives no index advice.
3. **Tuning recommendations: none explicit.** It reports evidence (checkpoint warnings, temp files, slow queries) and leaves the conclusions to the DBA.
4. **Reporting: excellent.** Single-file HTML with charts per minute, top-N tables, query examples with timestamps, and per-user/app/db breakdowns. JSON output makes the findings scriptable (as this evaluation does).

## 6. Useful Features Observed
- Normalized query ranking (total time, count, average) that separates hot frequent queries from rare slow ones.
- Temp-file attribution to individual statements, with size.
- Checkpoint warnings and checkpoint write statistics.
- Time-window slicing (`-b/-e`), which lets one log file produce one report per scenario.
- JSON output for reproducible, automated evidence extraction.

## 7. Limitations
- **Logging overhead:** `log_min_duration_statement = 0` writes one log line per statement. S05's 30 s pgbench window logged 120k statements. See `experiments/overhead/` for the measured TPS cost. Production setups usually use a threshold (e.g. 100–250 ms), which **hides** frequent-but-fast offenders like the S01 query.
- **Log volume and parse time:** with full statement logging, the 2026-12-04 log grew from 41 MB to **364 MB** after six 60-second benchmark runs (the S01 "after" runs ran ~1,800 TPS × 3 statements). pgBadger has to scan the whole file even for a 15-second `-b/-e` window. Each report then took about **2 minutes** (WSL reading from `/mnt/c`), versus seconds before. Mitigations are `-j N` (parallel parsing), log rotation by size/hour, or `log_min_duration_statement > 0`.
- **Silent failure** on a prefix or `lc_messages` mismatch.
- **No catalog visibility**, so it is blind to S02/S03 and largely to S04.
- **Retrospective only:** it analyses logs after the fact, with no live view.
- Windows needs WSL/Docker/Perl.

## 8. Evidence
- HTML: `reports/tool_reports/pgbadger_{baseline_clean,s01..s08}.html` (one per scenario)
- JSON: `results/raw/pgbadger_json/`
- Raw logs: `logs/postgresql/postgresql-2026-12-04.log` (kept locally, gitignored because of size, 364 MB; regenerate with `collect_logs.py`)
- Screenshots (`reports/screenshots/pgbadger/`), rendered with headless Chrome from the committed HTML reports above, so they show exactly what the report contains:
  - `pgbadger_s01_time_consuming_queries.png`: the S01 status/date query ranked #1, 55.3 s total over 780 calls.
  - `pgbadger_s05_checkpoint_causes.png`: all 5 checkpoints in the S05 window were caused by WAL volume (`max_wal_size` too small).
  - `pgbadger_s08_temp_file_queries.png`: the deep-OFFSET sort generating ~30–33 MiB temp files per execution, with query text and timestamp.

## 9. Ground-Truth Detection Score
- **Score: 5 / 16** (P1 proposal; P3 cross-review agreed, 2026-12-06). S01 1, S02 0, S03 0, S04 0, S05 1, S06 1, S07 1, S08 1. See the scoring notes in `experiments/tool_evaluations/ground_truth_matrix.md` (S05/S08 are borderline 2).
- **Criteria ratings (1–5):** Bottleneck identification **4** · Index analysis **1** · Tuning recommendations **1** · Reporting **5**.

## 10. Final Assessment
pgBadger is built to answer *"what is the database spending its time on?"* across a whole workload (compare with the other three tools once their evaluations are in), at zero cost and with no data leaving the machine. It surfaced S01, S05, S06, S07 and S08 from logs alone and missed S02, S03 and S04 entirely. It does not answer *"why, and what should I change?"*: there is no plan, index or configuration advice. In our workflow it is the **detection** stage, and pgMustard (plans) or catalog-based tools (postgresqltuner / dbForge) provide the **diagnosis**.

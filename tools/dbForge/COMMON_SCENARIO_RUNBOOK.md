# dbForge common-scenario validation (P3)

Purpose: observe native dbForge diagnostic output on the exact shared queries, not rerun optimization experiments. Keep the 16 preliminary screenshots and save new evidence as `official_Sxx_*.png` in `reports/screenshots/dbforge/`. Do not change the shared scenario scripts or other tool scores. The helper prints SELECT statements from the current repository, removing the EXPLAIN wrapper for native profiling; it performs no database actions.

## Safety and reproducibility

Use only your isolated local `tuning_lab_pg17` container; coordinate before changing a shared instance. Do not run while other benchmarks are active. Confirm the database and connection (localhost:5433 for Atika, default host port 5432 elsewhere). The scenarios intentionally reset cumulative statistics; preserve previous output before setup. Review `setup.sql` and `restore.sql` for each scenario first. Setup/restore are not exact snapshots: they drop named indexes, reset configuration overrides, and S04 rewrites the table. If any named index or override was intentionally present, or the database is not a disposable clean baseline, stop and use a fresh isolated lab instead. Do not run S04 or server-wide S05/S07/S08 until these conditions have been checked. Record initial and final settings and row counts. No force resets or deleting volumes.

## Workflow for S01 (start here)

PowerShell from repository root:

```powershell
$scenario = 's01_missing_index'
Get-Content "database/scenarios/$scenario/setup.sql" -Raw | docker exec -i tuning_lab_pg17 psql -X -U projectuser -d tuning_lab -v ON_ERROR_STOP=1
if ($LASTEXITCODE -ne 0) { throw 'Setup failed: inspect state before proceeding' }
python tools/dbForge/prepare_common_probes.py s01
```

Copy only the first SELECT into dbForge (not its original EXPLAIN wrapper), enable Query Profiler, execute, inspect Plan Diagram and Top Operations. Save `official_S01_plan.png` and optionally `official_S01_top_operations.png`. Record whether the tool itself gives a specific index recommendation; if none observed, state so. Do not create an index. Then restore even if the profiler did not work:

```powershell
Get-Content "database/scenarios/$scenario/restore.sql" -Raw | docker exec -i tuning_lab_pg17 psql -X -U projectuser -d tuning_lab -v ON_ERROR_STOP=1
if ($LASTEXITCODE -ne 0) { throw 'Restore failed: stop and investigate' }
```

## Remaining checks (one diagnostic pass)

| Scenario | Exact observation | Mode | Evidence |
|---|---|---|---|
| S02 | Official duplicate definitions (expand index_definition to show full keys) | SQL editor and Database Explorer | official_S02_indexes.png |
| S03 | Official customer-range workload SELECT followed by usage statistics for three *_unused indexes | SQL editor | official_S03_usage.png |
| S04 | orders dead tuples, pgstattuple, NORTH aggregate | SQL editor; profiler for aggregate if useful | official_S04_bloat.png |
| S05 | Six degraded settings, grouped revenue query | SQL editor then profiler | official_S05_settings.png, official_S05_plan.png |
| S06 | LOWER(email), EXTRACT(YEAR) predicates | Profiler | official_S06_email.png, official_S06_year.png |
| S07 | VIP cast join and low-memory hash join | Profiler | official_S07_cast.png, official_S07_hash.png |
| S08 | Deep OFFSET sort and window sort; temp files | Profiler and SQL editor | official_S08_offset.png, official_S08_window.png |

Use the same setup and restore commands with the matching directory and `sXX` helper argument. Do not run scenarios in parallel. For S03 run both SELECTs in order; zero scans is only evidence within the observation window. For S04 check clean row counts and absence of prior suffixes before setup, confirm dead tuples before restore, and verify row count, suffix removal and autovacuum setting after restore. S04 restore runs VACUUM FULL and locks the table. S05/S07/S08 use ALTER SYSTEM and pg_reload_conf; check existing overrides before setup (query below), reconnect dbForge after reload, verify effective settings before profiling, and verify the original values after restore. If overrides already exist for affected parameters, stop rather than resetting them blindly. For S05, profiling one query alone does not establish checkpoint pressure; report that part as not assessed unless observed under the shared workload. For S07/S08 capture original EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) output from probe.sql if the GUI does not show hash batches, disk sort method or temp blocks. Label these manual ground truth rather than native tool advice.

```sql
SELECT name, setting, unit, source, sourcefile, pending_restart
FROM pg_settings
WHERE name IN ('work_mem','maintenance_work_mem','effective_cache_size',
               'random_page_cost','max_wal_size','checkpoint_timeout')
ORDER BY name;
SELECT name, setting, applied, error, sourcefile
FROM pg_file_settings
WHERE name IN ('work_mem','maintenance_work_mem','effective_cache_size',
               'random_page_cost','max_wal_size','checkpoint_timeout')
ORDER BY seqno;
```

If permissions prevent inspecting configuration sources, do not proceed with server-wide changes until the lab administrator verifies them. Existing S02 screenshot shows correct index names, but definitions are truncated; S03–S08 preliminary screenshots have the gaps documented in COMMON_SCENARIO_CHECKLIST.md. Use the new observations to score 0/1/2 using the shared rubric, not the expected-results CSV. Record no native recommendation observed only if you actually checked. Do not claim that manual SQL results are automatic recommendations. Preserve unresolved cases as TBD.

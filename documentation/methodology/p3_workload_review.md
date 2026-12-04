# P3 workload review (T-04)

The existing `workload/pgbench/custom_order_oltp.sql` and `workload/custom_queries/01_benchmark_queries.sql` are retained unchanged to preserve the preliminary baseline and the harness's hard-coded Q1–Q6 definitions. The workload has one customer/order aggregation, one returned-order date filter with ordering, and one loyalty-point update per pgbench script invocation. The unused `amt` variable does not create an insert. The script has no explicit BEGIN/COMMIT, so each SQL statement is autocommitted; pgbench TPS counts completed script iterations, not individual SQL statements or atomic business transactions. Do not describe it as an insert workload or claim a weighted mix. The single-row update changes data and can generate bloat over time: seed before each independently measured condition and hold the reset/warm-up policy constant. Do not reseed after applying a scenario that intentionally alters the dataset.

| Query | Pattern | Expected use |
|---|---|---|
| Q1 | Status/date filter, order by, limit | S01 composite-index opportunity |
| Q2 | Filtered aggregate | S01 related selectivity/index investigation |
| Q3 | Integer-key join, grouped aggregate, sort | Join reference, not the cast-join S07 probe |
| Q4 | Exact email lookup | SARGable reference for S06 |
| Q5 | Region filter, top-N sort | Sort reference, not guaranteed disk spill |
| Q6 | VIP/delivered join and aggregate | Join reference |

The six standard queries are distinct from the scenario probes; a successful standard benchmark does not prove that S05–S08 symptoms were reproduced. Capture scenario probe plans separately. Use `02_verify_workload.sql` on the clean seeded database only. Existing preliminary results must not be compared with a changed workload or different run settings. If a transactional/insert workload is desired, agree on a new version with P1/P2 and regenerate both baseline and optimized results.

## Scenario mapping discrepancy
The repository defines S05 poor configuration, S06 slow sequential scans, S07 inefficient joins, and S08 sorting/temp files. The separate P3 assignment names S05 configuration, S06 joins, S07 sorting, but its numeric IDs disagree with repository definitions. Confirm whether T-18 is S05–S07 (by ID) or S05/S07/S08 (by subject). Until confirmed, preserve the repository mapping and do not alter scenario files.

# dbForge common-scenario evidence checklist

Use existing `database/scenarios/*/setup.sql`, `probe.sql`, and `restore.sql` on the isolated lab only. Coordinate with teammates; never run concurrent scenario changes. Review restoration scripts and initial state before setup. S05 changes server-wide settings; do not run blindly. Do not recreate scenario scripts or repeat three-run optimization benchmarks. The purpose is to observe dbForge itself under matching conditions, recording native warnings separately from manual SQL.

| ID | Official evidence target | Gap in preliminary screenshots |
|---|---|---|
| S01 | RETURNED/date filter, LIMIT 100, exact projection | LIMIT 25 instead |
| S02 | Official duplicate index metadata | Manual test indexes, truncated definitions |
| S03 | Official unused indexes after scenario workload | Different test index |
| S04 | orders dead tuples and storage | Separate customers copy |
| S05 | Degraded memory/planner/checkpoint settings and group-by probe | Normal settings only |
| S06 | LOWER(email) and EXTRACT(YEAR) probes | full_name lookup instead |
| S07 | VIP typecast join and low-memory hash join | Different aggregate |
| S08 | Deep OFFSET and window sort | Full-table sort instead |

For each matching scenario save one or two screenshots showing the query and tool output. Record any native actionable recommendation verbatim, or explicitly record none observed. Manual SQL is supporting ground truth only. Update official scores only after this pass. Keep teammates' columns and expected-results CSV unchanged until their own observations are available.

## Completion update
All eight selected diagnostic probes have screenshot evidence; see EVALUATION.md §7 for score and caveats. Final S08 restoration confirmation and peer review remain pending.

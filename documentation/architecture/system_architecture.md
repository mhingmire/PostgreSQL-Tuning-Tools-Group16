# System architecture

## Environment and data flow
The shared lab uses `postgres:17` in Docker Compose, container `tuning_lab_pg17`, database `tuning_lab` and role `projectuser`. The host port is configurable through `POSTGRES_PORT` (default 5432; P3 used 5433 because 5432 was occupied). PostgreSQL listens on 5432 inside the container. Credentials remain in local `.env`. The `pgdata` volume persists the database and logs under `/var/lib/postgresql/data/pgdata/log`. The configuration and initialization SQL are mounted from the repository. The shared dataset comprises 20,000 customers and 500,000 orders, plus pgbench scale 50 tables. The benchmark harness executes workloads and stores raw and processed evidence.

![Lab architecture](../../reports/figures/architecture/postgresql_lab_architecture.png)

## PostgreSQL internals and observability
A client statement is parsed, planned using catalog statistics and executed by backend processes. The executor accesses relations and indexes via shared buffers and the operating system; WAL records changes for durability, and checkpoint/background processes manage writes. The lab configures shared_buffers=256MB, work_mem=4MB, effective_cache_size=768MB, maintenance_work_mem=64MB and random_page_cost=1.1 at baseline. `work_mem` is an operation-level budget, not a global cap; concurrent operations can multiply memory use. The lab enables pg_stat_statements, track_io_timing and full statement logging. These settings affect observability and may themselves incur overhead; use P2's measured results rather than assume a cost.

## Integration paths
| Tool | Input | Output / role |
|---|---|---|
| pgBadger | Copied PostgreSQL logs via `tools/pgBadger/collect_logs.py` | HTML/JSON workload symptom analysis; offline, no direct connection |
| pgMustard | JSON execution plans via `tools/pgMustard/export_scenario_plans.py` | Browser-based query diagnosis; actual tips pending P1 evidence |
| dbForge | Direct TCP SQL connection, Windows GUI | Interactive profiler, plan tree, diagram, top operations, manually queried catalogs |
| postgresqltuner | TCP catalog queries via Perl runner | Intended configuration/index audit; observed findings pending P2 evidence |

## Combined workflow
![Combined workflow](../../reports/figures/architecture/combined_tuning_workflow.png)

The workflow is a proposed synthesis, not a claim that every tool generated verified advice. Detect frequent or expensive statements, inspect plans and catalog evidence, compare with the known scenario, test a controlled change, record beneficial and unsuccessful outcomes, and restore the initial condition. P1's Experiment 1 documents an insufficient memory adjustment for S08; P3's Experiment 3 demonstrates several improvements but the planner-cost change retains the same operator structure, making causality uncertain. Native recommendations must be distinguished from analyst-derived fixes. Do not treat sequential scans or zero index counts as inherently bad.

## Reproduction
Editable Graphviz DOT sources are in this directory. Regenerate from repository root with `dot -Tpng documentation/architecture/postgresql_lab_architecture.dot -o reports/figures/architecture/postgresql_lab_architecture.png` (repeat for the workflow and SVG). PNG and SVG are supplied. Sources: `docker-compose.yml`, `database/initialization/postgresql.conf`, `database/statistics/collect_stats.sql`, tool evaluation documents and benchmark results. PostgreSQL background reference: https://www.postgresql.org/docs/17/monitoring-stats.html.

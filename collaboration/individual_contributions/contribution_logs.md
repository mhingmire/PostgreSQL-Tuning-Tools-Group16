# Individual Contribution Log

**Course:** COMPSCI 4411/9538, Group 16  
**Topic:** PostgreSQL Tuning Tools  
**Status:** Complete (December 2026)

## Role Mapping
- **P1:** Mrida Hingmire
- **P2:** Jasnav Bajaj
- **P3:** Atika Hussain

The full commit history on GitHub (`git log --format="%an %ad %s" --date=short`) is the detailed record of who changed what and when.

## Early entries
| Date | Member (Role) | Task ID | Summary of Work | Peer Reviewer | Hours |
|---|---|---|---|---|---:|
| 2026-11-25 | Mrida Hingmire (P1) | T-01, T-02, T-05 | Docker PG17 setup, benchmark runner harness, pgbench scale 50 init | Jasnav Bajaj | 4.0 |
| 2026-11-25 | Jasnav Bajaj (P2) | T-01, T-03, T-06 | 500k deterministic order generator, S01-S04 scenario scripts | Atika Hussain | 4.0 |
| 2026-11-25 | Atika Hussain (P3) | T-01, T-04, T-07 | Custom OLTP/analytical workload SQL, S05-S08 scenario scripts | Mrida Hingmire | 4.0 |

## Final task status (T-01 to T-22)
Task IDs follow [TEAM_DIVISION.md](../TEAM_DIVISION.md). "Done by" records who actually delivered the task.

| Task | Summary | Done by | Status | Evidence |
|---|---|---|---|---|
| T-01 | Docker PG17 and DBeaver setup | All | Done | `docker-compose.yml`; all three data fingerprints in `documentation/reproducibility/clean_machine_reproducibility.md` §6 |
| T-02 | Customers schema, pgbench scale 50 | P1 | Done | `database/schema/`, `database/seed/02_init_pgbench.py` |
| T-03 | Orders schema, 500k seeded data | P2 | Done | `database/seed/01_generate_order_data.sql` |
| T-04 | Workload SQL | P3 | Done | `workload/pgbench/`, `workload/custom_queries/` |
| T-05 | Benchmark harness | P1 | Done | `workload/benchmark_scripts/run_benchmark.py` |
| T-06 | Scenarios S01-S04 | P1, P2 | Done | `database/scenarios/s01..s04` |
| T-07 | Scenarios S05-S08 | P2, P3 | Done | `database/scenarios/s05..s08` |
| T-08 | Comparison and figure scripts | P3 | Done | `results/comparison/compare_before_after.py`, `reports/figures/` |
| T-09 | Overhead experiment | P2 (first run), P1 (canonical re-run) | Done | `experiments/overhead/overhead_protocol.md`; canonical run `overhead_20261206T183549Z` |
| T-10 | Baseline and scenario peer review | All | Done | `results/processed/baseline_clean_*`; `experiments/tool_evaluations/ground_truth_matrix.md` |
| T-11 | pgBadger evaluation | P1 | Done | `tools/pgBadger/EVALUATION.md`, `reports/tool_reports/pgbadger_*.html` |
| T-12 | pgMustard evaluation | P1 | Done | `tools/pgMustard/EVALUATION.md`, `reports/screenshots/pgmustard/` |
| T-13 | postgresqltuner evaluation | P2 (P1 cross-review) | Done | `tools/postgresqltuner/EVALUATION.md` §13, `reports/tool_reports/postgresqltuner_*.txt` |
| T-14 | dbForge Studio evaluation | P3 | Done | `tools/dbForge/EVALUATION.md`, `reports/screenshots/dbforge/` |
| T-15 | Cross-tool audit and scoring | P3, P1 | Done | `experiments/tool_evaluations/CROSS_TOOL_COMPARISON.md`, `observed_detection_scores.csv` |
| T-16 | Experiment 1 (S01, S08) | P1 | Done | `experiments/optimization/EXPERIMENT1_S01_S08.md` |
| T-17 | Experiment 2 (S02-S04) | P2 (first run), P1 (canonical re-run) | Done | `experiments/optimization/EXPERIMENT2_S02_S04.md`; canonical run `exp2_20261206T183136Z` |
| T-18 | Experiment 3 (S05-S07) | P3 | Done | `experiments/optimization/EXPERIMENT3_FINDINGS.md` |
| T-19 | Report: methodology and baseline | P1 | Done | `documentation/report/latex/main.tex` |
| T-20 | Report: tools, overhead, limitations | P2, P1 | Done | `documentation/report/latex/main.tex` |
| T-21 | Report: architecture and comparison | P3 | Done | `documentation/report/latex/main.tex`, `documentation/architecture/` |
| T-22 | Final report, slides, demo, reproducibility | All | Done | Report PDF, `presentation/`, `documentation/reproducibility/`; 30 automated tests in `tests/` |

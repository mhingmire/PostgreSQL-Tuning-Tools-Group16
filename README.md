# PostgreSQL Tuning Tools: A Ground-Truth Evaluation of Detection, Diagnosis and Measured Impact

**COMPSCI 4411/9538, Group 16, Western University, December 2026**  
Mrida Hingmire (P1), Jasnav Bajaj (P2), Atika Hussain (P3)

We tested the five PostgreSQL tuning tools from the course readings (the built-in **statistics system**, **pgBadger**, **pgMustard**, **dbForge Studio** and **postgresqltuner**) against **eight performance problems we injected on purpose**, so the right answer was known in advance. Every tool was scored with one rule, and every fix was measured three times before and after.

**Start here:** read the [final report (PDF)](documentation/report/latex/PostgreSQL_Tuning_Tools_Group16_Final_Report.pdf). Everything else in this repository is the code and evidence behind it.

---

## Key results

| Finding | Number | Where |
|---|---|---|
| Tool detection scores (out of 16) | pgMustard **7**, pgBadger **5**, dbForge **4**, postgresqltuner **4** | Report Table V |
| No problem was fully solved by more than one tool | 8 of 8 scenarios | Report §VI-B |
| Adding the S01 composite index | query **46.6×** faster, throughput **20.1×** | Report Table VII |
| The textbook fix for sort spills (more `work_mem`) | made one query **45% slower** | Report Table VIII |
| Dropping unused / duplicate indexes | inserts **37%** / **26%** faster | Report Table IX |
| Removing a type cast that no tool named (S07) | throughput **21.10 → 465.07 TPS (22×)** | Report Table X |
| Cost of full statement logging (needed by pgBadger) | **−4.6%** TPS (within run-to-run noise), **364 MB** of log per day | Report Table XI |

---

## Deliverables

| Deliverable | Location |
|---|---|
| **Final report (PDF, IEEE format, 7 pages)** | [documentation/report/latex/PostgreSQL_Tuning_Tools_Group16_Final_Report.pdf](documentation/report/latex/PostgreSQL_Tuning_Tools_Group16_Final_Report.pdf) |
| Report source (LaTeX) and Overleaf instructions | [documentation/report/latex/](documentation/report/latex/) (`main.tex`, `refs.bib`, `figures/`, [README](documentation/report/latex/README.md)) |
| **Presentation slides (PDF, 27 slides)** | [presentation/slides/Group16_Final_Presentation_Slides.pdf](presentation/slides/Group16_Final_Presentation_Slides.pdf), editable [.pptx](presentation/slides/Group16_Final_Presentation_Slides.pptx) (outline in [SLIDES.md](presentation/slides/SLIDES.md), script in [FINAL_SPEAKING_SCRIPT.md](presentation/slides/FINAL_SPEAKING_SCRIPT.md)) |
| Live demo script and SQL | [presentation/demo/DEMO_SCRIPT.md](presentation/demo/DEMO_SCRIPT.md), [presentation/demo/sql/](presentation/demo/sql/) |
| Demo video plan | [presentation/demo_video/demo_video_plan.md](presentation/demo_video/demo_video_plan.md) |
| Reproducibility guide (clean machine + data fingerprints) | [documentation/reproducibility/clean_machine_reproducibility.md](documentation/reproducibility/clean_machine_reproducibility.md) |
| Automated tests (30) | [tests/](tests/) (see [Tests](#tests)) |

---

## Where to find everything

| If you want... | Open |
|---|---|
| The tool scores and the scoring rule | [experiments/tool_evaluations/ground_truth_matrix.md](experiments/tool_evaluations/ground_truth_matrix.md), [observed_detection_scores.csv](experiments/tool_evaluations/observed_detection_scores.csv) |
| All four tools compared side by side | [experiments/tool_evaluations/CROSS_TOOL_COMPARISON.md](experiments/tool_evaluations/CROSS_TOOL_COMPARISON.md) |
| Each tool's full evaluation | [pgBadger](tools/pgBadger/EVALUATION.md) · [pgMustard](tools/pgMustard/EVALUATION.md) · [dbForge](tools/dbForge/EVALUATION.md) · [postgresqltuner](tools/postgresqltuner/EVALUATION.md) |
| Raw tool output (proof behind each score) | [reports/tool_reports/](reports/tool_reports/) (pgBadger HTML, postgresqltuner text), [reports/screenshots/](reports/screenshots/) (pgBadger, pgMustard, dbForge), [tools/pgMustard/exported_plans/](tools/pgMustard/exported_plans/) |
| Experiment 1: missing index (S01), sort spills (S08) | [experiments/optimization/EXPERIMENT1_S01_S08.md](experiments/optimization/EXPERIMENT1_S01_S08.md) |
| Experiment 2: duplicate / unused indexes, bloat (S02-S04) | [experiments/optimization/EXPERIMENT2_S02_S04.md](experiments/optimization/EXPERIMENT2_S02_S04.md) |
| Experiment 3: configuration, scans, joins (S05-S07) | [experiments/optimization/EXPERIMENT3_FINDINGS.md](experiments/optimization/EXPERIMENT3_FINDINGS.md) |
| Logging overhead | [experiments/overhead/overhead_protocol.md](experiments/overhead/overhead_protocol.md) |
| The eight injected problems | [database/scenarios/](database/scenarios/) (each has `setup.sql`, `probe.sql`, `restore.sql`; overview in its [README](database/scenarios/README.md)) |
| PostgreSQL architecture analysis | [documentation/architecture/system_architecture.md](documentation/architecture/system_architecture.md) |
| Methodology and the statistics views used as ground truth | [documentation/methodology/experimental_methodology.md](documentation/methodology/experimental_methodology.md), [postgresql_statistics_views.md](documentation/methodology/postgresql_statistics_views.md) |
| Challenges we hit and how we solved them | Report §VIII; [P2](documentation/methodology/P2_CHALLENGES_LOG.md) and [P3](documentation/methodology/P3_CHALLENGES_LOG.md) challenge logs |
| Raw benchmark data and processed results | [results/raw/](results/raw/), [results/processed/](results/processed/), [results/comparison/](results/comparison/) |
| Charts | [reports/figures/](reports/figures/) |
| Who did what | [collaboration/TEAM_DIVISION.md](collaboration/TEAM_DIVISION.md) (final outcome) and [collaboration/](collaboration/) |

**Superseded runs.** A few early result files are kept for transparency but are not used in the report: the first Experiment 2 run (confounded by a leftover index) and the first overhead run (affected by drift). Each is marked as superseded in its experiment document.

---

## Repository layout

```text
database/        schema, seeded data generator, extensions, 8 scenario folders (S01-S08)
workload/        pgbench workload script, diagnostic queries, benchmark harness (run_benchmark.py)
experiments/     baseline, Experiments 1-3, overhead study, tool scoring and comparison
tools/           one folder per tool: evaluation, helper scripts, exported plans
results/         raw/ (pgbench logs, plans), processed/ (CSV/JSON summaries), comparison/
reports/         figures, screenshots, raw tool reports
documentation/   report (LaTeX + PDF), architecture, methodology, reproducibility, setup guides
presentation/    slides, speaking script, demo script and SQL, demo video plan
collaboration/   team division, contribution log, git workflow
tests/           30 automated tests
```

---

## Setup and running the lab

### Prerequisites
- **Docker Desktop** (Compose v2+), **Git**, **Python 3.10+** with `python-dotenv`, `pytest` and `matplotlib`
- Optional: **DBeaver** (visual inspection); Perl or WSL (pgBadger, postgresqltuner); a browser (pgMustard); Windows (dbForge Studio)

### 1. Start PostgreSQL 17
```powershell
git clone https://github.com/mhingmire/PostgreSQL-Tuning-Tools-Group16.git
cd PostgreSQL-Tuning-Tools-Group16
Copy-Item .env.example .env        # then set POSTGRES_PASSWORD in .env (never commit .env)
docker compose up -d
docker compose ps                  # tuning_lab_pg17 should be "healthy"
```
On first start, Docker creates the extensions (`pg_stat_statements`, `pgstattuple`, `pg_buffercache`) and the `customers` / `orders` tables.

### 2. Load the data
```powershell
Get-Content database\seed\01_generate_order_data.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
python database\seed\02_init_pgbench.py
Get-Content database\initialization\02_verify_setup.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```
To confirm your data is identical to ours, run the fingerprint check in [clean_machine_reproducibility.md §6](documentation/reproducibility/clean_machine_reproducibility.md).

### 3. Connect with DBeaver (optional)
Host `localhost`, port `5432`, database `tuning_lab`, user `projectuser`, password from your `.env`. If you get "password authentication failed" with the right password, another PostgreSQL is running on port 5432 (see [dbeaver_connection_guide.md](documentation/setup_guides/dbeaver_connection_guide.md)).

### 4. Run a benchmark
```powershell
python workload\benchmark_scripts\run_benchmark.py --label my_run --workload custom_orders --runs 3 --duration 60
```
Results are written to `results/raw/` and `results/processed/`.

### 5. Try one scenario (S01, missing index)
```powershell
Get-Content database\scenarios\s01_missing_index\setup.sql   -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
Get-Content database\scenarios\s01_missing_index\probe.sql   -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
Get-Content database\scenarios\s01_missing_index\restore.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```
Always run `restore.sql` before the next scenario, so one problem cannot affect another.

### 6. Re-run the experiments
```powershell
python experiments\optimization\run_experiment1.py                     # S01, S08
python experiments\optimization\run_experiment2.py --runs 3 --reps 5   # S02-S04
python experiments\optimization\run_experiment3.py                     # S05-S07 (query level)
python experiments\overhead\measure_overhead.py --runs 3 --duration 60 --interleave
```
Each experiment document lists its exact protocol and canonical result files.

### 7. Stop or reset
```powershell
docker compose stop        # stop, keep data
docker compose start       # start again
docker compose down -v     # delete the container AND all data
```

---

## Tests

```powershell
python -m pytest -v tests
```
30 tests, each described in a comment at the top of the test:

| Group | Tests | What they check |
|---|---:|---|
| Comparison script (`test_p3_comparison.py`) | 1-5 | before/after % changes; refuses mismatched or under-sampled runs |
| Code logic (`CodeLogic`) | 6-12 | percentile maths, pgbench output parsing, plan parsing, experiment statistics, rotated overhead order |
| Scenario scripts (`ScenarioScripts`) | 13-16 | every scenario is complete; each restore undoes every index and setting its setup creates |
| Report vs. data (`ReportMatchesData`) | 17-23 | every headline number in the report is recomputed from `results/processed/` and must match |
| Report source (`ReportSource`) | 24-27 | no placeholders; citations, cross-references and figures resolve; `.env` not committed |
| Live lab (`LiveLab`) | 28-30 | data fingerprint, clean state, S01 index changes the plan (skipped if Docker is not running; changes nothing) |

# Optimization Experiment 2: Duplicate Indexes (S02), Unused Indexes (S03), Table Bloat (S04)

- **Owner:** P2 – Jasnav Bajaj (first run). Re-designed and re-run by P1 – Mrida Hingmire after cross-review (2026-12-06).
- **Canonical run:** `exp2_20261206T183136Z` (script `experiments/optimization/run_experiment2.py`)
- **Environment:** PostgreSQL 17.12 (Docker), P1 workstation, `work_mem` 4MB, lab started from a verified clean state (`orders_pkey`, `idx_orders_customer_id` only) and left in the same state.

## 1. Why the first run is not used
The first run (`results/comparison/s0{2,3,4}_before_vs_s0{2,3,4}_after.*`, raw `results/raw/s0{2,3,4}_{before,after}_20261206T17*`) reported throughput rising from 115–131 TPS to about 8,700 TPS (68×) after dropping duplicate or unused indexes, or after vacuuming. None of these changes can make the status/date query (Q1) fall from ~21 ms to ~0.6 ms. The run statistics show the cause:

| Run | Sequential scans of `orders` | Index scans | `orders` total size |
|---|---:|---:|---:|
| S02 before | 7,947 | 4,470 | 133.7 MB |
| S02 after | **9** | **597,997** | **166.3 MB** |
| S04 before | 7,193 | 4,082 | 170.8 MB |
| S04 after | **9** | **541,089** | **211.2 MB** |

Dropping indexes or `VACUUM FULL` should shrink `orders`; it grew by 33–40 MB, and the status/date query stopped scanning the table. An index serving that query (S01's fix) was present in every "after" run, so the measured gain is S01's, not S02–S04's. The files are kept for transparency but are **not** used in the report.

## 2. Method (corrected run)
The read-mostly custom workload never writes to `orders`, so a workload benchmark cannot show the cost of extra `orders` indexes. Each problem is measured where its cost actually occurs:

| Scenario | Cost measured | Measurement |
|---|---|---|
| S02, S03 | write amplification and storage | 20,000-row `INSERT` into `orders` in a rolled-back transaction: `EXPLAIN (ANALYZE, BUFFERS, WAL)` execution time, WAL bytes, buffers; index sizes. Table `VACUUM`ed after each insert so runs stay independent. |
| S04 | scan I/O and storage | scenario probe `SELECT COUNT(*), SUM(total_amount) FROM orders WHERE shipping_region = 'NORTH'` with `EXPLAIN (ANALYZE, BUFFERS)`; heap size and dead tuples (`pgstattuple`). |

Protocol: 3 runs per scenario; each run applies `setup.sql` ("before"), records 1 warm-up + 5 executions, applies `restore.sql` (the fix: drop the duplicates, drop the unused indexes, `VACUUM FULL`), and records 1 warm-up + 5 executions. "Before" and "after" therefore alternate within every run. The database state was recorded for every condition (`results/processed/exp2_20261206T183136Z_summary.json`, `meta.states`).

## 3. Results (mean of 3 run-means ± SD)

| Scenario | Metric | Before | After | Change |
|---|---|---:|---:|---:|
| **S02** duplicates | 20k-row insert | 643.3 ± 20.5 ms | **476.6 ± 31.7 ms** | **−25.9%** |
| | WAL written per insert | 9.27 MB | 5.44 MB | −41% |
| | `orders` index storage | 23.8 MB | 16.0 MB | −7.7 MB |
| | read check (`customer_id = 12345`) | 0.29 ms, Index Scan | 0.28 ms, Index Scan | none |
| **S03** unused | 20k-row insert | 726.2 ± 14.7 ms | **457.3 ± 4.2 ms** | **−37.0%** |
| | WAL written per insert | 8.13 MB | 5.44 MB | −33% |
| | index storage (`orders` + `customers`) | 26.8 MB | 19.3 MB | −7.5 MB |
| **S04** bloat | probe scan | 91.2 ± 5.3 ms | 89.2 ± 6.0 ms | −2% (within noise) |
| | buffers touched per scan | 18,096 | 13,526 | −25% |
| | heap size | 148.2 MB | 110.8 MB | −25% |
| | `orders` index storage | 22.7 MB | 15.1 MB | −33% |
| | dead tuples | 159,837 (22.7%) | 0 | |

Per-run insert means (ms): S02 before 643.3 / 663.8 / 622.8, after 487.5 / 440.8 / 501.5; S03 before 709.3 / 733.6 / 735.7, after 453.2 / 461.5 / 457.3. The ranges do not overlap in either scenario.

## 4. Interpretation
- **S02, S03: the expected improvement occurred.** Every extra B-tree must be updated on every insert. Removing two duplicate indexes made a 20,000-row insert 26% faster and cut its WAL by 41%; removing three unused indexes made it 37% faster. Reads did not change: with duplicates, the planner simply used one of three identical indexes. This confirms postgresqltuner's S03 advice ("remove them"), the one scenario where it scored 2.
- **S04: storage improved; scan time did not.** `VACUUM FULL` removed 159,837 dead tuples and 25% of the heap pages, and each scan touched 25% fewer buffers. Execution time did not change measurably because the whole table stays in memory (the OS page cache), so reading extra pages is cheap. On a table larger than memory, the 25% extra pages would become 25% extra disk reads. This is the same lesson as S08's `work_mem` result: a problem that tools flag correctly does not always cost time on a given system, and only measurement shows whether it does.
- The S03 write gain (37%) exceeds S02's (26%) because S03 adds three indexes, two of them on `orders`, including a two-column index.

## 5. Reproduction
```text
python experiments/optimization/run_experiment2.py --runs 3 --reps 5
```
Outputs: `results/processed/exp2_<stamp>_{summary.csv,summary.json,per_run.csv}`, `results/raw/exp2_<stamp>/per_run.json`.

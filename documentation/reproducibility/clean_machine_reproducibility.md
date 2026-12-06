# Clean-Machine Reproducibility Guide

Use this checklist to reproduce the entire PostgreSQL 17 lab and benchmark suite from scratch on a clean Windows, macOS, or Linux workstation.

## 1. Prerequisites
- Docker Desktop running (`docker info` succeeds)
- Python 3.10+ (`pip install python-dotenv matplotlib`)
- Git

## 2. Clone & Configure
```powershell
git clone https://github.com/mhingmire/PostgreSQL-Tuning-Tools-Group16.git
cd PostgreSQL-Tuning-Tools-Group16
Copy-Item .env.example .env
# Edit .env to set POSTGRES_PASSWORD
```

## 3. Start & Verify PostgreSQL 17
```powershell
docker compose up -d
docker compose ps
```
Wait until `tuning_lab_pg17` reports `healthy`.

## 4. Seed Datasets (Order Management + pgbench Scale 50)
```powershell
Get-Content database\seed\01_generate_order_data.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
python database\seed\02_init_pgbench.py
Get-Content database\initialization\02_verify_setup.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```
Expected verification outputs:
- PostgreSQL `17.x`
- Extensions active: `pg_stat_statements`, `pgstattuple`, `pg_buffercache`
- `customers`: `20,000` rows; `orders`: `500,000` rows; `pgbench_accounts`: `5,000,000` rows

## 5. Run Baseline Benchmark (>=3 runs)
```powershell
python workload\benchmark_scripts\run_benchmark.py --label clean_repro_baseline --workload custom_orders --runs 3 --duration 30
```
Check `results/processed/` for the generated JSON/CSV summary and `results/raw/` for per-run logs.

## 6. Dataset Fingerprint (run on every machine)
The seed is deterministic, so every machine must produce identical data. Run this right after step 4:
```powershell
docker exec tuning_lab_pg17 psql -U projectuser -d tuning_lab -At -c "SELECT 'orders', count(*), sum(total_amount), md5(string_agg(order_id||':'||customer_id||':'||order_status||':'||order_date||':'||total_amount, ',' ORDER BY order_id)), count(*) FILTER (WHERE notes LIKE '%bloat-pass%') FROM orders UNION ALL SELECT 'customers', count(*), sum(loyalty_points), md5(string_agg(customer_id||':'||email, ',' ORDER BY customer_id)), 0 FROM customers;"
```
Expected output:
```text
orders|500000|628388933.59|8484001e7f8b34d4ccd53290deda2002|0
customers|20000|50080255|bc9ab82f458241dcd58d2351f1f65754|0
```
- The two **MD5 hashes** must match exactly. If they don't, the data differs and results are not comparable.
- `sum(loyalty_points)` is **50080255 only right after seeding**: the workload updates loyalty points, so it changes after any benchmark. That is expected; only the hashes matter then.
- The last `orders` column counts leftover S04 markers and must be **0**. If not, run `database/scenarios/s04_table_bloat/restore.sql` or reseed.

| Machine | orders MD5 | customers MD5 | Matches? | Date |
|---|---|---|---|---|
| Mrida (P1) | `8484001e…2002` | `bc9ab82f…1754` | yes | 2026-12-06 |
| Atika (P3) | `8484001e…2002` | `bc9ab82f…1754` | yes | 2026-12-06 |
| Jasnav (P2) | `3d83c5bb…929a` | `bc9ab82f…1754` | yes to the second; `order_date` differs below one second (Apple Silicon; see note) | 2026-12-06 |

## 7. Clean-Environment Test Record
**2026-12-06, P1 machine (Windows 11, Docker Desktop 29.9.3).** Fresh `git clone` of `finalbranch` at `c2540a8` into an empty folder, new `.env` from `.env.example`, and a separate container and volume (port 5434) so the existing lab was not reused. Steps 3–6 followed exactly as written above.

| Check | Expected | Result |
|---|---|---|
| Container start | healthy | healthy in under 15 s |
| Seed orders/customers | 20,000 / 500,000 rows | yes (19 s) |
| pgbench init, scale 50 | ~5,000,000 accounts | yes (25 s) |
| `02_verify_setup.sql` | PostgreSQL 17.x, 3 extensions, settings from config file | PostgreSQL 17.12; `pg_stat_statements`, `pgstattuple`, `pg_buffercache`; all settings `configuration file` |
| Fingerprint (§6) | both MD5 match | **identical** to the lab database |
| Baseline, 3 × 30 s | comparable to the lab baseline (100.7 ± 7.6 TPS, 60 s runs) | 88.6 / 101.1 / 93.7 TPS, no failures |
| Demo SQL (`presentation/demo/sql/`) | plans as described in `DEMO_SCRIPT.md` | all 7 files behaved as described; restore returned to 2 indexes |

**Fingerprint note (Jasnav, P2).** Jasnav's `customers` hash, row counts and `sum(total_amount)` match, but the full `orders` hash differs. The per-column check below (both servers run PostgreSQL 17.12; `SET timezone = 'UTC'`) locates the difference: `customer_id`, `order_status`, `total_amount` and `order_date` truncated to the second are identical, and only the sub-second part of `order_date` differs. The seed computes `order_date` as `random() * INTERVAL '900 days'`; Jasnav's server is `aarch64` (Apple Silicon) and the others are x86-64, and the floating-point result is rounded differently in the last microseconds. No query or scenario in this project depends on sub-second timestamps, so results are comparable across all three machines.

| Column hash | P1 (x86-64) | P2 (aarch64) |
|---|---|---|
| `customer_id` | `9d67554a…ae50` | `9d67554a…ae50` |
| `order_status` | `5e853c28…8b50` | `5e853c28…8b50` |
| `total_amount` | `fc385144…62fb` | `fc385144…62fb` |
| `order_date` to the second | `341bf827…13ed` | `341bf827…13ed` |
| `order_date` full precision | `defa97c9…48a3` | `7fc3afaf…b2c7` |

Command:
```text
docker exec tuning_lab_pg17 psql -U projectuser -d tuning_lab -At -c "SET timezone='UTC'; SELECT md5(string_agg(customer_id::text, ',' ORDER BY order_id)), md5(string_agg(order_status, ',' ORDER BY order_id)), md5(string_agg(total_amount::text, ',' ORDER BY order_id)), md5(string_agg(date_trunc('second', order_date)::text, ',' ORDER BY order_id)), md5(string_agg(order_date::text, ',' ORDER BY order_id)) FROM orders;"
```

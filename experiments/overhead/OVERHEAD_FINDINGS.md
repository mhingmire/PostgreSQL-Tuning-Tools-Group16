> **Superseded (2026-12-06).** This page reports the first run, `overhead_20261206T145736Z` (fixed profile order, 3 × 20 s). It is not used in the report: its own `minimal_obs` runs fell from 143.0 to 114.6 TPS, so drift over time, not logging, explains the differences below. The canonical run is `overhead_20261206T183549Z` (rotated order, 3 × 60 s): minimal 102.1 ± 4.1, slow-query 101.7 ± 4.3, full logging 97.5 ± 9.1 TPS (−4.6%, within run-to-run variation). See `overhead_protocol.md` and Section VI-H of the report.

# Monitoring and Logging Overhead Findings

- **Lead:** P2 – Jasnav Bajaj
- **Date:** 2026-12-06
- **Script:** `experiments/overhead/measure_overhead.py --runs 3 --duration 20`
- **Environment:** PostgreSQL 17 (Docker `tuning_lab_pg17`, 3.8 GiB RAM, 8 vCPUs), `custom_orders` workload

## 1. Profiles Tested
- **`minimal_obs` (Baseline):** `log_min_duration_statement = -1`, `track_io_timing = off`, `log_checkpoints = off`, `log_lock_waits = off`
- **`stats_and_slow_logs`:** `log_min_duration_statement = 200ms`, `track_io_timing = on`, `log_checkpoints = on`, `log_lock_waits = on`
- **`full_pgbadger_logging`:** `log_min_duration_statement = 0` (every statement logged for full `pgBadger` ingestion), `track_io_timing = on`, `log_checkpoints = on`, `log_lock_waits = on`

## 2. Results (Mean of n = 3 20-second runs; Δ% relative to `minimal_obs`)

| Profile | Runs | TPS Mean | Δ TPS (%) | Avg Latency (ms) | Mean Run p95 Latency (ms) |
|---|---:|---:|---:|---:|---:|
| `minimal_obs` (Baseline) | 3 | 130.211 | — | 77.456 | 128.368 |
| `stats_and_slow_logs` | 3 | 121.263 | −6.87% | 82.478 (+6.48%) | 136.473 (+6.31%) |
| `full_pgbadger_logging` | 3 | 119.380 | −8.32% | 83.941 (+8.37%) | 134.262 (+4.59%) |

## 3. Key Findings
- Enabling I/O timing alongside slow-query, checkpoint, and lock-wait logging (`stats_and_slow_logs`) reduced mean throughput by **6.87%** and increased average latency by **6.48%**.
- Under `full_pgbadger_logging`, we observed an **8.32%** throughput reduction (119.38 TPS) and an **8.37%** increase in average latency (83.94 ms).
- **Caveat:** Because each profile toggles multiple logging and timing parameters across three runs, these results show an observed overhead under the full-logging profile rather than isolating statement logging alone. Nevertheless, they indicate that `log_min_duration_statement = 0` should be reserved for targeted diagnostic windows rather than permanent production use.

## 4. Evidence Artifact
- `results/processed/overhead_*.csv`

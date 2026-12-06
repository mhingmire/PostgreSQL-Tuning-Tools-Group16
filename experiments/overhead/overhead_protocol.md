# Monitoring & Logging Overhead Measurement Protocol

To evaluate tool monitoring overhead fairly, we measure identical `pgbench` workloads (`custom_orders`, 3 repetitions each) across three observability profiles using `experiments/overhead/measure_overhead.py`:

1. **`minimal_obs`:** `log_min_duration_statement = -1`, `track_io_timing = off`, `log_checkpoints = off`, `log_lock_waits = off` (minimum instrumentation control).
2. **`stats_and_slow_logs`:** `log_min_duration_statement = 200`, `track_io_timing = on`, `log_checkpoints = on`, `log_lock_waits = on` (production-style slow-query logging).
3. **`full_pgbadger_logging`:** `log_min_duration_statement = 0`, `track_io_timing = on` (logs every query for full pgBadger workload profiling).

Additionally, manual/periodic inspection tools (`pgMustard` single-plan `EXPLAIN ANALYZE BUFFERS`, `postgresqltuner` one-shot SQL diagnostic pass, and `dbForge Studio` query profiler session) are documented for active-session vs. passive overhead.

## Results (canonical run `overhead_20261206T183549Z`, P1 workstation)

Command: `python experiments/overhead/measure_overhead.py --runs 3 --duration 60 --interleave`
10 clients, 2 threads, `custom_orders` workload. Profile order rotated per run (run 1: minimal, slow, full; run 2: slow, full, minimal; run 3: full, minimal, slow), so drift over time affects every profile equally.

| Profile | TPS mean ± SD | Per-run TPS | Avg latency (ms) | p95 latency (ms) |
|---|---:|---|---:|---:|
| `minimal_obs` | 102.1 ± 4.1 | 100.5 / 106.8 / 99.1 | 98.0 | 145.6 |
| `stats_and_slow_logs` | 101.7 ± 4.3 | 98.4 / 106.6 / 100.2 | 98.4 | 145.4 |
| `full_pgbadger_logging` | 97.5 ± 9.1 | 96.3 / 107.1 / 89.1 | 103.2 | 164.5 |

**Interpretation.**
- Slow-query logging (200 ms threshold): −0.4% TPS. No measurable cost.
- Full statement logging: −4.6% mean TPS and +13% mean p95 latency. Both differences are smaller than the run-to-run variation. The per-run ranges of the minimal and full profiles overlap, and in run 2 full logging was the fastest profile. With 3 runs, a throughput cost below about 5% cannot be distinguished from noise on this system.
- The measurable costs of full logging are storage and analysis time: 364 MB of log per day, and 148 s and 31 MB of memory per pgBadger report (`tools/pgBadger/EVALUATION.md`).

**Superseded run.** `overhead_20261206T145736Z` (fixed profile order, 20 s runs, a different machine) reported 130.2 / 121.3 / 119.4 TPS (−8.3% for full logging). Its own minimal-profile runs fell from 143.0 to 114.6 TPS, so drift over time, not logging, explains the difference. It is kept for transparency and is not used in the report.

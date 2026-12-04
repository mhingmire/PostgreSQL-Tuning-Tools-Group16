"""Optimization Experiment 1 (P1): before/after query-performance study for S01 and S08.

S01 (missing index): queries filtering orders on (order_status, order_date) run
    without, then with, the composite index idx_orders_status_date.
    Measured two ways:
      * query level  - repeated EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) of the probe queries
      * workload level - run_benchmark.py (custom_orders pgbench workload, which contains
                         the S01 query) with identical parameters before and after.
S08 (sort spilling to disk): large ORDER BY / window queries measured at
    work_mem = 256kB (scenario), 4MB (lab baseline), 32MB (memory fix, v1) and
    4MB + order-providing indexes (index fix, v2) that remove the sorts altogether.
    The table is VACUUMed first so every S08 condition sees the same visibility map
    (index-only scans in v2 depend on it).

Every condition is measured in >= 3 independent runs; each run executes every
query --query-reps times after one unrecorded warm-up execution. The first plan
of each condition is saved as execution-plan evidence.

Usage:
    python experiments/optimization/run_experiment1.py               # S01 + S08
    python experiments/optimization/run_experiment1.py --scenario s08
    python experiments/optimization/run_experiment1.py --skip-pgbench
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIO_ROOT = REPO_ROOT / "database" / "scenarios"

S01_QUERIES = {
    "S01_Q1_returned_recent": (
        "SELECT order_id, customer_id, order_date, total_amount, shipping_region "
        "FROM orders WHERE order_status = 'RETURNED' "
        "AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00' "
        "ORDER BY order_date DESC LIMIT 100"
    ),
    "S01_Q2_cancelled_priority_agg": (
        "SELECT COUNT(*), SUM(total_amount) FROM orders "
        "WHERE order_status = 'CANCELLED' AND priority_flag = TRUE"
    ),
    "S01_Q3_pending_june_range": (
        "SELECT order_id, customer_id, total_amount FROM orders "
        "WHERE order_status = 'PENDING' "
        "AND order_date BETWEEN TIMESTAMPTZ '2024-06-01 00:00:00+00' AND TIMESTAMPTZ '2024-07-01 00:00:00+00'"
    ),
}

S08_QUERIES = {
    "S08_Q1_deep_offset_sort": (
        "SELECT order_id, customer_id, order_status, total_amount, notes "
        "FROM orders ORDER BY total_amount DESC, order_date DESC, notes LIMIT 500 OFFSET 100000"
    ),
    "S08_Q2_window_rank_sort": (
        "SELECT customer_id, order_id, total_amount, "
        "ROW_NUMBER() OVER (PARTITION BY shipping_region ORDER BY total_amount DESC, order_id) AS region_rank "
        "FROM orders WHERE order_date >= TIMESTAMPTZ '2024-06-01 00:00:00+00' "
        "ORDER BY region_rank LIMIT 200"
    ),
}

S08_INDEX_DDL = (
    "CREATE INDEX IF NOT EXISTS idx_orders_amount_date ON orders (total_amount DESC, order_date DESC); "
    "CREATE INDEX IF NOT EXISTS idx_orders_region_amount_id ON orders "
    "(shipping_region, total_amount DESC, order_id) INCLUDE (customer_id, order_date); "
    "VACUUM (ANALYZE) orders;"
)
S08_INDEX_DROP = (
    "DROP INDEX IF EXISTS idx_orders_amount_date; DROP INDEX IF EXISTS idx_orders_region_amount_id; ANALYZE orders;"
)

S01_INDEX_DDL = (
    "CREATE INDEX IF NOT EXISTS idx_orders_status_date ON orders (order_status, order_date DESC); "
    "ANALYZE orders;"
)


class Lab:
    def __init__(self, container: str, user: str, db: str) -> None:
        self.container, self.user, self.db = container, user, db

    def psql(self, sql: str) -> str:
        proc = subprocess.run(
            ["docker", "exec", "-i", self.container, "psql", "-v", "ON_ERROR_STOP=1",
             "-U", self.user, "-d", self.db, "-At"],
            input=sql, capture_output=True, text=True, check=True,
        )
        return proc.stdout.strip()

    def psql_file(self, path: Path) -> str:
        return self.psql(path.read_text(encoding="utf-8"))

    def explain(self, sql: str) -> dict[str, Any]:
        return json.loads(self.psql(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql};"))[0]

    def temp_counters(self) -> tuple[int, int]:
        out = self.psql(
            "SELECT temp_files || ',' || temp_bytes FROM pg_stat_database WHERE datname = current_database();"
        )
        files, nbytes = out.split(",")
        return int(files), int(nbytes)


def walk(node: dict[str, Any]):
    yield node
    for child in node.get("Plans", []) or []:
        yield from walk(child)


def plan_features(plan_json: dict[str, Any]) -> dict[str, Any]:
    root = plan_json["Plan"]
    nodes = list(walk(root))
    scans = sorted({
        f"{n['Node Type']}({n.get('Index Name') or n.get('Relation Name', '')})"
        for n in nodes if "Scan" in n["Node Type"]
    })
    sorts = sorted({
        f"{n.get('Sort Method', '?')}/{n.get('Sort Space Type', '?')}:{n.get('Sort Space Used', '?')}kB"
        for n in nodes if n["Node Type"] == "Sort"
    } | {
        "incremental sort (presorted: " + ",".join(n.get("Presorted Key", [])) + ")"
        for n in nodes if n["Node Type"] == "Incremental Sort"
    })
    return {
        "execution_ms": float(plan_json.get("Execution Time", 0.0)),
        "planning_ms": float(plan_json.get("Planning Time", 0.0)),
        "shared_hit": int(root.get("Shared Hit Blocks", 0)),
        "shared_read": int(root.get("Shared Read Blocks", 0)),
        "temp_read": int(root.get("Temp Read Blocks", 0)),
        "temp_written": int(root.get("Temp Written Blocks", 0)),
        "rows_removed_by_filter": sum(int(n.get("Rows Removed by Filter", 0)) for n in nodes),
        "scan_nodes": "; ".join(scans),
        "sort_nodes": "; ".join(sorts),
        "total_cost": float(root.get("Total Cost", 0.0)),
    }


def measure_condition(
    lab: Lab, scenario: str, condition: str, queries: dict[str, str],
    runs: int, reps: int, plan_dir: Path,
) -> list[dict[str, Any]]:
    """Return one row per (run, query) with mean metrics over `reps` executions."""
    rows: list[dict[str, Any]] = []
    for qid, sql in queries.items():  # warm-up, not recorded
        lab.explain(sql)
    for run in range(1, runs + 1):
        for qid, sql in queries.items():
            files0, bytes0 = lab.temp_counters()
            samples = []
            for rep in range(reps):
                pj = lab.explain(sql)
                if run == 1 and rep == 0:
                    (plan_dir / f"{condition}__{qid}.json").write_text(
                        json.dumps([pj], indent=2) + "\n", encoding="utf-8")
                samples.append(plan_features(pj))
            files1, bytes1 = lab.temp_counters()
            times = [s["execution_ms"] for s in samples]
            first = samples[0]
            row = {
                "scenario": scenario,
                "condition": condition,
                "run": run,
                "query_id": qid,
                "reps": reps,
                "mean_exec_ms": round(statistics.fmean(times), 3),
                "median_exec_ms": round(statistics.median(times), 3),
                "min_exec_ms": round(min(times), 3),
                "max_exec_ms": round(max(times), 3),
                "samples_ms": ";".join(f"{t:.3f}" for t in times),
                "mean_planning_ms": round(statistics.fmean(s["planning_ms"] for s in samples), 3),
                "shared_hit": first["shared_hit"],
                "shared_read": first["shared_read"],
                "temp_written_blocks": first["temp_written"],
                "rows_removed_by_filter": first["rows_removed_by_filter"],
                "pg_temp_files_delta": files1 - files0,
                "pg_temp_bytes_delta": bytes1 - bytes0,
                "total_cost": first["total_cost"],
                "scan_nodes": first["scan_nodes"],
                "sort_nodes": first["sort_nodes"],
            }
            rows.append(row)
            print(f"  [{condition}] run {run} {qid}: mean={row['mean_exec_ms']:.2f} ms "
                  f"temp_files+={row['pg_temp_files_delta']} sort={row['sort_nodes'] or '-'} "
                  f"scan={row['scan_nodes']}")
    return rows


def run_benchmark(label: str, runs: int, duration: int | None) -> Path | None:
    cmd = [sys.executable, str(REPO_ROOT / "workload" / "benchmark_scripts" / "run_benchmark.py"),
           "--label", label, "--workload", "custom_orders", "--runs", str(runs)]
    if duration:
        cmd += ["--duration", str(duration)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    print(proc.stdout)
    for line in proc.stdout.splitlines():
        if line.startswith("Saved processed JSON to:"):
            return Path(line.split(":", 1)[1].strip())
    return None


def summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault((r["scenario"], r["condition"], r["query_id"]), []).append(r)
    out = []
    for (scenario, condition, qid), rs in groups.items():
        means = [r["mean_exec_ms"] for r in rs]
        samples = sorted(float(x) for r in rs for x in r["samples_ms"].split(";"))
        p95_idx = max(0, round(0.95 * (len(samples) - 1)))
        out.append({
            "scenario": scenario,
            "condition": condition,
            "query_id": qid,
            "runs": len(rs),
            "mean_of_run_means_ms": round(statistics.fmean(means), 3),
            "stddev_across_runs_ms": round(statistics.stdev(means), 3) if len(means) > 1 else 0.0,
            "median_all_samples_ms": round(statistics.median(samples), 3),
            "p95_all_samples_ms": round(samples[p95_idx], 3),
            "n_samples": len(samples),
            "cv_pct": round(100 * statistics.stdev(means) / statistics.fmean(means), 2) if len(means) > 1 and statistics.fmean(means) else 0.0,
            "temp_written_blocks": rs[0]["temp_written_blocks"],
            "pg_temp_files_per_run": round(statistics.fmean(r["pg_temp_files_delta"] for r in rs), 1),
            "shared_hit": rs[0]["shared_hit"],
            "shared_read": rs[0]["shared_read"],
            "rows_removed_by_filter": rs[0]["rows_removed_by_filter"],
            "scan_nodes": rs[0]["scan_nodes"],
            "sort_nodes": rs[0]["sort_nodes"],
        })
    return out


def write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenario", choices=["s01", "s08", "all"], default="all")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--query-reps", type=int, default=5)
    ap.add_argument("--duration", type=int, default=None, help="pgbench seconds (default: .env)")
    ap.add_argument("--skip-pgbench", action="store_true")
    args = ap.parse_args()

    lab = Lab(os.getenv("POSTGRES_CONTAINER", "tuning_lab_pg17"),
              os.getenv("POSTGRES_USER", "projectuser"),
              os.getenv("POSTGRES_DB", "tuning_lab"))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_dir = REPO_ROOT / "results" / "raw" / f"exp1_{stamp}"
    plan_dir = raw_dir / "plans"
    plan_dir.mkdir(parents=True, exist_ok=True)
    processed = REPO_ROOT / "results" / "processed"
    processed.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    meta: dict[str, Any] = {
        "timestamp_utc": stamp, "runs": args.runs, "query_reps": args.query_reps,
        "server_version": lab.psql("SHOW server_version;"),
        "shared_buffers": lab.psql("SHOW shared_buffers;"),
        "baseline_work_mem": lab.psql("SHOW work_mem;"),
        "benchmarks": {},
    }

    if args.scenario in ("s01", "all"):
        print("== S01: missing composite index ==")
        lab.psql_file(SCENARIO_ROOT / "s01_missing_index" / "setup.sql")
        rows += measure_condition(lab, "S01", "s01_before_no_index", S01_QUERIES,
                                  args.runs, args.query_reps, plan_dir)
        if not args.skip_pgbench:
            meta["benchmarks"]["s01_before"] = str(run_benchmark("exp1_s01_before", args.runs, args.duration))
        lab.psql(S01_INDEX_DDL)
        meta["s01_index_size"] = lab.psql("SELECT pg_size_pretty(pg_relation_size('idx_orders_status_date'));")
        rows += measure_condition(lab, "S01", "s01_after_composite_index", S01_QUERIES,
                                  args.runs, args.query_reps, plan_dir)
        if not args.skip_pgbench:
            meta["benchmarks"]["s01_after"] = str(run_benchmark("exp1_s01_after", args.runs, args.duration))
        lab.psql_file(SCENARIO_ROOT / "s01_missing_index" / "restore.sql")

    if args.scenario in ("s08", "all"):
        print("== S08: sorts spilling to temp files ==")
        try:
            lab.psql("VACUUM (ANALYZE) orders;")
            for wm, cond in (("256kB", "s08_before_workmem_256kB"),
                             ("4MB", "s08_baseline_workmem_4MB"),
                             ("32MB", "s08_after_workmem_32MB")):
                lab.psql(f"ALTER SYSTEM SET work_mem = '{wm}'; SELECT pg_reload_conf();")
                assert lab.psql("SHOW work_mem;") == wm, "work_mem did not reload"
                rows += measure_condition(lab, "S08", cond, S08_QUERIES, args.runs, args.query_reps, plan_dir)
            lab.psql("ALTER SYSTEM SET work_mem = '4MB'; SELECT pg_reload_conf();")
            lab.psql(S08_INDEX_DDL)
            meta["s08_index_sizes"] = lab.psql(
                "SELECT string_agg(indexrelid::regclass || '=' || pg_size_pretty(pg_relation_size(indexrelid)), ', ') "
                "FROM pg_index WHERE indexrelid::regclass::text IN ('idx_orders_amount_date','idx_orders_region_amount_id');")
            rows += measure_condition(lab, "S08", "s08_after_v2_indexes_workmem_4MB", S08_QUERIES,
                                      args.runs, args.query_reps, plan_dir)
        finally:
            lab.psql(S08_INDEX_DROP)
            lab.psql_file(SCENARIO_ROOT / "s08_sorting_temp_files" / "restore.sql")

    summary = summarize(rows)
    write_csv(rows, processed / f"exp1_query_level_{stamp}_per_run.csv")
    write_csv(summary, processed / f"exp1_query_level_{stamp}_summary.csv")
    (processed / f"exp1_query_level_{stamp}_summary.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "per_run": rows}, indent=2), encoding="utf-8")
    print(f"\nPlans:   {plan_dir}\nSummary: {processed / f'exp1_query_level_{stamp}_summary.csv'}")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

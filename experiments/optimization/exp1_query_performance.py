"""Optimization Experiment 1 (P1): query performance for S01 (missing index) and S08 (sort spills).

What it does
------------
S01 - missing composite index on orders(order_status, order_date)
  1. Puts the database in the S01 state (database/scenarios/s01_missing_index/setup.sql).
  2. Captures BEFORE execution plans for the S01 queries (EXPLAIN ANALYZE, BUFFERS, JSON).
  3. Runs the standard benchmark (run_benchmark.py, custom_orders workload, >=3 runs).
  4. Applies the fix: CREATE INDEX idx_orders_status_date ON orders (order_status, order_date DESC).
  5. Captures AFTER plans and repeats the identical benchmark.
  6. Calls compare_before_after.py, then restores the clean baseline (unless --keep-optimization).

S08 - large sorts spilling to temporary files
  Query-level benchmark of the two S08 probe queries under several states. Every state is set
  per session (SET work_mem), so no server-wide setting is left changed:
    before_256kB        work_mem = 256kB (the S08 scenario condition)
    baseline_4MB        work_mem = 4MB   (repository default, reference point)
    after_work_mem      work_mem = --s08-after-work-mem (default 128MB): configuration fix
    after_index_4MB     work_mem = 4MB + index on orders(total_amount DESC, order_date DESC): query/index fix
  States are interleaved inside each run so drift (cache, autovacuum) affects them equally.
  Each query: 1 unmeasured warm-up + --s08-reps measured executions per state per run.

Outputs
-------
  results/raw/exp1_<stamp>/                        every captured plan + stats snapshots
  results/processed/exp1_s01_{before,after}_*      benchmark summaries (written by run_benchmark.py)
  results/processed/exp1_s08_<stamp>_summary.{csv,json}
  results/processed/exp1_s01_plans_<stamp>.csv
  results/comparison/exp1_s01.{md,csv,json}        from compare_before_after.py
  results/comparison/exp1_query_performance_<stamp>.md   one combined write-up table set
  tools/pgMustard/exported_plans/EXP1_*.json       plans ready to paste into pgMustard

Usage (from the repository root, container running):
  python experiments/optimization/exp1_query_performance.py
  python experiments/optimization/exp1_query_performance.py --part s01
  python experiments/optimization/exp1_query_performance.py --part s08 --s08-after-work-mem 64MB
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = REPO_ROOT / "database" / "scenarios"
PGMUSTARD_DIR = REPO_ROOT / "tools" / "pgMustard" / "exported_plans"

S01_INDEX_DDL = "CREATE INDEX IF NOT EXISTS idx_orders_status_date ON orders (order_status, order_date DESC)"
S08_INDEX_NAME = "idx_orders_amount_date_desc"
S08_INDEX_DDL = f"CREATE INDEX IF NOT EXISTS {S08_INDEX_NAME} ON orders (total_amount DESC, order_date DESC)"

S01_QUERIES: dict[str, str] = {
    "q1_returned_recent_top100": (
        "SELECT order_id, customer_id, order_date, total_amount, shipping_region "
        "FROM orders WHERE order_status = 'RETURNED' "
        "AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00' "
        "ORDER BY order_date DESC LIMIT 100"
    ),
    "q2_cancelled_priority_agg": (
        "SELECT COUNT(*), SUM(total_amount) FROM orders "
        "WHERE order_status = 'CANCELLED' AND priority_flag = TRUE"
    ),
    "q3_pending_june2024": (
        "SELECT order_id, customer_id, total_amount FROM orders "
        "WHERE order_status = 'PENDING' "
        "AND order_date BETWEEN TIMESTAMPTZ '2024-06-01 00:00:00+00' AND TIMESTAMPTZ '2024-07-01 00:00:00+00'"
    ),
    "oltp_stmt2_returned_top25": (
        "SELECT order_id, customer_id, total_amount FROM orders "
        "WHERE order_status = 'RETURNED' "
        "AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00' "
        "ORDER BY order_date DESC LIMIT 25"
    ),
}

S08_QUERIES: dict[str, str] = {
    "sort_offset": (
        "SELECT order_id, customer_id, order_status, total_amount, notes "
        "FROM orders ORDER BY total_amount DESC, order_date DESC, notes LIMIT 500 OFFSET 100000"
    ),
    "window_rank": (
        "SELECT customer_id, order_id, total_amount, "
        "ROW_NUMBER() OVER (PARTITION BY shipping_region ORDER BY total_amount DESC, order_id) AS region_rank "
        "FROM orders WHERE order_date >= TIMESTAMPTZ '2024-06-01 00:00:00+00' "
        "ORDER BY region_rank LIMIT 200"
    ),
}


# --------------------------------------------------------------------------- psql helpers

class Pg:
    def __init__(self, container: str, user: str, db: str) -> None:
        self.container, self.user, self.db = container, user, db

    def run(self, sql: str) -> str:
        proc = subprocess.run(
            ["docker", "exec", "-i", self.container, "psql", "-X", "-q", "-At",
             "-v", "ON_ERROR_STOP=1", "-U", self.user, "-d", self.db],
            input=sql, capture_output=True, text=True, check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"psql failed ({proc.returncode}):\n{proc.stderr}\nSQL:\n{sql[:500]}")
        return proc.stdout.strip()

    def json_rows(self, sql: str) -> Any:
        out = self.run(f"SELECT COALESCE(json_agg(t), '[]'::json) FROM ({sql}) AS t;")
        return json.loads(out or "[]")

    def explain(self, sql: str, work_mem: str | None = None) -> dict[str, Any]:
        prefix = f"SET work_mem = '{work_mem}';\n" if work_mem else ""
        out = self.run(f"{prefix}EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql};")
        return json.loads(out)[0]


def summarize_plan(plan_json: dict[str, Any]) -> dict[str, Any]:
    """Flatten the facts we compare: time, node types, sort methods, indexes, buffers, temp I/O."""
    nodes: list[str] = []
    sorts: list[str] = []
    indexes: list[str] = []
    rows_removed = 0

    def walk(n: dict[str, Any]) -> None:
        nonlocal rows_removed
        nodes.append(n.get("Node Type", ""))
        if "Sort Method" in n:
            sorts.append(f"{n['Sort Method']} ({n.get('Sort Space Type', '?')} {n.get('Sort Space Used', '?')}kB)")
        elif n.get("Node Type") == "Incremental Sort":
            groups = n.get("Full-sort Groups", {})
            used = ",".join(groups.get("Sort Methods Used", [])) or "?"
            sorts.append(f"incremental sort on presorted keys ({used})")
        if "Index Name" in n:
            indexes.append(n["Index Name"])
        rows_removed += int(n.get("Rows Removed by Filter", 0) or 0)
        for child in n.get("Plans", []) or []:
            walk(child)

    root = plan_json["Plan"]
    walk(root)
    return {
        "execution_ms": float(plan_json.get("Execution Time", 0.0)),
        "planning_ms": float(plan_json.get("Planning Time", 0.0)),
        "node_types": " > ".join(nodes),
        "scan_type": next((t for t in nodes if "Scan" in t), ""),
        "sort_methods": "; ".join(sorts),
        "indexes_used": ", ".join(sorted(set(indexes))),
        "rows_removed_by_filter": rows_removed,
        "shared_hit_blocks": int(root.get("Shared Hit Blocks", 0)),
        "shared_read_blocks": int(root.get("Shared Read Blocks", 0)),
        "temp_written_blocks": int(root.get("Temp Written Blocks", 0)),
    }


def db_stats(pg: Pg) -> dict[str, Any]:
    rows = pg.json_rows(
        "SELECT xact_commit, blks_read, blks_hit, temp_files, temp_bytes "
        "FROM pg_stat_database WHERE datname = current_database()"
    )
    return rows[0] if rows else {}


def orders_indexes(pg: Pg) -> list[dict[str, Any]]:
    return pg.json_rows(
        "SELECT indexrelname AS index_name, pg_relation_size(indexrelid) AS bytes, idx_scan "
        "FROM pg_stat_user_indexes WHERE relname = 'orders' ORDER BY indexrelname"
    )


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")


def stats_of(values: list[float]) -> dict[str, float]:
    return {
        "mean": round(statistics.fmean(values), 3),
        "median": round(statistics.median(values), 3),
        "stdev": round(statistics.stdev(values), 3) if len(values) > 1 else 0.0,
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


# --------------------------------------------------------------------------- S01

def measure_plans(pg: Pg, queries: dict[str, str], reps: int, raw_dir: Path, tag: str,
                  work_mem: str | None = None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for qid, sql in queries.items():
        pg.explain(sql, work_mem)  # warm-up, not measured
        plans = [pg.explain(sql, work_mem) for _ in range(reps)]
        write_json(raw_dir / f"{tag}_{qid}.json", plans[-1])
        summaries = [summarize_plan(p) for p in plans]
        out[qid] = {"exec_ms": [s["execution_ms"] for s in summaries], "last": summaries[-1], "plan": plans[-1]}
    return out


def newest_summary(label: str) -> Path:
    candidates = sorted((REPO_ROOT / "results" / "processed").glob(f"{label}_*_summary.json"))
    if not candidates:
        raise FileNotFoundError(f"No processed summary found for label {label}")
    return candidates[-1]


def run_benchmark(label: str, args: argparse.Namespace) -> Path:
    cmd = [
        sys.executable, str(REPO_ROOT / "workload" / "benchmark_scripts" / "run_benchmark.py"),
        "--label", label, "--workload", "custom_orders", "--runs", str(args.runs),
        "--warmup-seconds", str(args.warmup_seconds),
    ]
    if args.duration:
        cmd += ["--duration", str(args.duration)]
    print(f"\n>>> {' '.join(cmd[1:])}")
    subprocess.run(cmd, check=True)
    return newest_summary(label)


def part_s01(pg: Pg, args: argparse.Namespace, raw_dir: Path, stamp: str) -> dict[str, Any]:
    print("\n================ S01: missing index ================")
    pg.run((SCENARIOS / "s01_missing_index" / "setup.sql").read_text(encoding="utf-8"))
    pg.run("DROP INDEX IF EXISTS idx_orders_status_date; ANALYZE orders;")
    state: dict[str, Any] = {"indexes_before": orders_indexes(pg), "stats_before": db_stats(pg)}

    print("[S01] Capturing BEFORE plans...")
    before_plans = measure_plans(pg, S01_QUERIES, args.plan_reps, raw_dir, "s01_before")
    before_summary = run_benchmark("exp1_s01_before", args)

    print("[S01] Applying optimization: composite index on (order_status, order_date DESC)...")
    t0 = time.perf_counter()
    pg.run(f"{S01_INDEX_DDL}; ANALYZE orders;")
    state["index_build_seconds"] = round(time.perf_counter() - t0, 3)
    state["indexes_after"] = orders_indexes(pg)

    print("[S01] Capturing AFTER plans...")
    after_plans = measure_plans(pg, S01_QUERIES, args.plan_reps, raw_dir, "s01_after")
    after_summary = run_benchmark("exp1_s01_after", args)
    state["stats_after"] = db_stats(pg)

    subprocess.run(
        [sys.executable, str(REPO_ROOT / "results" / "comparison" / "compare_before_after.py"),
         "--before", str(before_summary), "--after", str(after_summary), "--out-prefix", "exp1_s01"],
        check=True,
    )

    for tag, plans in (("before", before_plans), ("after", after_plans)):
        write_json(PGMUSTARD_DIR / f"EXP1_S01_{tag}_q1_returned_recent_top100.json",
                   [plans["q1_returned_recent_top100"]["plan"]])

    if args.keep_optimization:
        print("[S01] --keep-optimization set: index left in place.")
    else:
        pg.run((SCENARIOS / "s01_missing_index" / "restore.sql").read_text(encoding="utf-8"))
        print("[S01] Restored clean baseline (index dropped).")

    plan_rows = []
    for qid in S01_QUERIES:
        b, a = before_plans[qid], after_plans[qid]
        bs, as_ = stats_of(b["exec_ms"]), stats_of(a["exec_ms"])
        plan_rows.append({
            "query_id": qid,
            "before_mean_ms": bs["mean"], "before_stdev_ms": bs["stdev"],
            "after_mean_ms": as_["mean"], "after_stdev_ms": as_["stdev"],
            "speedup_x": round(bs["mean"] / as_["mean"], 1) if as_["mean"] else None,
            "before_scan": b["last"]["scan_type"], "after_scan": a["last"]["scan_type"],
            "after_index": a["last"]["indexes_used"],
            "before_rows_removed": b["last"]["rows_removed_by_filter"],
            "before_shared_blocks": b["last"]["shared_hit_blocks"] + b["last"]["shared_read_blocks"],
            "after_shared_blocks": a["last"]["shared_hit_blocks"] + a["last"]["shared_read_blocks"],
        })
    plan_csv = REPO_ROOT / "results" / "processed" / f"exp1_s01_plans_{stamp}.csv"
    with plan_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(plan_rows[0].keys()))
        w.writeheader()
        w.writerows(plan_rows)
    write_json(raw_dir / "s01_state.json", state)

    return {
        "before_summary": json.loads(before_summary.read_text(encoding="utf-8")),
        "after_summary": json.loads(after_summary.read_text(encoding="utf-8")),
        "before_summary_path": str(before_summary.relative_to(REPO_ROOT)),
        "after_summary_path": str(after_summary.relative_to(REPO_ROOT)),
        "plan_rows": plan_rows,
        "plan_reps": args.plan_reps,
        "state": state,
    }


# --------------------------------------------------------------------------- S08

def part_s08(pg: Pg, args: argparse.Namespace, raw_dir: Path, stamp: str) -> dict[str, Any]:
    print("\n================ S08: sorts spilling to temp files ================")
    states = [
        {"name": "before_256kB", "work_mem": "256kB", "index": False},
        {"name": "baseline_4MB", "work_mem": "4MB", "index": False},
        {"name": "after_work_mem", "work_mem": args.s08_after_work_mem, "index": False},
        {"name": "after_index_4MB", "work_mem": "4MB", "index": True},
    ]
    pg.run(f"DROP INDEX IF EXISTS {S08_INDEX_NAME}; ANALYZE orders;")

    # samples[state][query] -> list of per-run mean exec ms; details keep every plan summary
    samples: dict[str, dict[str, list[float]]] = {s["name"]: {q: [] for q in S08_QUERIES} for s in states}
    details: dict[str, dict[str, list[dict[str, Any]]]] = {s["name"]: {q: [] for q in S08_QUERIES} for s in states}
    stat_deltas: dict[str, list[dict[str, int]]] = {s["name"]: [] for s in states}

    for run in range(1, args.runs + 1):
        for st in states:
            print(f"[S08] run {run}/{args.runs} state={st['name']} (work_mem={st['work_mem']}, index={st['index']})")
            if st["index"]:
                pg.run(f"{S08_INDEX_DDL}; ANALYZE orders;")
            s0 = db_stats(pg)
            res = measure_plans(pg, S08_QUERIES, args.s08_reps, raw_dir, f"s08_run{run}_{st['name']}", st["work_mem"])
            s1 = db_stats(pg)
            stat_deltas[st["name"]].append({
                k: int(s1.get(k, 0)) - int(s0.get(k, 0)) for k in ("temp_files", "temp_bytes", "blks_read", "blks_hit")
            })
            for qid, r in res.items():
                samples[st["name"]][qid].append(statistics.fmean(r["exec_ms"]))
                details[st["name"]][qid].append(r["last"])
                if run == args.runs:
                    write_json(PGMUSTARD_DIR / f"EXP1_S08_{st['name']}_{qid}.json", [r["plan"]])
            if st["index"]:
                pg.run(f"DROP INDEX IF EXISTS {S08_INDEX_NAME}; ANALYZE orders;")

    rows = []
    for st in states:
        for qid in S08_QUERIES:
            s = stats_of(samples[st["name"]][qid])
            last = details[st["name"]][qid][-1]
            before_mean = statistics.fmean(samples["before_256kB"][qid])
            rows.append({
                "state": st["name"], "work_mem": st["work_mem"], "extra_index": S08_INDEX_NAME if st["index"] else "",
                "query_id": qid, "runs": args.runs, "reps_per_run": args.s08_reps,
                "mean_ms": s["mean"], "stdev_ms": s["stdev"], "min_run_ms": s["min"], "max_run_ms": s["max"],
                "speedup_vs_before_x": round(before_mean / s["mean"], 2) if s["mean"] else None,
                "temp_written_blocks": last["temp_written_blocks"],
                "temp_written_mb": round(last["temp_written_blocks"] * 8 / 1024, 1),
                "sort_methods": last["sort_methods"],
                "node_types": last["node_types"],
                "indexes_used": last["indexes_used"],
                "shared_read_blocks": last["shared_read_blocks"],
            })

    csv_path = REPO_ROOT / "results" / "processed" / f"exp1_s08_{stamp}_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    payload = {"label": "exp1_s08", "timestamp_utc": stamp, "states": states, "rows": rows,
               "per_run_mean_ms": samples, "pg_stat_database_deltas": stat_deltas}
    write_json(REPO_ROOT / "results" / "processed" / f"exp1_s08_{stamp}_summary.json", payload)
    print(f"[S08] Saved {csv_path.relative_to(REPO_ROOT)}")
    return payload


# --------------------------------------------------------------------------- report

def write_report(stamp: str, s01: dict[str, Any] | None, s08: dict[str, Any] | None) -> Path:
    L = [f"# Optimization Experiment 1 - Query Performance (run {stamp})", ""]
    if s01:
        b, a = s01["before_summary"]["aggregate_metrics"], s01["after_summary"]["aggregate_metrics"]
        p = s01["before_summary"]["parameters"]
        L += [
            "## S01 - Missing composite index on `orders(order_status, order_date)`", "",
            f"Fix: `{S01_INDEX_DDL}` (build time {s01['state']['index_build_seconds']} s). "
            f"Workload: custom_orders pgbench, {p['clients']} clients, {p['threads']} threads, "
            f"{p['duration_seconds']} s x {s01['before_summary']['runs_completed']} runs, "
            f"{p.get('warmup_seconds', 0)} s unmeasured warm-up.", "",
            "| Metric (mean of runs) | Before | After | Change |", "|---|---:|---:|---:|",
        ]
        for name, key in [("TPS", "tps_mean"), ("TPS std dev", "tps_stddev"),
                          ("Avg latency (ms)", "latency_avg_ms_mean"), ("p95 latency (ms)", "latency_p95_ms_mean"),
                          ("Shared blocks hit", "blks_hit_mean")]:
            bv, av = float(b[key]), float(a[key])
            ch = f"{(av - bv) / bv * 100:+.1f}%" if bv else "n/a"
            L.append(f"| {name} | {bv:,.2f} | {av:,.2f} | {ch} |")
        L += ["", f"Query-level (EXPLAIN ANALYZE, 1 warm-up + {s01['plan_reps']} measured executions per query):", "",
              "| Query | Before ms | After ms | Speed-up | Before scan | After scan / index |",
              "|---|---:|---:|---:|---|---|"]
        for r in s01["plan_rows"]:
            L.append(f"| `{r['query_id']}` | {r['before_mean_ms']:.2f} | {r['after_mean_ms']:.2f} | "
                     f"{r['speedup_x']}x | {r['before_scan']} | {r['after_scan']} `{r['after_index']}` |")
        L += ["", f"Summaries: `{s01['before_summary_path']}`, `{s01['after_summary_path']}`; "
              "full delta table in `results/comparison/exp1_s01.md`.", ""]
    if s08:
        L += ["## S08 - Large sorts spilling to temporary files", "",
              "Per-session `SET work_mem`; states interleaved inside each run. "
              "Mean = mean over runs of the per-run mean execution time.", "",
              "| Query | State | work_mem | Mean ms (sd) | Speed-up vs 256kB | Temp written MB | Sort method(s) |",
              "|---|---|---|---:|---:|---:|---|"]
        for r in sorted(s08["rows"], key=lambda x: (x["query_id"], x["state"])):
            L.append(f"| `{r['query_id']}` | {r['state']} | {r['work_mem']} | {r['mean_ms']:.1f} ({r['stdev_ms']:.1f}) | "
                     f"{r['speedup_vs_before_x']}x | {r['temp_written_mb']} | {r['sort_methods']} |")
        L.append("")
    out = REPO_ROOT / "results" / "comparison" / f"exp1_query_performance_{stamp}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    ap = argparse.ArgumentParser(description="Optimization Experiment 1: S01 + S08 before/after.")
    ap.add_argument("--part", choices=["all", "s01", "s08"], default="all")
    ap.add_argument("--runs", type=int, default=int(os.getenv("BENCHMARK_RUNS", "3")))
    ap.add_argument("--duration", type=int, default=None, help="pgbench seconds per run (default: .env)")
    ap.add_argument("--warmup-seconds", type=int, default=15)
    ap.add_argument("--plan-reps", type=int, default=5, help="S01 measured EXPLAIN executions per query")
    ap.add_argument("--s08-reps", type=int, default=5, help="S08 measured executions per query per state per run")
    ap.add_argument("--s08-after-work-mem", default="128MB")
    ap.add_argument("--keep-optimization", action="store_true", help="Leave the S01 index in place afterwards")
    args = ap.parse_args()
    if args.runs < 3:
        print("Warning: methodology requires >= 3 runs.")

    pg = Pg(os.getenv("POSTGRES_CONTAINER", "tuning_lab_pg17"),
            os.getenv("POSTGRES_USER", "projectuser"), os.getenv("POSTGRES_DB", "tuning_lab"))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_dir = REPO_ROOT / "results" / "raw" / f"exp1_{stamp}"
    raw_dir.mkdir(parents=True, exist_ok=True)
    write_json(raw_dir / "settings.json", pg.json_rows(
        "SELECT name, setting, unit FROM pg_settings WHERE name IN "
        "('work_mem','shared_buffers','effective_cache_size','random_page_cost','max_parallel_workers_per_gather',"
        "'jit','server_version') ORDER BY name"))

    s01 = part_s01(pg, args, raw_dir, stamp) if args.part in ("all", "s01") else None
    s08 = part_s08(pg, args, raw_dir, stamp) if args.part in ("all", "s08") else None
    report = write_report(stamp, s01, s08)
    print(f"\nDone. Combined write-up tables: {report.relative_to(REPO_ROOT)}")
    print(f"Raw plans and snapshots:        {raw_dir.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

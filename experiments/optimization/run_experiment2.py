"""Optimization Experiment 2: duplicate indexes (S02), unused indexes (S03), table bloat (S04).

Each scenario's cost is measured where it actually occurs:
  S02/S03  extra indexes cost writes and storage, not reads. Measured with a
           20,000-row INSERT into orders inside a rolled-back transaction
           (EXPLAIN ANALYZE, BUFFERS, WAL), plus index sizes, with the extra
           indexes present ("before") and removed by the scenario's restore.sql ("after").
  S04      bloat costs scans. Measured with the scenario's sequential-scan probe
           (EXPLAIN ANALYZE, BUFFERS), plus table size and dead tuples, on the bloated
           table ("before") and after VACUUM FULL via restore.sql ("after").

Protocol per scenario: 3 runs; each run applies setup.sql, measures 1 warm-up + 5
executions, applies restore.sql, measures 1 warm-up + 5 executions, so "before" and
"after" alternate within every run. Rolled-back inserts leave dead tuples, so the table
is VACUUMed after every insert to keep successive measurements independent.

Run from the repository root with the lab container running:
    python experiments/optimization/run_experiment2.py [--runs 3] [--reps 5]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCEN = ROOT / "database" / "scenarios"

INSERT_SQL = (
    "INSERT INTO orders (customer_id, order_status, order_date, total_amount, shipping_region, "
    "payment_method, priority_flag, notes) "
    "SELECT 1 + (g % 20000), 'PROCESSING', TIMESTAMPTZ '2026-01-01 00:00:00+00' + g * INTERVAL '1 second', "
    "10 + (g % 900), (ARRAY['NORTH','SOUTH','EAST','WEST'])[1 + g % 4], "
    "(ARRAY['CARD','PAYPAL','BANK_TRANSFER'])[1 + g % 3], (g % 13 = 0), 'experiment 2 write probe' "
    "FROM generate_series(1, 20000) AS g"
)
SCAN_SQL = "SELECT COUNT(*), SUM(total_amount) FROM orders WHERE shipping_region = 'NORTH'"
READ_SQL = "SELECT order_id, total_amount FROM orders WHERE customer_id = 12345"

SCENARIOS = {
    "S02": ("s02_duplicate_indexes", "write"),
    "S03": ("s03_unused_indexes", "write"),
    "S04": ("s04_table_bloat", "scan"),
}


class Lab:
    def __init__(self, container: str, user: str, db: str):
        self.base = ["docker", "exec", "-i", container, "psql", "-q", "-U", user, "-d", db,
                     "-v", "ON_ERROR_STOP=1", "-At"]

    def run(self, sql: str) -> str:
        p = subprocess.run(self.base, input=sql, capture_output=True, text=True, encoding="utf-8")
        if p.returncode != 0:
            raise RuntimeError(p.stderr.strip() or p.stdout.strip())
        return p.stdout.strip()

    def script(self, path: Path) -> None:
        self.run(path.read_text(encoding="utf-8"))

    def explain(self, sql: str, rollback: bool) -> dict:
        opts = "ANALYZE, BUFFERS, WAL, FORMAT JSON" if rollback else "ANALYZE, BUFFERS, FORMAT JSON"
        body = f"EXPLAIN ({opts}) {sql};"
        out = self.run(f"BEGIN;\n{body}\nROLLBACK;" if rollback else body)
        return json.loads(out[out.index("["):])[0]


def plan_metrics(plan: dict) -> dict:
    top = plan["Plan"]
    nodes, stack = [], [top]
    while stack:
        n = stack.pop()
        nodes.append(n)
        stack.extend(n.get("Plans", []))
    return {
        "exec_ms": plan["Execution Time"],
        "shared_hit": top.get("Shared Hit Blocks", 0),
        "shared_read": top.get("Shared Read Blocks", 0),
        "shared_dirtied": top.get("Shared Dirtied Blocks", 0),
        "wal_bytes": top.get("WAL Bytes", 0),
        "wal_records": top.get("WAL Records", 0),
        "node_types": sorted({n["Node Type"] for n in nodes}),
        "index_names": sorted({n["Index Name"] for n in nodes if "Index Name" in n}),
    }


def state(lab: Lab) -> dict:
    out = lab.run(
        "SELECT json_build_object("
        "'orders_heap_bytes', pg_relation_size('orders'),"
        "'orders_index_bytes', pg_indexes_size('orders'),"
        "'customers_index_bytes', pg_indexes_size('customers'),"
        "'orders_indexes', (SELECT count(*) FROM pg_index WHERE indrelid = 'orders'::regclass),"
        "'dead_tuple_percent', (SELECT dead_tuple_percent FROM pgstattuple('orders')),"
        "'dead_tuple_count', (SELECT dead_tuple_count FROM pgstattuple('orders')),"
        "'autovacuum_enabled', (SELECT coalesce(array_to_string(reloptions, ','), 'default') "
        "                       FROM pg_class WHERE relname = 'orders'));"
    )
    return json.loads(out)


def measure(lab: Lab, kind: str, reps: int) -> list[dict]:
    rows = []
    for i in range(reps + 1):  # first execution is an unrecorded warm-up
        if kind == "write":
            m = plan_metrics(lab.explain(INSERT_SQL, rollback=True))
            lab.run("VACUUM orders;")
        else:
            m = plan_metrics(lab.explain(SCAN_SQL, rollback=False))
        if i:
            rows.append(m)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--scenarios", default="S02,S03,S04")
    args = ap.parse_args()

    lab = Lab(os.getenv("POSTGRES_CONTAINER", "tuning_lab_pg17"),
              os.getenv("POSTGRES_USER", "projectuser"), os.getenv("POSTGRES_DB", "tuning_lab"))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_dir = ROOT / "results" / "raw" / f"exp2_{stamp}"
    raw_dir.mkdir(parents=True, exist_ok=True)

    meta = {"stamp": stamp, "runs": args.runs, "reps": args.reps,
            "server_version": lab.run("SHOW server_version;"),
            "work_mem": lab.run("SHOW work_mem;"),
            "initial_orders_indexes": lab.run(
                "SELECT string_agg(indexrelid::regclass::text, ', ') FROM pg_index "
                "WHERE indrelid = 'orders'::regclass;"),
            "insert_sql": INSERT_SQL, "scan_sql": SCAN_SQL, "read_check_sql": READ_SQL,
            "states": {}, "read_plans": {}}
    per_run = []
    for sid in args.scenarios.split(","):
        folder, kind = SCENARIOS[sid]
        for run in range(1, args.runs + 1):
            for cond, script in (("before", "setup.sql"), ("after", "restore.sql")):
                lab.script(SCEN / folder / script)
                if kind == "write":
                    lab.run("VACUUM ANALYZE orders;")
                st = state(lab)
                meta["states"][f"{sid}_run{run}_{cond}"] = st
                if kind == "write" and run == 1:
                    meta["read_plans"][f"{sid}_{cond}"] = plan_metrics(lab.explain(READ_SQL, rollback=False))
                samples = measure(lab, kind, args.reps)
                per_run.append({
                    "scenario": sid, "condition": cond, "run": run, "kind": kind,
                    "mean_exec_ms": statistics.mean(s["exec_ms"] for s in samples),
                    "samples_ms": [round(s["exec_ms"], 3) for s in samples],
                    "mean_shared_hit": statistics.mean(s["shared_hit"] for s in samples),
                    "mean_shared_read": statistics.mean(s["shared_read"] for s in samples),
                    "mean_shared_dirtied": statistics.mean(s["shared_dirtied"] for s in samples),
                    "mean_wal_bytes": statistics.mean(s["wal_bytes"] for s in samples),
                    "mean_wal_records": statistics.mean(s["wal_records"] for s in samples),
                    "orders_index_bytes": st["orders_index_bytes"],
                    "customers_index_bytes": st["customers_index_bytes"],
                    "orders_heap_bytes": st["orders_heap_bytes"],
                    "dead_tuple_percent": st["dead_tuple_percent"],
                    "node_types": "; ".join(samples[0]["node_types"]),
                })
                r = per_run[-1]
                print(f"[{sid} run {run} {cond:6s}] {r['mean_exec_ms']:8.2f} ms  "
                      f"wal={r['mean_wal_bytes']/1e6:6.2f} MB  idx={r['orders_index_bytes']/1e6:6.1f} MB  "
                      f"heap={r['orders_heap_bytes']/1e6:6.1f} MB  dead={r['dead_tuple_percent']}%", flush=True)

    # make sure the lab is left clean
    for folder, _ in SCENARIOS.values():
        lab.script(SCEN / folder / "restore.sql")
    meta["final_orders_indexes"] = lab.run(
        "SELECT string_agg(indexrelid::regclass::text, ', ') FROM pg_index WHERE indrelid = 'orders'::regclass;")

    summary = []
    for sid in args.scenarios.split(","):
        for cond in ("before", "after"):
            rs = [r for r in per_run if r["scenario"] == sid and r["condition"] == cond]
            means = [r["mean_exec_ms"] for r in rs]
            summary.append({
                "scenario": sid, "condition": cond, "runs": len(rs),
                "mean_of_run_means_ms": round(statistics.mean(means), 3),
                "stddev_across_runs_ms": round(statistics.stdev(means), 3) if len(means) > 1 else 0.0,
                "mean_wal_bytes": round(statistics.mean(r["mean_wal_bytes"] for r in rs)),
                "mean_shared_dirtied": round(statistics.mean(r["mean_shared_dirtied"] for r in rs), 1),
                "mean_shared_hit": round(statistics.mean(r["mean_shared_hit"] for r in rs), 1),
                "mean_shared_read": round(statistics.mean(r["mean_shared_read"] for r in rs), 1),
                "orders_index_bytes": round(statistics.mean(r["orders_index_bytes"] for r in rs)),
                "customers_index_bytes": round(statistics.mean(r["customers_index_bytes"] for r in rs)),
                "orders_heap_bytes": round(statistics.mean(r["orders_heap_bytes"] for r in rs)),
                "dead_tuple_percent": round(statistics.mean(r["dead_tuple_percent"] for r in rs), 2),
            })

    proc = ROOT / "results" / "processed"
    with (proc / f"exp2_{stamp}_per_run.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(per_run[0].keys()))
        w.writeheader()
        w.writerows(per_run)
    with (proc / f"exp2_{stamp}_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    (proc / f"exp2_{stamp}_summary.json").write_text(
        json.dumps({"meta": meta, "summary": summary}, indent=2), encoding="utf-8")
    (raw_dir / "per_run.json").write_text(json.dumps(per_run, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print("final orders indexes:", meta["final_orders_indexes"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

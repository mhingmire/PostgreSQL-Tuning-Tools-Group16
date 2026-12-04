"""Export EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS, FORMAT JSON) plans for scenarios S01, S04, S06, S07, S08.

VERBOSE and SETTINGS are included because pgMustard needs them for some tips
(output columns, non-default planner settings such as work_mem).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]


def run_psql(container: str, user: str, db: str, sql: str) -> str:
    proc = subprocess.run(
        ["docker", "exec", "-i", container, "psql", "-U", user, "-d", db, "-At"],
        input=sql,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def export_plan(container: str, user: str, db: str, sql: str, out_file: Path) -> None:
    explain_sql = f"EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS, FORMAT JSON) {sql};"
    # Warm-up execution (not saved) so every exported plan reflects a warm cache,
    # matching run_benchmark.py / run_experiment1.py methodology.
    run_psql(container, user, db, explain_sql)
    out = run_psql(container, user, db, explain_sql)
    # Validate valid JSON
    parsed = json.loads(out)
    out_file.write_text(json.dumps(parsed, indent=2) + "\n", encoding="utf-8")
    exec_ms = parsed[0].get("Execution Time", 0.0)
    node = parsed[0]["Plan"].get("Node Type", "")
    print(f"Exported {out_file.name}: top={node}, exec_ms={exec_ms:.2f}")


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    container = os.getenv("POSTGRES_CONTAINER", "tuning_lab_pg17")
    db = os.getenv("POSTGRES_DB", "tuning_lab")
    user = os.getenv("POSTGRES_USER", "projectuser")

    out_dir = REPO_ROOT / "tools" / "pgMustard" / "exported_plans"
    out_dir.mkdir(parents=True, exist_ok=True)
    sc_root = REPO_ROOT / "database" / "scenarios"

    # 1. S01 Missing Index (before and after)
    run_psql(container, user, db, (sc_root / "s01_missing_index" / "setup.sql").read_text(encoding="utf-8"))
    s01_sql = (
        "SELECT order_id, customer_id, order_date, total_amount, shipping_region "
        "FROM orders WHERE order_status = 'RETURNED' "
        "AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00' "
        "ORDER BY order_date DESC LIMIT 100"
    )
    export_plan(container, user, db, s01_sql, out_dir / "S01_before_missing_index.json")

    run_psql(
        container,
        user,
        db,
        "CREATE INDEX IF NOT EXISTS idx_orders_status_date ON orders (order_status, order_date DESC); ANALYZE orders;",
    )
    export_plan(container, user, db, s01_sql, out_dir / "S01_after_composite_index.json")
    run_psql(container, user, db, (sc_root / "s01_missing_index" / "restore.sql").read_text(encoding="utf-8"))

    # 2. S04 Table Bloat
    run_psql(container, user, db, (sc_root / "s04_table_bloat" / "setup.sql").read_text(encoding="utf-8"))
    s04_sql = "SELECT COUNT(*), SUM(total_amount) FROM orders WHERE shipping_region = 'NORTH'"
    export_plan(container, user, db, s04_sql, out_dir / "S04_table_bloat_scan.json")
    run_psql(container, user, db, (sc_root / "s04_table_bloat" / "restore.sql").read_text(encoding="utf-8"))

    # 3. S06 Slow Seq Scans (non-SARGable predicates)
    run_psql(container, user, db, (sc_root / "s06_slow_seq_scan" / "setup.sql").read_text(encoding="utf-8"))
    s06_q1 = "SELECT customer_id, full_name, email, segment FROM customers WHERE LOWER(email) = 'customer12345@tuninglab-demo.example'"
    s06_q2 = (
        "SELECT order_id, customer_id, order_date, total_amount FROM orders "
        "WHERE EXTRACT(YEAR FROM order_date) = 2024 AND shipping_region = 'WEST' "
        "ORDER BY total_amount DESC LIMIT 50"
    )
    export_plan(container, user, db, s06_q1, out_dir / "S06_non_sargable_email.json")
    export_plan(container, user, db, s06_q2, out_dir / "S06_non_sargable_year.json")
    run_psql(container, user, db, (sc_root / "s06_slow_seq_scan" / "restore.sql").read_text(encoding="utf-8"))

    # 4. S07 Inefficient Joins
    run_psql(container, user, db, (sc_root / "s07_inefficient_joins" / "setup.sql").read_text(encoding="utf-8"))
    s07_q1 = (
        "SELECT c.customer_id, c.segment, COUNT(o.order_id) AS total_orders, SUM(o.total_amount) AS total_spent "
        "FROM customers c JOIN orders o ON c.customer_id::TEXT = o.customer_id::TEXT "
        "WHERE c.segment = 'VIP' AND o.order_status = 'DELIVERED' "
        "GROUP BY c.customer_id, c.segment ORDER BY total_spent DESC LIMIT 50"
    )
    s07_q2 = (
        "SELECT c.region, o.payment_method, COUNT(*) AS order_cnt, AVG(o.total_amount) AS avg_amount "
        "FROM customers c JOIN orders o ON o.customer_id = c.customer_id "
        "WHERE o.order_date >= TIMESTAMPTZ '2024-01-01 00:00:00+00' "
        "GROUP BY c.region, o.payment_method ORDER BY order_cnt DESC"
    )
    export_plan(container, user, db, s07_q1, out_dir / "S07_typecast_join.json")
    export_plan(container, user, db, s07_q2, out_dir / "S07_low_workmem_hash_join.json")
    run_psql(container, user, db, (sc_root / "s07_inefficient_joins" / "restore.sql").read_text(encoding="utf-8"))

    # 5. S08 Sorting & Temp Files (before and after work_mem=32MB)
    run_psql(container, user, db, (sc_root / "s08_sorting_temp_files" / "setup.sql").read_text(encoding="utf-8"))
    s08_q1 = (
        "SELECT order_id, customer_id, order_status, total_amount, notes "
        "FROM orders ORDER BY total_amount DESC, order_date DESC, notes LIMIT 500 OFFSET 100000"
    )
    s08_q2 = (
        "SELECT customer_id, order_id, total_amount, "
        "ROW_NUMBER() OVER (PARTITION BY shipping_region ORDER BY total_amount DESC, order_id) AS region_rank "
        "FROM orders WHERE order_date >= TIMESTAMPTZ '2024-06-01 00:00:00+00' "
        "ORDER BY region_rank LIMIT 200"
    )
    export_plan(container, user, db, s08_q1, out_dir / "S08_before_disk_sort.json")
    export_plan(container, user, db, s08_q2, out_dir / "S08_before_window_sort.json")

    run_psql(container, user, db, "ALTER SYSTEM SET work_mem = '32MB'; SELECT pg_reload_conf();")
    export_plan(container, user, db, s08_q1, out_dir / "S08_after_workmem_sort.json")
    export_plan(container, user, db, s08_q2, out_dir / "S08_after_workmem_window.json")
    run_psql(container, user, db, (sc_root / "s08_sorting_temp_files" / "restore.sql").read_text(encoding="utf-8"))

    print("All scenario EXPLAIN JSON plans exported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

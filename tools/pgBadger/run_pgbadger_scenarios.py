"""Run controlled scenarios (S01-S08) and generate per-scenario pgBadger reports.

Each scenario runs setup.sql, then its probe.sql (and optionally pgbench) inside a
recorded UTC window, then restore.sql. pgBadger (via WSL) is pointed at that window.
Use --scenarios s02,s03 to run a subset; windows are merged into scenario_windows.json.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]

SCENARIOS = [
    {
        "id": "s01",
        "folder": "s01_missing_index",
        "probe_repeats": 5,
        "pgbench_seconds": 10,
        "pgbench_mode": "custom_orders",
    },
    {
        "id": "s02",
        "folder": "s02_duplicate_indexes",
        "probe_repeats": 5,
        "pgbench_seconds": 10,
        "pgbench_mode": "custom_orders",
    },
    {
        "id": "s03",
        "folder": "s03_unused_indexes",
        "probe_repeats": 5,
        "pgbench_seconds": 10,
        "pgbench_mode": "custom_orders",
    },
    {
        "id": "s04",
        "folder": "s04_table_bloat",
        "probe_repeats": 5,
        "pgbench_seconds": 0,
        "pgbench_mode": "",
    },
    {
        "id": "s05",
        "folder": "s05_poor_config",
        "probe_repeats": 5,
        "pgbench_seconds": 25,
        "pgbench_mode": "pgbench_tpcb",
    },
    {
        "id": "s06",
        "folder": "s06_slow_seq_scan",
        "probe_repeats": 6,
        "pgbench_seconds": 0,
        "pgbench_mode": "",
    },
    {
        "id": "s07",
        "folder": "s07_inefficient_joins",
        "probe_repeats": 5,
        "pgbench_seconds": 0,
        "pgbench_mode": "",
    },
    {
        "id": "s08",
        "folder": "s08_sorting_temp_files",
        "probe_repeats": 5,
        "pgbench_seconds": 0,
        "pgbench_mode": "",
    },
]


def run_psql_file(container: str, user: str, db: str, sql_path: Path) -> str:
    sql_text = sql_path.read_text(encoding="utf-8")
    proc = subprocess.run(
        ["docker", "exec", "-i", container, "psql", "-U", user, "-d", db],
        input=sql_text,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def get_utc_now(container: str, user: str, db: str) -> str:
    proc = subprocess.run(
        [
            "docker",
            "exec",
            container,
            "psql",
            "-U",
            user,
            "-d",
            db,
            "-At",
            "-c",
            "SELECT to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS');",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Run S01/S05/S06/S08 and generate pgBadger reports.")
    parser.add_argument("--reports-only", action="store_true", help="Regenerate HTML/JSON from saved scenario_windows.json")
    parser.add_argument("--scenarios", default="", help="Comma-separated subset, e.g. s02,s03,s04,s07")
    args = parser.parse_args()
    wanted = {x.strip().lower() for x in args.scenarios.split(",") if x.strip()}

    load_dotenv(REPO_ROOT / ".env")
    container = os.getenv("POSTGRES_CONTAINER", "tuning_lab_pg17")
    db = os.getenv("POSTGRES_DB", "tuning_lab")
    user = os.getenv("POSTGRES_USER", "projectuser")

    reports_dir = REPO_ROOT / "reports" / "tool_reports"
    json_dir = REPO_ROOT / "results" / "raw" / "pgbadger_json"
    reports_dir.mkdir(parents=True, exist_ok=True)
    json_dir.mkdir(parents=True, exist_ok=True)
    meta_path = json_dir / "scenario_windows.json"

    windows: list[dict[str, str]] = []
    previous = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else []
    if args.reports_only and meta_path.exists():
        windows = [w for w in previous if not wanted or w["id"] in wanted]
    else:
        for sc in SCENARIOS:
            if wanted and sc["id"] not in wanted:
                continue
            sc_dir = REPO_ROOT / "database" / "scenarios" / sc["folder"]
            print(f"[{sc['id']}] Running setup.sql...")
            run_psql_file(container, user, db, sc_dir / "setup.sql")
            time.sleep(1.5)

            begin_utc = get_utc_now(container, user, db)
            print(f"[{sc['id']}] Window start UTC: {begin_utc}")

            for idx in range(sc["probe_repeats"]):
                run_psql_file(container, user, db, sc_dir / "probe.sql")
                print(f"[{sc['id']}]   probe {idx + 1}/{sc['probe_repeats']} done")

            if sc["pgbench_seconds"] > 0:
                cmd = [
                    "docker",
                    "exec",
                    container,
                    "pgbench",
                    "-c",
                    "6",
                    "-j",
                    "2",
                    "-T",
                    str(sc["pgbench_seconds"]),
                    "-U",
                    user,
                ]
                if sc["pgbench_mode"] == "custom_orders":
                    cmd.extend(["-n", "-f", "/project/workload/pgbench/custom_order_oltp.sql"])
                cmd.append(db)
                subprocess.run(cmd, check=True, capture_output=True, text=True)
                print(f"[{sc['id']}]   pgbench ({sc['pgbench_seconds']}s, {sc['pgbench_mode']}) done")

            time.sleep(1.5)
            end_utc = get_utc_now(container, user, db)
            print(f"[{sc['id']}] Window end UTC: {end_utc}")

            run_psql_file(container, user, db, sc_dir / "restore.sql")
            print(f"[{sc['id']}] Restored clean baseline.")

            windows.append({"id": sc["id"], "begin_utc": begin_utc, "end_utc": end_utc})
            time.sleep(1.0)

        merged = {w["id"]: w for w in previous}
        merged.update({w["id"]: w for w in windows})
        meta_path.write_text(json.dumps(sorted(merged.values(), key=lambda w: w["id"]), indent=2), encoding="utf-8")
        # Pull logs from container
        subprocess.run(["python", str(REPO_ROOT / "tools" / "pgBadger" / "collect_logs.py")], check=True)

    # Logs rotate daily (log_filename = postgresql-%Y-%m-%d.log); pick the file for each window's date.
    wsl_repo = "/mnt/c/Users/Mrida Hingmire/PostgreSQL-Tuning-Tools-Group16"
    prefix = "%t [%p]: [%l-1] user=%u,db=%d,app=%a,client=%h "

    for w in windows:
        sid = w["id"]
        today_log = f"logs/postgresql/postgresql-{w['begin_utc'][:10]}.log"
        print(f"[{sid}] Generating pgBadger HTML + JSON...")
        for out_dir, out_name in [
            ("reports/tool_reports", f"pgbadger_{sid}.html"),
            ("results/raw/pgbadger_json", f"pgbadger_{sid}.json"),
        ]:
            cmd_str = (
                f"cd '{wsl_repo}' && "
                f"pgbadger -p '{prefix}' -b '{w['begin_utc']}' -e '{w['end_utc']}' "
                f"-O '{out_dir}' -o '{out_name}' '{today_log}'"
            )
            subprocess.run(["wsl", "-d", "Ubuntu", "-e", "bash", "-c", cmd_str], check=True)

    print(f"All pgBadger scenario reports generated. Windows saved to {meta_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

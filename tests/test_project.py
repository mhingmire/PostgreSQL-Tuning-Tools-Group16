"""Project test suite: code logic, scenario scripts, report-vs-data consistency, live lab.

Run from the repository root:  python -m pytest -v tests
The live-database tests (class LiveLab) are skipped automatically when the
tuning_lab_pg17 container is not running. They change nothing permanently.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import statistics
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCEN = ROOT / "database" / "scenarios"
PROC = ROOT / "results" / "processed"
TEX = (ROOT / "documentation" / "report" / "latex" / "main.tex").read_text(encoding="utf-8")
SCENARIOS = ["s01_missing_index", "s02_duplicate_indexes", "s03_unused_indexes", "s04_table_bloat",
             "s05_poor_config", "s06_slow_seq_scan", "s07_inefficient_joins", "s08_sorting_temp_files"]


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.path.insert(0, str(ROOT / "workload" / "benchmark_scripts"))
bench = load("run_benchmark", "workload/benchmark_scripts/run_benchmark.py")
exp1 = load("run_experiment1", "experiments/optimization/run_experiment1.py")
exp2 = load("run_experiment2", "experiments/optimization/run_experiment2.py")
overhead = load("measure_overhead", "experiments/overhead/measure_overhead.py")


def rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def pct(before: float, after: float) -> float:
    return 100.0 * (after / before - 1.0)


# ---------------------------------------------------------------------------
# 1. Code logic (no database needed)
# ---------------------------------------------------------------------------
class CodeLogic(unittest.TestCase):
    def test_percentile_interpolates_and_handles_edge_cases(self):
        self.assertEqual(bench.percentile([], 95), 0.0)
        self.assertEqual(bench.percentile([7.0], 95), 7.0)
        self.assertEqual(bench.percentile([1, 2, 3, 4, 5], 50), 3)
        self.assertAlmostEqual(bench.percentile([1, 2, 3, 4, 5], 95), 4.8)

    def test_pgbench_parser_reads_a_real_run(self):
        raw = ROOT / "results/raw/overhead_20261206T183549Z/minimal_obs/pgbench_run1.txt"
        m = bench.parse_pgbench_output(raw.read_text(encoding="utf-8"), [10.0, 20.0, 30.0])
        self.assertAlmostEqual(m["tps"], 100.476521)
        self.assertAlmostEqual(m["latency_avg_ms"], 99.526)
        self.assertEqual(m["logged_tx_samples"], 3)

    def test_pgbench_parser_falls_back_to_logged_latencies(self):
        m = bench.parse_pgbench_output("tps = 50.0", [10.0, 20.0, 30.0])
        self.assertEqual(m["tps"], 50.0)
        self.assertAlmostEqual(m["latency_avg_ms"], 20.0)
        self.assertAlmostEqual(m["latency_p95_ms"], 29.0)

    def test_plan_features_detects_seq_scan_before_and_index_after_s01(self):
        plans = ROOT / "tools/pgMustard/exported_plans"
        before = exp1.plan_features(json.loads((plans / "S01_before_missing_index.json").read_text())[0])
        after = exp1.plan_features(json.loads((plans / "S01_after_composite_index.json").read_text())[0])
        self.assertIn("Seq Scan(orders)", before["scan_nodes"])
        self.assertIn("idx_orders_status_date", after["scan_nodes"])
        self.assertLess(after["execution_ms"], before["execution_ms"])

    def test_exp1_summary_statistics(self):
        base = dict(scenario="S", condition="c", query_id="q", temp_written_blocks=0, pg_temp_files_delta=0,
                    shared_hit=0, shared_read=0, rows_removed_by_filter=0, scan_nodes="", sort_nodes="")
        runs = [dict(base, mean_exec_ms=m, samples_ms=f"{m};{m}") for m in (10.0, 20.0, 30.0)]
        s = exp1.summarize(runs)[0]
        self.assertEqual(s["runs"], 3)
        self.assertEqual(s["mean_of_run_means_ms"], 20.0)
        self.assertEqual(s["stddev_across_runs_ms"], 10.0)
        self.assertEqual(s["n_samples"], 6)

    def test_exp2_plan_metrics_walks_nested_nodes(self):
        plan = {"Execution Time": 5.0, "Plan": {"Node Type": "Aggregate", "WAL Bytes": 100,
                "Plans": [{"Node Type": "Index Scan", "Index Name": "idx_a",
                           "Plans": [{"Node Type": "Bitmap Heap Scan"}]}]}}
        m = exp2.plan_metrics(plan)
        self.assertEqual(m["node_types"], ["Aggregate", "Bitmap Heap Scan", "Index Scan"])
        self.assertEqual(m["index_names"], ["idx_a"])
        self.assertEqual(m["wal_bytes"], 100)

    def test_overhead_rotates_profile_order_each_run(self):
        calls, tps = [], iter(range(1, 10))
        fake = dict(run_psql_exec=lambda *a: None, reset_pg_stats=lambda *a: None,
                    run_pgbench_iteration=lambda **k: calls.append(k["raw_dir"].name)
                    or {"tps": float(next(tps)), "latency_avg_ms": 1.0, "latency_p95_ms": 2.0})
        saved = {k: getattr(overhead, k) for k in fake}
        try:
            for k, v in fake.items():
                setattr(overhead, k, v)
            args = type("A", (), dict(runs=3, clients=1, threads=1, duration=1))()
            out = overhead.run_interleaved(args, "c", "u", "d", Path(self._tmp()))
        finally:
            for k, v in saved.items():
                setattr(overhead, k, v)
        a, b, c = "minimal_obs", "stats_and_slow_logs", "full_pgbadger_logging"
        self.assertEqual(calls, [a, b, c, b, c, a, c, a, b])
        self.assertEqual({r["profile"]: r["runs"] for r in out}, {a: 3, b: 3, c: 3})

    def _tmp(self) -> str:
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        return d


# ---------------------------------------------------------------------------
# 2. Scenario scripts
# ---------------------------------------------------------------------------
class ScenarioScripts(unittest.TestCase):
    def test_every_scenario_has_setup_probe_restore(self):
        for s in SCENARIOS:
            for f in ("setup.sql", "probe.sql", "restore.sql"):
                p = SCEN / s / f
                self.assertTrue(p.is_file() and p.read_text(encoding="utf-8").strip(), f"{s}/{f}")

    def test_restore_drops_every_index_setup_creates(self):
        for s in SCENARIOS:
            setup = (SCEN / s / "setup.sql").read_text(encoding="utf-8")
            restore = (SCEN / s / "restore.sql").read_text(encoding="utf-8")
            for name in re.findall(r"CREATE INDEX(?: IF NOT EXISTS)?\s+(\w+)", setup, re.I):
                self.assertRegex(restore, rf"DROP INDEX(?: IF EXISTS)?\s+{name}\b", f"{s}: {name}")

    def test_restore_resets_every_setting_setup_changes(self):
        for s in SCENARIOS:
            setup = (SCEN / s / "setup.sql").read_text(encoding="utf-8")
            restore = (SCEN / s / "restore.sql").read_text(encoding="utf-8")
            for name in re.findall(r"ALTER SYSTEM SET\s+(\w+)", setup, re.I):
                self.assertRegex(restore, rf"ALTER SYSTEM RESET\s+{name}\b", f"{s}: {name}")
            for name in re.findall(r"ALTER TABLE\s+\w+\s+SET\s*\((\w+)", setup, re.I):
                self.assertRegex(restore, rf"RESET\s*\(\s*{name}", f"{s}: {name}")

    def test_s04_restore_removes_its_data_marker(self):
        # Regression test for the contamination bug: S04 setup appends a marker to notes.
        setup = (SCEN / "s04_table_bloat/setup.sql").read_text(encoding="utf-8")
        restore = (SCEN / "s04_table_bloat/restore.sql").read_text(encoding="utf-8")
        marker = re.search(r"'\s*(\[bloat-pass-\d+\])'", setup).group(1)
        self.assertIn(f"replace(notes, ' {marker}', '')", restore)


# ---------------------------------------------------------------------------
# 3. Report numbers recomputed from the result files
# ---------------------------------------------------------------------------
class ReportMatchesData(unittest.TestCase):
    def test_detection_scores_are_valid_and_match_report(self):
        s = rows(ROOT / "experiments/tool_evaluations/observed_detection_scores.csv")
        cols = {"pgBadger": "pgbadger_proposed", "pgMustard": "pgmustard",
                "dbForge": "dbforge_proposed", "postgresqltuner": "postgresqltuner"}
        self.assertEqual([r["scenario_id"] for r in s], [f"S0{i}" for i in range(1, 9)])
        totals = {}
        for tool, col in cols.items():
            vals = [int(r[col]) for r in s]
            self.assertTrue(all(v in (0, 1, 2) for v in vals), tool)
            totals[tool] = sum(vals)
        self.assertEqual(totals, {"pgBadger": 5, "pgMustard": 7, "dbForge": 4, "postgresqltuner": 4})
        abstract = TEX.split(r"\begin{abstract}", 1)[1].split(r"\end{abstract}", 1)[0]
        for tool, t in totals.items():
            self.assertRegex(abstract, rf"{tool}[^()]{{0,20}}\({t}/16\)")

    def test_baseline_matches_report(self):
        tps = [float(r["tps"]) for r in rows(PROC / "baseline_clean_20261204T053721Z_summary.csv")]
        self.assertEqual(f"{statistics.fmean(tps):.1f}", "100.7")
        self.assertEqual(f"{statistics.stdev(tps):.1f}", "7.6")
        self.assertIn(r"100.7\,$\pm$\,7.6", TEX)

    def test_experiment1_s01_speedups_match_report(self):
        q = rows(PROC / "exp1_query_level_20261204T183535Z_per_run.csv")  # unrounded run means
        get = lambda c: statistics.fmean(float(r["mean_exec_ms"]) for r in q
                                         if r["condition"] == c and r["query_id"] == "S01_Q1_returned_recent")
        self.assertEqual(f"{get('s01_before_no_index') / get('s01_after_composite_index'):.1f}", "46.6")
        self.assertIn(r"46.6$\times$", TEX)
        before = statistics.fmean(float(r["tps"]) for r in rows(PROC / "exp1_s01_before_20261204T183617Z_summary.csv"))
        after = statistics.fmean(float(r["tps"]) for r in rows(PROC / "exp1_s01_after_20261204T184041Z_summary.csv"))
        self.assertEqual(f"{after / before:.1f}", "20.1")
        self.assertIn(r"20.1\times", TEX)

    def test_experiment1_s08_more_memory_was_slower_and_index_faster(self):
        q = {(r["condition"], r["query_id"]): float(r["mean_of_run_means_ms"])
             for r in rows(PROC / "exp1_query_level_20261204T183535Z_summary.csv")}
        base = q[("s08_baseline_workmem_4MB", "S08_Q1_deep_offset_sort")]
        self.assertGreater(q[("s08_after_workmem_32MB", "S08_Q1_deep_offset_sort")], base)
        self.assertLess(q[("s08_after_v2_indexes_workmem_4MB", "S08_Q1_deep_offset_sort")], base)

    def test_experiment2_changes_match_report(self):
        e = {(r["scenario"], r["condition"]): float(r["mean_of_run_means_ms"])
             for r in rows(PROC / "exp2_20261206T183136Z_summary.csv")}
        self.assertEqual(round(pct(e[("S02", "before")], e[("S02", "after")])), -26)
        self.assertEqual(round(pct(e[("S03", "before")], e[("S03", "after")])), -37)
        self.assertLess(abs(pct(e[("S04", "before")], e[("S04", "after")])), 5)  # within noise
        self.assertIn(r"inserts 37\% faster", TEX)

    def test_experiment3_s07_matches_report(self):
        r = next(r for r in rows(PROC / "exp3_concurrent_20261204T203749519302Z_summary.csv") if r["case"] == "S07_cast_join")
        b, a = float(r["tps_before_mean"]), float(r["tps_after_mean"])
        self.assertEqual((f"{b:.2f}", f"{a:.2f}", round(a / b)), ("21.10", "465.07", 22))
        self.assertIn("21.10", TEX)
        self.assertIn("465.07", TEX)

    def test_overhead_matches_report(self):
        o = {r["profile"]: r for r in rows(PROC / "overhead_20261206T183549Z.csv")}
        mn, full = float(o["minimal_obs"]["tps_mean"]), float(o["full_pgbadger_logging"]["tps_mean"])
        self.assertEqual(f"{-pct(mn, full):.1f}", "4.6")
        self.assertEqual(o["minimal_obs"]["order"], "interleaved")
        self.assertIn(r"4.6\%", TEX)
        self.assertIn(f"${mn:.1f}\\pm{float(o['minimal_obs']['tps_stddev']):.1f}$", TEX)


# ---------------------------------------------------------------------------
# 4. Report source and repository hygiene
# ---------------------------------------------------------------------------
class ReportSource(unittest.TestCase):
    def test_no_pending_markers_in_report(self):
        body = TEX.split(r"\begin{document}", 1)[1]
        self.assertNotRegex(body, r"\\todo\{|\\res\{|\\sPend")

    def test_all_citations_exist_in_bibliography(self):
        bib = (ROOT / "documentation/report/latex/refs.bib").read_text(encoding="utf-8")
        keys = set(re.findall(r"@\w+\{([^,]+),", bib))
        cited = {k.strip() for grp in re.findall(r"\\cite\{([^}]+)\}", TEX) for k in grp.split(",")}
        self.assertTrue(cited)
        self.assertEqual(cited - keys, set())

    def test_all_references_and_figures_resolve(self):
        labels = set(re.findall(r"\\label\{([^}]+)\}", TEX))
        refs = set(re.findall(r"\\ref\{([^}]+)\}", TEX))
        self.assertEqual(refs - labels, set())
        for f in re.findall(r"\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}", TEX):
            self.assertTrue((ROOT / "documentation/report/latex" / f).is_file(), f)

    def test_secrets_file_is_not_tracked(self):
        tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        self.assertNotIn(".env", tracked)
        self.assertIn(".env.example", tracked)


# ---------------------------------------------------------------------------
# 5. Live lab (skipped when the container is not running; no permanent changes)
# ---------------------------------------------------------------------------
def psql(sql: str) -> str:
    r = subprocess.run(["docker", "exec", "-i", "tuning_lab_pg17", "psql", "-U", "projectuser", "-d", "tuning_lab",
                        "-At", "-v", "ON_ERROR_STOP=1"], input=sql, capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


def lab_up() -> bool:
    try:
        return psql("SELECT 1;") == "1"
    except Exception:
        return False


@unittest.skipUnless(lab_up(), "tuning_lab_pg17 container is not running")
class LiveLab(unittest.TestCase):
    def test_dataset_fingerprint(self):
        out = psql("SET timezone='UTC'; SELECT md5(string_agg(customer_id||':'||email, ',' ORDER BY customer_id)) FROM customers;"
                   "SELECT md5(string_agg(customer_id::text||':'||order_status||':'||total_amount, ',' ORDER BY order_id)), count(*) FROM orders;")
        lines = out.splitlines()[-2:]
        self.assertEqual(lines[0], "bc9ab82f458241dcd58d2351f1f65754")
        self.assertTrue(lines[1].endswith("|500000"))

    def test_lab_is_in_clean_state(self):
        idx = psql("SELECT string_agg(indexrelname, ',' ORDER BY indexrelname) FROM pg_stat_user_indexes WHERE relname = 'orders';")
        self.assertEqual(idx, "idx_orders_customer_id,orders_pkey")
        self.assertEqual(psql("SHOW work_mem;"), "4MB")
        self.assertEqual(psql("SELECT count(*) FROM orders WHERE notes LIKE '%bloat-pass%';"), "0")

    def test_s01_composite_index_changes_the_plan(self):
        q = ("EXPLAIN (FORMAT JSON) SELECT order_id FROM orders WHERE order_status = 'RETURNED' "
             "AND order_date >= TIMESTAMPTZ '2025-01-01 00:00:00+00' ORDER BY order_date DESC LIMIT 100;")
        before = json.dumps(json.loads(psql(q)))
        # Index is created and rolled back inside one transaction, so the lab is unchanged.
        out = psql("BEGIN; CREATE INDEX idx_test_s01 ON orders (order_status, order_date DESC); "
                   + q + " ROLLBACK;")
        after = out[out.index("["): out.rindex("]") + 1]
        self.assertIn("Seq Scan", before)
        self.assertIn("idx_test_s01", after)
        self.assertNotIn("idx_test_s01", psql("SELECT string_agg(indexname, ',') FROM pg_indexes WHERE tablename='orders';"))


if __name__ == "__main__":
    unittest.main()

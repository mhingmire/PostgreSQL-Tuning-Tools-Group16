"""Generate Optimization Experiment 1 figures (S01 missing index, S08 sort spills).

Reads the canonical run's processed CSVs and writes PNG + SVG figures to
reports/figures/experiment1/. Run from the repository root:

    python reports/figures/plot_experiment1.py
"""
from __future__ import annotations

import csv
from pathlib import Path
from statistics import mean, stdev

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "results" / "processed"
QUERY_SUMMARY = PROCESSED / "exp1_query_level_20261204T183535Z_summary.csv"
WORKLOAD_BEFORE = PROCESSED / "exp1_s01_before_20261204T183617Z_summary.csv"
WORKLOAD_AFTER = PROCESSED / "exp1_s01_after_20261204T184041Z_summary.csv"
OUT = Path(__file__).resolve().parent / "experiment1"

BEFORE = "#257de0"  # categorical slot 1 (validated pair with slot 2)
AFTER = "#f47230"   # categorical slot 2; below 3:1 on white, so every bar is value-labelled
INK = "#1f1f1f"
INK_2 = "#5c5c5c"
GRID = "#e6e6e6"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK_2,
    "xtick.color": INK_2, "ytick.color": INK_2, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
})


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def style(ax, ylabel: str) -> None:
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_ylim(bottom=0)


def label_bars(ax, bars, fmt: str, extra: list[str] | None = None,
               tops: list[float] | None = None) -> None:
    """Value label above each bar, or above `tops` (error-bar end / highest run dot)."""
    for i, b in enumerate(bars):
        text = fmt.format(b.get_height())
        if extra:
            text += extra[i]
        y = tops[i] if tops else b.get_height()
        ax.annotate(text, (b.get_x() + b.get_width() / 2, y),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8.5, color=INK)


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        path = OUT / f"{name}.{ext}"
        fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
        print(path.relative_to(ROOT))
    plt.close(fig)


def s01_workload() -> None:
    before, after = read(WORKLOAD_BEFORE), read(WORKLOAD_AFTER)
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.8))
    for ax, col, ylabel, title, fmt in (
        (axes[0], "tps", "Transactions / second", "Throughput (higher is better)", "{:,.0f}"),
        (axes[1], "latency_p95_ms", "Milliseconds", "p95 latency (lower is better)", "{:.1f} ms"),
    ):
        vals = [[float(r[col]) for r in rows] for rows in (before, after)]
        bars = ax.bar([0, 1], [mean(v) for v in vals], width=0.55,
                      color=[BEFORE, AFTER], edgecolor="white", linewidth=2)
        for x, v in enumerate(vals):  # individual runs
            ax.scatter([x] * len(v), v, s=14, color=INK, zorder=3)
        label_bars(ax, bars, fmt, tops=[max(v) for v in vals])
        ax.set_xticks([0, 1], ["Before\n(no index)", "After\n(composite index)"])
        ax.set_title(title, fontsize=10, loc="left")
        style(ax, ylabel)
        ax.set_ylim(0, max(max(v) for v in vals) * 1.12)
    fig.suptitle("S01: custom_orders workload, 3 runs × 60 s each (dots = individual runs)",
                 fontsize=10.5, x=0.01, ha="left")
    fig.tight_layout()
    save(fig, "s01_workload_tps_p95")


def s01_queries(rows: list[dict]) -> None:
    names = {"S01_Q1_returned_recent": "Q1 RETURNED\nsince 2025, top 100",
             "S01_Q2_cancelled_priority_agg": "Q2 CANCELLED +\npriority aggregate",
             "S01_Q3_pending_june_range": "Q3 PENDING\nin June 2024"}
    get = {(r["condition"], r["query_id"]): r for r in rows if r["scenario"] == "S01"}
    fig, ax = plt.subplots(figsize=(8, 3.9))
    w = 0.36
    for i, (cond, label, color) in enumerate((
            ("s01_before_no_index", "Before (Seq Scan)", BEFORE),
            ("s01_after_composite_index", "After (Index Scan)", AFTER))):
        means = [float(get[(cond, q)]["mean_of_run_means_ms"]) for q in names]
        sds = [float(get[(cond, q)]["stddev_across_runs_ms"]) for q in names]
        xs = [x + (i - 0.5) * (w + 0.02) for x in range(len(names))]
        bars = ax.bar(xs, means, w, yerr=sds, capsize=3, color=color, label=label,
                      error_kw={"ecolor": INK_2, "elinewidth": 1})
        label_bars(ax, bars, "{:.1f}", tops=[m + s for m, s in zip(means, sds)])
    ax.set_xticks(range(len(names)), list(names.values()))
    style(ax, "Execution time, ms (mean of 3 runs ± SD)")
    ax.set_ylim(0, 75)
    ax.legend(frameon=False, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.0))
    ax.set_title("S01: query execution time before and after idx_orders_status_date",
                 fontsize=10.5, loc="left")
    fig.tight_layout()
    save(fig, "s01_query_times")


def s08_conditions(rows: list[dict]) -> None:
    conds = [("s08_before_workmem_256kB", "work_mem\n256kB\n(scenario)"),
             ("s08_baseline_workmem_4MB", "work_mem\n4MB\n(baseline)"),
             ("s08_after_workmem_32MB", "v1: work_mem\n32MB"),
             ("s08_after_v2_indexes_workmem_4MB", "v2: indexes,\nwork_mem 4MB")]
    queries = [("S08_Q1_deep_offset_sort", "Q1 deep-OFFSET sort"),
               ("S08_Q2_window_rank_sort", "Q2 window-function sort")]
    get = {(r["condition"], r["query_id"]): r for r in rows if r["scenario"] == "S08"}
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, (q, title) in zip(axes, queries):
        rs = [get[(c, q)] for c, _ in conds]
        means = [float(r["mean_of_run_means_ms"]) for r in rs]
        sds = [float(r["stddev_across_runs_ms"]) for r in rs]
        temps = [int(float(r["pg_temp_files_per_run"])) for r in rs]
        colors = [BEFORE] * 3 + [AFTER]
        bars = ax.bar(range(4), means, 0.6, yerr=sds, capsize=3, color=colors,
                      error_kw={"ecolor": INK_2, "elinewidth": 1})
        label_bars(ax, bars, "{:.0f} ms", [f"\n{t} temp files" for t in temps],
                   tops=[m + s for m, s in zip(means, sds)])
        ax.set_xticks(range(4), [c[1] for c in conds], fontsize=8.5)
        ax.set_title(title, fontsize=10, loc="left")
        style(ax, "Execution time, ms (mean of 3 runs ± SD)" if ax is axes[0] else "")
        ax.set_ylim(0, max(means) * 1.3)
    fig.suptitle("S08: raising work_mem (v1) did not help; order-providing indexes (v2) did",
                 fontsize=10.5, x=0.01, ha="left")
    fig.tight_layout()
    save(fig, "s08_conditions")


def main() -> int:
    rows = read(QUERY_SUMMARY)
    s01_workload()
    s01_queries(rows)
    s08_conditions(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

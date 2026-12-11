"""Entry point: regenerate every table and figure.

    python -m experiments.run_all           # full run (~1-2 min)
    python -m experiments.run_all --quick    # tiny smoke test (~2 s)
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from itc import codes, plots, simulate

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"
FIGURES = ROOT / "results" / "figures"


def _print_summary(title: str, table: pd.DataFrame, value_columns: list[str]) -> None:
    print(f"\n{title}")
    with pd.option_context("display.float_format", "{:.5g}".format, "display.width", 120):
        print(table[value_columns].to_string(index=False))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="small frame counts")
    parser.add_argument("--frames", type=int, default=None, help="override frames per cell")
    args = parser.parse_args(argv)

    # A smoke test must never overwrite the results used in the report.
    raw_dir = RAW / "quick" if args.quick else RAW
    fig_dir = FIGURES / "quick" if args.quick else FIGURES
    raw_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    if args.quick:
        p_values, seeds, frames = (0.01, 0.05, 0.10, 0.20), (0,), 5_000
        burst_frames = 8_000
    else:
        p_values, seeds = simulate.P_VALUES, simulate.SEEDS
        frames = args.frames
        burst_frames = simulate.BURST_FRAMES

    start = time.perf_counter()

    # ---------------- Part A ----------------
    print(f"Baseline sweep: p={p_values}, seeds={seeds}, frames={frames or 'auto'}")
    baseline = simulate.run_baseline(n_frames=frames, seeds=seeds, p_values=p_values)
    baseline.to_csv(raw_dir / "baseline.csv", index=False)
    agg = simulate.aggregate(baseline, by=("p", "scheme"))
    agg.to_csv(raw_dir / "baseline_aggregated.csv", index=False)
    _print_summary(
        "Pooled baseline (frames summed over seeds)",
        agg.sort_values(["scheme", "p"]),
        ["scheme", "p", "frames", "errors", "fer", "ci_low", "ci_high"],
    )

    # ---------------- Part B ----------------
    print(f"\nBurst experiment: {burst_frames} frames x {len(simulate.BURST_SEEDS)} sequences, "
          f"depth={simulate.BURST_DEPTH}")
    burst, meta = simulate.run_burst(n_frames=burst_frames)
    burst.to_csv(raw_dir / "burst.csv", index=False)
    burst_agg = simulate.aggregate_burst(burst)
    burst_agg.to_csv(raw_dir / "burst_aggregated.csv", index=False)
    pd.Series(meta).to_csv(raw_dir / "burst_meta.csv")
    _print_summary(
        "Burst conditions (pooled over sequences)",
        burst_agg,
        ["condition", "scheme", "p", "frames", "errors", "fer", "ci_low", "ci_high", "seq_min", "seq_max"],
    )

    # ---------------- Figures ----------------
    plots.fer_vs_p(agg, fig_dir / "fig1_fer_vs_p.pdf")
    plots.analytic_vs_sim(agg, fig_dir / "fig2_analytic_vs_sim.pdf")
    plots.fer_vs_rate(agg, fig_dir / "fig3_fer_vs_rate.pdf")
    plots.capacity(fig_dir / "fig4_capacity.pdf")
    plots.burst_comparison(burst_agg, fig_dir / "fig5_burst.pdf")
    print(f"\nFigures written to {fig_dir}")
    print(f"Done in {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    main()

"""Figures.

Each function writes one PDF and closes its figure, so the experiment script
can regenerate every plot from the stored result tables.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: no display needed on a server

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import codes, theory

COLORS = {"uncoded": "#4C72B0", "hamming": "#DD8452", "repetition": "#55A868"}
MARKERS = {"uncoded": "o", "hamming": "s", "repetition": "^"}
LABELS = {
    "uncoded": "uncoded (4,4)",
    "hamming": "Hamming (7,4)",
    "repetition": "3-fold repetition (12,4)",
}

_BASE_STYLE = {
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "legend.frameon": False,
    "lines.linewidth": 1.6,
}


def _new_figure(width: float = 6.0, height: float = 4.2):
    plt.rcParams.update(_BASE_STYLE)
    return plt.subplots(figsize=(width, height))


def _save(fig, path) -> Path:
    """Write the PDF used in the report plus a PNG for quick previews.

    The PDF metadata date is cleared so that re-running the experiment
    produces byte-identical figures instead of a new timestamp every time.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {"CreationDate": None, "ModDate": None} if path.suffix == ".pdf" else None
    fig.savefig(path, bbox_inches="tight", metadata=metadata)
    if path.suffix == ".pdf":
        fig.savefig(path.with_suffix(".png"), bbox_inches="tight")
    plt.close(fig)
    return path


def _yerr(frame: pd.DataFrame):
    return np.vstack([frame["fer"] - frame["ci_low"], frame["ci_high"] - frame["fer"]])


# ============================================================================
# Figure 1: FER versus channel quality
# ============================================================================
def fer_vs_p(agg: pd.DataFrame, path) -> Path:
    fig, ax = _new_figure()
    for scheme in codes.SCHEME_ORDER:
        data = agg[agg["scheme"] == scheme].sort_values("p")
        ax.errorbar(
            data["p"],
            data["fer"],
            yerr=_yerr(data),
            marker=MARKERS[scheme],
            color=COLORS[scheme],
            label=LABELS[scheme],
            capsize=3,
            markersize=5,
        )
    ax.set_yscale("log")
    ax.set_xlabel("channel bit-flip probability $p$")
    ax.set_ylabel("frame error rate (FER)")
    ax.set_title("Reliability versus channel quality (95% CI)")
    ax.legend()
    return _save(fig, path)


# ============================================================================
# Figure 2: simulation against the closed form
# ============================================================================
def analytic_vs_sim(agg: pd.DataFrame, path) -> Path:
    closed = {
        "uncoded": theory.fer_uncoded,
        "hamming": theory.fer_hamming,
        "repetition": theory.fer_repetition,
    }
    grid = np.linspace(0.005, 0.205, 400)

    fig, axes = plt.subplots(1, 3, figsize=(11.0, 3.6), sharey=True)
    for ax, scheme in zip(axes, codes.SCHEME_ORDER):
        ax.plot(grid, closed[scheme](grid), color=COLORS[scheme], label="closed form")
        data = agg[agg["scheme"] == scheme].sort_values("p")
        ax.plot(data["p"], data["fer"], "o", color="black", markersize=4, label="simulation")
        ax.set_yscale("log")
        ax.set_xlabel("$p$")
        ax.set_title(LABELS[scheme])
    axes[0].set_ylabel("FER")
    axes[0].legend()
    fig.suptitle("Simulated FER reproduces the closed form", y=1.02)
    return _save(fig, path)


# ============================================================================
# Figure 3: reliability against code rate at a fixed channel
# ============================================================================
def fer_vs_rate(agg: pd.DataFrame, path, p_target: float = 0.10) -> Path:
    fig, ax = _new_figure(5.6, 4.0)
    data = agg[np.isclose(agg["p"], p_target)]
    for scheme in codes.SCHEME_ORDER:
        row = data[data["scheme"] == scheme].iloc[0]
        ax.errorbar(
            codes.rate(scheme),
            row["fer"],
            yerr=_yerr(row.to_frame().T),
            marker=MARKERS[scheme],
            color=COLORS[scheme],
            markersize=9,
            capsize=4,
        )
        ax.annotate(
            LABELS[scheme].split(" (")[0],
            (codes.rate(scheme), row["fer"]),
            textcoords="offset points",
            xytext=(8, 6),
            fontsize=9,
        )
    ax.set_yscale("linear")
    ax.set_ylim(0, 0.42)
    ax.set_xlim(0.28, 1.06)
    ax.set_xlabel("code rate $R=k/n$ (information bits per channel use)")
    ax.set_ylabel("frame error rate (FER)")
    ax.set_title(f"Reliability against rate at $p={p_target:.2f}$")
    return _save(fig, path)


# ============================================================================
# Figure 4: capacity versus p, with the three code rates
# ============================================================================
def capacity(path, p_target: float = 0.10) -> Path:
    grid = np.linspace(0.001, 0.5, 600)
    capacity_curve = theory.bsc_capacity(grid)

    fig, ax = _new_figure(6.0, 4.2)
    ax.plot(grid, capacity_curve, color="black", label="$C(p)=1-h_2(p)$")
    for scheme in codes.SCHEME_ORDER:
        ax.axhline(
            codes.rate(scheme),
            linestyle="--",
            color=COLORS[scheme],
            linewidth=1.2,
            label=f"$R$ = {codes.rate(scheme):.3f} ({scheme})",
        )
    ax.axvline(p_target, color="grey", linestyle=":", linewidth=1)
    c_at = float(theory.bsc_capacity(p_target))
    ax.annotate(
        f"$p={p_target:.2f}$: $C={c_at:.3f}$",
        xy=(p_target, c_at),
        xytext=(p_target + 0.05, c_at + 0.18),
        arrowprops=dict(arrowstyle="->", color="grey", lw=0.8),
        fontsize=9,
    )
    ax.set_xlim(0, 0.5)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("bit-flip probability $p$")
    ax.set_ylabel("capacity (bits per channel use)")
    ax.set_title("BSC capacity and the three code rates")
    ax.legend(loc="lower left", fontsize=8)
    return _save(fig, path)


# ============================================================================
# Figure 5: bursts versus independent errors
# ============================================================================
def burst_comparison(burst: pd.DataFrame, path) -> Path:
    from .simulate import CONDITIONS

    x = np.arange(len(CONDITIONS))
    width = 0.26
    floor = float(burst["fer"].min()) * 0.4  # keeps bars visible on a log axis

    fig, ax = _new_figure(7.4, 4.4)
    for i, scheme in enumerate(codes.SCHEME_ORDER):
        values, low, high = [], [], []
        for condition in CONDITIONS:
            row = burst[(burst["scheme"] == scheme) & (burst["condition"] == condition)].iloc[0]
            values.append(row["fer"])
            # Frame errors are correlated under bursts, so a Wilson interval
            # computed from frame counts would understate the spread.  Use the
            # range over independent channel sequences instead.
            low.append(row["fer"] - row["seq_min"])
            high.append(row["seq_max"] - row["fer"])
        ax.bar(
            x + (i - 1) * width,
            values,
            width,
            bottom=floor,
            yerr=[low, high],
            capsize=2,
            color=COLORS[scheme],
            label=LABELS[scheme],
        )

    ax.set_yscale("log")
    ax.set_ylim(floor, ax.get_ylim()[1])
    ax.set_xticks(x)
    ax.set_xticklabels(["BSC\n(matched rate)", "bursts\n(no interleaving)", "bursts\n+ interleaving"])
    ax.set_ylabel("frame error rate (FER)")
    ax.set_title("Same average error rate, different error structure", pad=36)
    ax.legend(
        ncol=3,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        fontsize=8,
    )
    return _save(fig, path)

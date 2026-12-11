"""Channels and the interleaver.

Three pieces:

* :func:`bsc` - independent bit flips at rate ``p`` (the base model).
* :func:`gilbert_elliott_errors` - a two-state good/bad channel that produces
  *bursts* of errors, used in the extension experiment.
* :func:`interleave` / :func:`deinterleave` - a block interleaver that spreads
  a burst across several codewords.

All generators return 0/1 arrays where 1 means "this bit was flipped", so the
received word is always ``transmitted ^ errors``.
"""

from __future__ import annotations

import numpy as np


# ============================================================================
# Binary symmetric channel
# ============================================================================
def bsc_errors(shape, p: float, rng: np.random.Generator) -> np.ndarray:
    """Independent flips: each bit is flipped with probability ``p``."""
    return (rng.random(shape) < p).astype(np.int64)


def bsc(transmitted: np.ndarray, p: float, rng: np.random.Generator) -> np.ndarray:
    return np.asarray(transmitted, dtype=np.int64) ^ bsc_errors(
        np.shape(transmitted), p, rng
    )


# ============================================================================
# Gilbert-Elliott burst channel
# ============================================================================
# Two states.  In the good state a bit flips with probability ``p_good``; in
# the bad state with ``p_bad``.  The channel leaves the good state with
# probability ``p_gb`` per bit and leaves the bad state with ``p_bg``.
#
# Runs are drawn as geometric lengths instead of looping bit by bit, which
# keeps this fast even for millions of bits.


def gilbert_elliott_errors(
    n_bits: int,
    p_good: float,
    p_bad: float,
    p_gb: float,
    p_bg: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Generate ``n_bits`` correlated error indicators (1 = flipped)."""
    if not (0.0 < p_gb <= 1.0 and 0.0 < p_bg <= 1.0):
        raise ValueError("state transition probabilities must lie in (0, 1]")

    # Start in the stationary distribution so the run does not have a
    # transient that biases the average error rate.
    pi_bad = p_gb / (p_gb + p_bg)
    state = 1 if rng.random() < pi_bad else 0

    runs: list[np.ndarray] = []
    remaining = n_bits
    while remaining > 0:
        leave = p_bg if state == 1 else p_gb
        run = min(int(rng.geometric(leave)), remaining)
        runs.append(np.full(run, state, dtype=np.int64))
        remaining -= run
        state = 1 - state

    states = np.concatenate(runs)
    p_flip = np.where(states == 1, p_bad, p_good)
    return (rng.random(n_bits) < p_flip).astype(np.int64)


def gilbert_elliott_stats(p_good: float, p_bad: float, p_gb: float, p_bg: float) -> dict:
    """Analytic summary of the model (useful for the report table)."""
    pi_bad = p_gb / (p_gb + p_bg)
    return {
        "pi_bad": pi_bad,                       # stationary probability of bad state
        "mean_good_run": 1.0 / p_gb,            # average length of a good run
        "mean_bad_run": 1.0 / p_bg,             # average length of a bad run
        "mean_error_rate": (1 - pi_bad) * p_good + pi_bad * p_bad,
    }


def mean_error_rate(p_good: float, p_bad: float, p_gb: float, p_bg: float) -> float:
    """Steady-state average flip probability - used to match the BSC baseline."""
    return gilbert_elliott_stats(p_good, p_bad, p_gb, p_bg)["mean_error_rate"]


# ============================================================================
# Block interleaver
# ============================================================================
# Frames are written row by row and read out column by column in groups of
# ``depth`` frames.  Two errors next to each other in the transmitted stream
# therefore land in two different codewords after deinterleaving.
#
# Cost: one group of ``depth`` frames must be buffered, so the interleaver
# adds about ``depth * n`` channel uses of latency.


def interleave(transmitted: np.ndarray, depth: int) -> tuple[np.ndarray, tuple]:
    """(n_frames, n) -> (flat stream, shape needed by :func:`deinterleave`)."""
    transmitted = np.asarray(transmitted, dtype=np.int64)
    n_frames, n = transmitted.shape
    if n_frames % depth != 0:
        raise ValueError(f"n_frames={n_frames} is not a multiple of depth={depth}")

    groups = n_frames // depth
    stream = transmitted.reshape(groups, depth, n).transpose(0, 2, 1).reshape(-1)
    return stream, (groups, depth, n)


def deinterleave(stream: np.ndarray, shape: tuple) -> np.ndarray:
    """Inverse of :func:`interleave`."""
    groups, depth, n = shape
    return (
        np.asarray(stream, dtype=np.int64)
        .reshape(groups, n, depth)
        .transpose(0, 2, 1)
        .reshape(groups * depth, n)
    )

"""Monte-Carlo drivers.

Two experiments:

``run_baseline``
    The required experiment from Part A: three schemes, seven channel
    qualities, several seeds.  Every seed reuses the *same* information bits
    across schemes (common random numbers), which makes the comparison
    between schemes less noisy.  The noise realisations are independent.

``run_burst``
    The Part B extension: the same average flip rate, but errors arrive in
    bursts.  Three conditions per scheme: matched-rate BSC, bursty channel
    without interleaving, bursty channel with interleaving.  The bursty
    conditions share one error sequence, so the only difference between them
    is the order in which the bits are sent.

Every row stores the number of frames and the number of failed frames (not
just the ratio) so that confidence intervals can be recomputed later and the
spread across seeds stays visible.
"""

from __future__ import annotations

import numpy as np

from . import channel, codes, theory

# ============================================================================
# Experiment configuration (edit here, not in the drivers)
# ============================================================================
SEEDS = (0, 1, 2)
P_VALUES = (0.01, 0.02, 0.05, 0.08, 0.10, 0.15, 0.20)

FRAMES = 200_000          # frames per (p, seed)
FRAMES_LOW_P = 400_000    # extra frames where the FER is tiny
LOW_P_THRESHOLD = 0.02

# Gilbert-Elliott parameters.  Chosen so that bursts are a few bits long and
# the stationary error rate is ~2.3e-2, a regime where Hamming decoding is
# clearly hurt by correlated errors.
GE = dict(p_good=0.001, p_bad=0.30, p_gb=0.02, p_bg=0.25)
BURST_DEPTH = 16          # interleaver depth, in frames
BURST_FRAMES = 200_000    # must be divisible by BURST_DEPTH
BURST_SEEDS = (0, 1, 2)   # independent channel realisations

CONDITIONS = ("bsc (matched rate)", "burst, no interleave", "burst + interleave")


def frames_for(p: float, override: int | None = None) -> int:
    """More frames at small ``p`` where the FER is close to zero."""
    if override is not None:
        return override
    return FRAMES_LOW_P if p <= LOW_P_THRESHOLD else FRAMES


# ============================================================================
# Helpers
# ============================================================================
def _messages(seed: int, n_frames: int) -> np.ndarray:
    """Random 4-bit frames, shared by all schemes for a given seed."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, 101]))
    return rng.integers(0, 2, size=(n_frames, codes.K))


def _rng(seed: int, tag: int, *extra: int) -> np.random.Generator:
    """Independent, order-independent stream for one (experiment, setting)."""
    return np.random.default_rng(np.random.SeedSequence([seed, tag, *extra]))


def _frame_errors(decode, received: np.ndarray, messages: np.ndarray) -> int:
    return int(np.any(decode(received) != messages, axis=1).sum())


def _row(condition: str, scheme: str, p: float, frames: int, errors: int, seed: int | None = None) -> dict:
    low, high = theory.wilson_interval(errors, frames)
    return {
        "condition": condition,
        "scheme": scheme,
        "p": p,
        "seed": seed,
        "frames": frames,
        "errors": errors,
        "fer": errors / frames,
        "ci_low": low,
        "ci_high": high,
    }


# ============================================================================
# Part A: baseline sweep
# ============================================================================
def simulate_point(p: float, scheme: str, seed: int, n_frames: int) -> dict:
    """One (p, scheme, seed) cell."""
    encode, decode, n = codes.codec(scheme)
    messages = _messages(seed, n_frames)
    transmitted = encode(messages)

    rng = _rng(seed, 202, int(round(p * 10_000)), codes.SCHEME_ORDER.index(scheme))
    received = transmitted ^ channel.bsc_errors(transmitted.shape, p, rng)

    errors = _frame_errors(decode, received, messages)
    return _row("bsc", scheme, p, n_frames, errors, seed=seed)


def run_baseline(
    n_frames: int | None = None,
    seeds: tuple[int, ...] = SEEDS,
    p_values: tuple[float, ...] = P_VALUES,
    progress: bool = True,
) -> pd.DataFrame:
    import pandas as pd  # local import: the core simulation only needs NumPy

    rows: list[dict] = []
    for p in p_values:
        frames = frames_for(p, n_frames)
        for scheme in codes.SCHEME_ORDER:
            for seed in seeds:
                row = simulate_point(p, scheme, seed, frames)
                rows.append(row)
                if progress:
                    print(
                        f"  p={p:<5} {scheme:<11} seed={seed}  "
                        f"FER={row['fer']:.5f}  ({row['errors']}/{frames})",
                        flush=True,
                    )
    return pd.DataFrame(rows)


def aggregate(df: pd.DataFrame, by: tuple[str, ...] = ("condition", "p", "scheme")) -> pd.DataFrame:
    """Pool the seeds and attach a Wilson interval per cell."""
    grouped = df.groupby(list(by), as_index=False)[["frames", "errors"]].sum()
    grouped["fer"] = grouped["errors"] / grouped["frames"]
    intervals = [
        theory.wilson_interval(int(e), int(f))
        for e, f in zip(grouped["errors"], grouped["frames"])
    ]
    grouped["ci_low"] = [ci[0] for ci in intervals]
    grouped["ci_high"] = [ci[1] for ci in intervals]
    return grouped


# ============================================================================
# Part B: burst channel and interleaving
# ============================================================================
def _burst_rows(n_frames: int, seed: int, depth: int, ge: dict, p_avg: float) -> list[dict]:
    """The three conditions for one channel realisation (one seed)."""
    rows: list[dict] = []

    for scheme in codes.SCHEME_ORDER:
        encode, decode, n = codes.codec(scheme)
        messages = _messages(seed, n_frames)
        transmitted = encode(messages)
        idx = codes.SCHEME_ORDER.index(scheme)

        # One error sequence for the whole transmitted stream.
        burst_err = channel.gilbert_elliott_errors(
            n_frames * n, rng=_rng(seed, 303, idx), **ge
        )
        realised = float(burst_err.mean())

        # (1) independent flips, matched to the *realised* flip rate of the
        # burst sequence above, so the marginal rate is identical between
        # condition (1) and (2) and only the correlation structure differs.
        bsc_err = channel.bsc_errors((n_frames, n), realised, _rng(seed, 404, idx))
        rows.append(
            _row(
                CONDITIONS[0],
                scheme,
                realised,
                n_frames,
                _frame_errors(decode, transmitted ^ bsc_err, messages),
                seed=seed,
            )
        )

        # (2) bursty channel, frames sent back to back
        rows.append(
            _row(
                CONDITIONS[1],
                scheme,
                realised,
                n_frames,
                _frame_errors(decode, transmitted ^ burst_err.reshape(n_frames, n), messages),
                seed=seed,
            )
        )

        # (3) bursty channel + interleaving, same error sequence
        stream, shape = channel.interleave(transmitted, depth)
        received = channel.deinterleave(stream ^ burst_err, shape)
        rows.append(
            _row(
                CONDITIONS[2],
                scheme,
                realised,
                n_frames,
                _frame_errors(decode, received, messages),
                seed=seed,
            )
        )
    return rows


def run_burst(
    n_frames: int = BURST_FRAMES,
    seeds: tuple[int, ...] = BURST_SEEDS,
    depth: int = BURST_DEPTH,
    ge: dict | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Compare matched-rate BSC, bursts, and bursts with interleaving.

    Each seed gives an independent channel realisation; frame errors are
    correlated under bursts, so a single sequence would make the Wilson
    interval look far tighter than it is.
    """
    import pandas as pd

    ge = dict(GE if ge is None else ge)
    if n_frames % depth != 0:
        raise ValueError(f"n_frames={n_frames} must be a multiple of depth={depth}")

    p_avg = channel.mean_error_rate(**ge)
    rows: list[dict] = []
    for seed in seeds:
        rows.extend(_burst_rows(n_frames, seed, depth, ge, p_avg))

    meta = {
        "p_average": p_avg,
        "depth": depth,
        "frames": n_frames,
        "n_sequences": len(seeds),
        **channel.gilbert_elliott_stats(**ge),
    }
    return pd.DataFrame(rows), meta


def aggregate_burst(df: pd.DataFrame) -> pd.DataFrame:
    """Pool the sequences, and keep the spread across sequences as well."""
    grouped = df.groupby(["condition", "scheme"], as_index=False).agg(
        frames=("frames", "sum"),
        errors=("errors", "sum"),
        p=("p", "mean"),
        n_sequences=("seed", "nunique"),
    )
    grouped["fer"] = grouped["errors"] / grouped["frames"]

    intervals = [
        theory.wilson_interval(int(e), int(f))
        for e, f in zip(grouped["errors"], grouped["frames"])
    ]
    grouped["ci_low"] = [ci[0] for ci in intervals]
    grouped["ci_high"] = [ci[1] for ci in intervals]

    spread = (
        df.groupby(["condition", "scheme"])["fer"]
        .agg(seq_min="min", seq_max="max")
        .reset_index()
    )
    return grouped.merge(spread, on=["condition", "scheme"])

"""Closed-form quantities: entropy, frame error rates and BSC capacity.

These are the *analytical* benchmarks that the simulation is checked against.
A frame is counted as failed if at least one of its four information bits is
wrong after decoding, which is the frame error rate (FER) defined in the
project description.
"""

from __future__ import annotations

import numpy as np


# ============================================================================
# Entropy and capacity
# ============================================================================
def binary_entropy(p):
    """h2(p) = -p log2 p - (1-p) log2(1-p), with h2(0)=h2(1)=0."""
    p = np.asarray(p, dtype=float)
    out = np.zeros_like(p)
    mask = (p > 0) & (p < 1)
    q = p[mask]
    out[mask] = -(q * np.log2(q) + (1 - q) * np.log2(1 - q))
    return out


def bsc_capacity(p):
    """C(p) = 1 - h2(p), in bits per channel use."""
    return 1.0 - binary_entropy(p)


# ============================================================================
# Frame error rates
# ============================================================================
def fer_uncoded(p):
    """Four unprotected bits: fails iff at least one bit flips."""
    return 1.0 - (1.0 - p) ** 4


def fer_hamming(p):
    """Hamming(7,4) with single-error correction.

    The decoder is *exact* for this code: it returns the transmitted message
    if and only if the error pattern has weight 0 or 1.  Any non-zero
    residual error after decoding is a non-zero codeword, and this code has
    no non-zero codeword supported on the parity positions only, so the
    information bits are wrong.  Hence FER = 1 - P(0 errors) - P(1 error).
    """
    p = np.asarray(p, dtype=float)
    return 1.0 - ((1 - p) ** 7 + 7 * p * (1 - p) ** 6)


def repetition_bit_error(p):
    """After a 3-fold majority vote: wrong iff at least two of three flip."""
    p = np.asarray(p, dtype=float)
    return 3 * p**2 - 2 * p**3


def fer_repetition(p):
    """A frame fails iff at least one of the four voted bits is wrong."""
    b = repetition_bit_error(p)
    return 1.0 - (1.0 - b) ** 4


# ============================================================================
# Confidence intervals
# ============================================================================
def wilson_interval(errors: int, frames: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a binomial proportion.

    Preferred over the normal approximation because the FER can be very
    small (e.g. 1.2e-3 for repetition coding at p=0.01), where the normal
    interval would drop below zero.
    """
    if frames <= 0:
        return 0.0, 0.0
    p_hat = errors / frames
    denom = 1.0 + z**2 / frames
    centre = (p_hat + z**2 / (2 * frames)) / denom
    half = z * np.sqrt(p_hat * (1 - p_hat) / frames + z**2 / (4 * frames**2)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)

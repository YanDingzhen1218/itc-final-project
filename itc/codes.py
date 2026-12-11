"""Block codes used in the project.

Both coders work on a whole batch of frames at once, so the Monte-Carlo
driver never needs a Python loop over frames:

    messages   shape (n_frames, 4)   dtype int64, entries 0/1
    codewords  shape (n_frames, n)   dtype int64, entries 0/1

Hamming(7,4) is used in systematic form, so the first four bits of a
codeword are the information bits and the last three are parity bits.
This makes ``decoded = corrected[:, :4]`` valid without an extra matrix.
"""

from __future__ import annotations

import numpy as np

K = 4  # information bits per frame (all three schemes carry 4 bits)

# ============================================================================
# Hamming(7,4)
# ============================================================================
# Systematic generator matrix G = [I_4 | P] and parity-check matrix
# H = [P^T | I_3].  They satisfy G @ H.T = 0 (mod 2); tests check this.
G = np.array(
    [
        [1, 0, 0, 0, 1, 1, 0],
        [0, 1, 0, 0, 1, 0, 1],
        [0, 0, 1, 0, 0, 1, 1],
        [0, 0, 0, 1, 1, 1, 1],
    ],
    dtype=np.int64,
)

H = np.array(
    [
        [1, 1, 0, 1, 1, 0, 0],
        [1, 0, 1, 1, 0, 1, 0],
        [0, 1, 1, 1, 0, 0, 1],
    ],
    dtype=np.int64,
)

# The seven columns of H are the seven non-zero 3-bit vectors, each one a
# distinct syndrome.  Column j being the syndrome of a single flip at bit j
# is exactly why syndrome decoding can *locate* the error, not just detect it.
_WEIGHTS = np.array([4, 2, 1], dtype=np.int64)  # syndrome bits -> integer 0..7


def _build_syndrome_table() -> np.ndarray:
    """Map syndrome integer -> bit position to flip (0 for "no error")."""
    columns = H.T                      # shape (7, 3): column j of H
    syndrome = columns @ _WEIGHTS      # integer label of each column
    table = np.zeros(8, dtype=np.int64)
    for bit, syn in enumerate(syndrome):
        table[syn] = bit               # flip this bit when this syndrome appears
    return table


_SYNDROME_TO_BIT = _build_syndrome_table()


def hamming_encode(messages: np.ndarray) -> np.ndarray:
    """(n, 4) info bits -> (n, 7) codewords."""
    messages = np.asarray(messages, dtype=np.int64)
    return (messages @ G) % 2


def hamming_syndrome(received: np.ndarray) -> np.ndarray:
    """(n, 7) received words -> (n, 3) syndromes, all arithmetic mod 2."""
    received = np.asarray(received, dtype=np.int64)
    return (received @ H.T) % 2


def hamming_correct(received: np.ndarray) -> np.ndarray:
    """Apply the syndrome rule and return the corrected 7-bit word."""
    received = np.asarray(received, dtype=np.int64)
    idx = hamming_syndrome(received) @ _WEIGHTS   # 0 means "syndrome is zero"
    position = _SYNDROME_TO_BIT[idx]

    corrected = received.copy()
    hit = idx != 0                                # rows that need a flip
    corrected[hit, position[hit]] ^= 1
    return corrected


def hamming_decode(received: np.ndarray) -> np.ndarray:
    """Correct at most one bit error per word, then strip the parity bits."""
    return hamming_correct(received)[:, :K]


# ============================================================================
# Three-fold repetition
# ============================================================================
# Each information bit is sent three times; the receiver takes a majority
# vote.  A 4-bit frame therefore occupies 12 channel uses (rate 1/3).


def repetition_encode(messages: np.ndarray) -> np.ndarray:
    messages = np.asarray(messages, dtype=np.int64)
    return np.repeat(messages, 3, axis=1)


def repetition_decode(received: np.ndarray) -> np.ndarray:
    received = np.asarray(received, dtype=np.int64)
    votes = received.reshape(len(received), K, 3).sum(axis=2)
    return (votes >= 2).astype(np.int64)


# ============================================================================
# Registry
# ============================================================================
# ``n`` and ``rate`` feed the plots (rate = k/n) and the capacity comparison.


def _identity(x: np.ndarray) -> np.ndarray:
    return np.asarray(x, dtype=np.int64)


SCHEMES = {
    "uncoded": {"k": 4, "n": 4, "encode": _identity, "decode": _identity},
    "hamming": {"k": 4, "n": 7, "encode": hamming_encode, "decode": hamming_decode},
    "repetition": {
        "k": 4,
        "n": 12,
        "encode": repetition_encode,
        "decode": repetition_decode,
    },
}

SCHEME_ORDER = ("uncoded", "hamming", "repetition")


def codec(name: str):
    """Return ``(encode, decode, n)`` for a scheme name."""
    if name not in SCHEMES:
        raise KeyError(f"unknown scheme {name!r}; choose from {SCHEME_ORDER}")
    spec = SCHEMES[name]
    return spec["encode"], spec["decode"], spec["n"]


def rate(name: str) -> float:
    """Code rate k/n (information bits per channel use)."""
    spec = SCHEMES[name]
    return spec["k"] / spec["n"]

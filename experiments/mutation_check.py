# -*- coding: utf-8 -*-
"""Mutation check: are the tests sensitive to the implementation?

A test suite that still passes after a deliberate defect is not constraining
anything.  For each mutation we count how many of the 128 single-error cases
(16 messages x 8 situations) break, under two different assertions:

  message   the decoded 4 information bits are correct
  codeword  the corrected 7-bit word equals the transmitted word

    python -m experiments.mutation_check
"""

from __future__ import annotations

import itertools

import numpy as np

from itc import codes

MESSAGES = np.array(list(itertools.product([0, 1], repeat=4)), dtype=np.int64)


def check_single_error() -> tuple[int, int, int]:
    """Return (wrong messages, wrong codewords, total cases) over 128 cases."""
    transmitted = codes.hamming_encode(MESSAGES)   # recomputed: G may be mutated
    bad_msg = bad_cw = total = 0

    def one(received: np.ndarray) -> None:
        nonlocal bad_msg, bad_cw, total
        total += len(received)
        bad_msg += int((codes.hamming_decode(received) != MESSAGES).any(axis=1).sum())
        bad_cw += int((codes.hamming_correct(received) != transmitted).any(axis=1).sum())

    one(transmitted)
    for bit in range(7):
        received = transmitted.copy()
        received[:, bit] ^= 1
        one(received)
    return bad_msg, bad_cw, total


def check_repetition(threshold: int = 2) -> tuple[int, int]:
    """Same idea for the repetition code: 16 messages x 13 situations."""
    total = failed = 0
    transmitted = codes.repetition_encode(MESSAGES)

    def one(received: np.ndarray) -> None:
        nonlocal total, failed
        total += len(received)
        votes = received.reshape(len(received), 4, 3).sum(axis=2)
        decoded = (votes >= threshold).astype(np.int64)
        failed += int((decoded != MESSAGES).any(axis=1).sum())

    one(transmitted)
    for bit in range(12):
        received = transmitted.copy()
        received[:, bit] ^= 1
        one(received)
    return failed, total


def main() -> None:
    original_table = codes._SYNDROME_TO_BIT.copy()
    original_g = codes.G.copy()

    header = f"{'mutation':<46}{'wrong msg':>11}{'wrong word':>12}"
    print(header)
    print("-" * len(header))

    def line(name: str, bad_msg: int, bad_cw: int, total: int, expect_caught: bool = True) -> None:
        if not expect_caught:
            verdict = "" if (bad_msg == 0 and bad_cw == 0) else "   <-- UNEXPECTED"
        else:
            verdict = "   <-- MISSED" if (bad_msg == 0 and bad_cw == 0) else ""
        print(f"{name:<46}{bad_msg:>7}/{total:<4}{bad_cw:>8}/{total:<4}{verdict}")

    line("none (baseline)", *check_single_error(), expect_caught=False)

    swapped = original_table.copy()
    swapped[[1, 2]] = swapped[[2, 1]]
    codes._SYNDROME_TO_BIT = swapped
    line("swap syndrome entries for two parity bits", *check_single_error())
    codes._SYNDROME_TO_BIT = original_table.copy()

    codes._SYNDROME_TO_BIT = np.roll(original_table, 1)
    line("shift the whole syndrome table by one", *check_single_error())
    codes._SYNDROME_TO_BIT = original_table.copy()

    codes.G[0, 4] ^= 1
    line("flip one bit of the generator matrix", *check_single_error())
    orthogonal = bool(np.all((codes.G @ codes.H.T) % 2 == 0))
    print(f"{'  (GH^T = 0 still holds?)':<46}{'yes' if orthogonal else 'NO':>11}")
    codes.G = original_g.copy()

    print()
    failed, total = check_repetition(threshold=3)
    print(f"{'repetition: majority threshold 2 -> 3':<46}{failed:>7}/{total:<4} cases fail")

    codes._SYNDROME_TO_BIT = original_table
    codes.G = original_g


if __name__ == "__main__":
    main()

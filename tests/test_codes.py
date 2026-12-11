"""Self-checks for the encoders and decoders.

The 16 messages x (1 error-free + 7 single-bit flips) = 128 cases are the
acceptance test required by the project description.  The double-error test
encodes the exactness argument used in the report: for this code, syndrome
decoding succeeds if and only if the error pattern has weight 0 or 1.
"""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from itc import codes, simulate, theory

MESSAGES = np.array(list(itertools.product([0, 1], repeat=4)), dtype=np.int64)


# ============================================================================
# Code construction
# ============================================================================
def test_generator_and_check_are_orthogonal():
    assert np.all((codes.G @ codes.H.T) % 2 == 0)


def test_systematic_form():
    assert np.array_equal(codes.hamming_encode(np.eye(4, dtype=np.int64)), codes.G)


def test_minimum_distance_is_three():
    codewords = codes.hamming_encode(MESSAGES)
    nonzero = codewords[codewords.any(axis=1)]
    assert nonzero.sum(axis=1).min() == 3


def test_no_nonzero_codeword_lives_on_parity_bits_only():
    """This is what makes the closed-form Hamming FER exact."""
    codewords = codes.hamming_encode(MESSAGES)
    nonzero = codewords[codewords.any(axis=1)]
    assert np.all(nonzero[:, :4].any(axis=1))


# ============================================================================
# The 128 required cases
# ============================================================================
def test_error_free_transmission_all_16_messages():
    assert np.array_equal(codes.hamming_decode(codes.hamming_encode(MESSAGES)), MESSAGES)


@pytest.mark.parametrize("bit", range(7))
def test_single_error_is_corrected_in_every_message(bit):
    received = codes.hamming_encode(MESSAGES)
    received[:, bit] ^= 1
    assert np.array_equal(codes.hamming_decode(received), MESSAGES)


def test_all_128_cases_in_one_go():
    """Same coverage as the parametrised test, kept as an explicit count."""
    checked = 0
    transmitted = codes.hamming_encode(MESSAGES)
    assert np.array_equal(codes.hamming_decode(transmitted), MESSAGES)
    checked += len(MESSAGES)
    for bit in range(7):
        received = transmitted.copy()
        received[:, bit] ^= 1
        assert np.array_equal(codes.hamming_decode(received), MESSAGES)
        checked += len(MESSAGES)
    assert checked == 128


@pytest.mark.parametrize("i,j", list(itertools.combinations(range(7), 2)))
def test_double_error_always_produces_a_wrong_message(i, j):
    received = codes.hamming_encode(MESSAGES)
    received[:, i] ^= 1
    received[:, j] ^= 1
    decoded = codes.hamming_decode(received)
    assert not np.any(np.all(decoded == MESSAGES, axis=1))


def test_syndrome_is_zero_only_without_error():
    assert np.all(codes.hamming_syndrome(codes.hamming_encode(MESSAGES)) == 0)


def test_corrected_codeword_equals_transmitted():
    """Checking only the 4 decoded bits is not enough.

    A decoder that flips the wrong *parity* bit still returns the right
    message, so a message-only assertion would not notice.  This test was
    added after a mutation check showed exactly that blind spot.
    """
    transmitted = codes.hamming_encode(MESSAGES)
    assert np.array_equal(codes.hamming_correct(transmitted), transmitted)
    for bit in range(7):
        received = transmitted.copy()
        received[:, bit] ^= 1
        assert np.array_equal(codes.hamming_correct(received), transmitted)


# ============================================================================
# Repetition code
# ============================================================================
def test_repetition_error_free():
    assert np.array_equal(
        codes.repetition_decode(codes.repetition_encode(MESSAGES)), MESSAGES
    )


def test_repetition_corrects_one_error():
    received = codes.repetition_encode(MESSAGES)
    for bit in range(12):
        damaged = received.copy()
        damaged[:, bit] ^= 1
        assert np.array_equal(codes.repetition_decode(damaged), MESSAGES)


def test_repetition_fails_on_two_errors_in_the_same_triple():
    received = codes.repetition_encode(MESSAGES)
    for triple in range(4):
        damaged = received.copy()
        damaged[:, 3 * triple] ^= 1
        damaged[:, 3 * triple + 1] ^= 1
        assert not np.any(np.all(codes.repetition_decode(damaged) == MESSAGES, axis=1))


# ============================================================================
# Simulation against the closed form
# ============================================================================
@pytest.mark.parametrize("scheme", codes.SCHEME_ORDER)
def test_simulation_matches_closed_form(scheme):
    p, frames = 0.10, 60_000
    row = simulate.simulate_point(p, scheme, seed=0, n_frames=frames)

    closed = {
        "uncoded": theory.fer_uncoded,
        "hamming": theory.fer_hamming,
        "repetition": theory.fer_repetition,
    }[scheme](p)

    # five standard errors, plus a small absolute floor
    sigma = np.sqrt(closed * (1 - closed) / frames)
    assert abs(row["fer"] - closed) < 5 * sigma + 1e-3


def test_interleaver_round_trip():
    from itc import channel

    rng = np.random.default_rng(0)
    frames = rng.integers(0, 2, size=(320, 7))
    stream, shape = channel.interleave(frames, depth=16)
    assert np.array_equal(channel.deinterleave(stream, shape), frames)


def test_interleaver_spreads_a_burst():
    """A burst of 7 consecutive errors hits one codeword, or seven, depending
    on the interleaver -- this is the mechanism the extension relies on."""
    from itc import channel

    frames = np.zeros((16, 7), dtype=np.int64)
    stream, shape = channel.interleave(frames, depth=16)
    stream[:7] = 1                              # seven consecutive flips
    damaged = channel.deinterleave(stream, shape)
    assert damaged.sum(axis=1).max() == 1       # at most one flip per frame

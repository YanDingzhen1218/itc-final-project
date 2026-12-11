"""Course project 3: how reliable can short-packet communication be?

The package is a small, reproducible simulation laboratory for three
transmission schemes over a binary symmetric channel (BSC):

======  =========  =====  ======
scheme  full name   k      n
======  =========  =====  ======
uncoded  none        4      4
hamming  Hamming(7,4) 4      7
repetition 3-fold    4     12
======  =========  =====  ======

Modules
-------
codes     block encoders/decoders (vectorised, operate on batches of frames)
channel   BSC and a two-state Gilbert-Elliott burst channel, plus interleaving
theory    closed-form frame error rates and BSC capacity
simulate  Monte-Carlo drivers that produce the result tables
plots     figure generation (requires matplotlib; not imported by default)

Submodules are deliberately **not** imported here, so that ``itc.codes`` and
``itc.simulate`` can be used with NumPy alone.  Import the plotting helpers
explicitly (``from itc import plots``) when matplotlib is available.

Everything is deterministic given the seeds in ``itc.simulate``.
"""

__version__ = "0.1.0"

# Project 3 — How reliable can short-packet communication be?

A small, reproducible simulation study of three transmission schemes for the
same **4-bit** information frame over a binary symmetric channel (BSC):

| scheme | full name | k | n | rate $R=k/n$ |
|---|---|---|---|---|
| `uncoded` | no coding | 4 | 4 | 1.000 |
| `hamming` | Hamming(7,4), single-error correction | 4 | 7 | 0.571 |
| `repetition` | 3-fold repetition, majority vote | 4 | 12 | 0.333 |

The main metric is the **frame error rate (FER)**: a frame fails if at least
one of its four decoded information bits is wrong.

Two experiments:

1. **Baseline (Part A).** FER versus channel quality for the three schemes,
   checked against the closed-form expressions, plus the BSC capacity
   comparison.
2. **Extension (Part B).** The same average flip rate, but with errors that
   arrive in bursts (Gilbert–Elliott channel), with and without a block
   interleaver.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m pytest -q          # 44 checks, including the 128 required cases
python -m experiments.run_all
```

`python -m experiments.run_all` regenerates every CSV under `results/raw/`
and every figure under `results/figures/` (PDF for the report, PNG for quick
viewing). It takes about **6 seconds** on a laptop. For a smoke test:

```bash
python -m experiments.run_all --quick
```

The smoke test writes to `results/raw/quick/` and `results/figures/quick/`,
so it never overwrites the results used in the report.

### If `ModuleNotFoundError` appears

The commands above must run inside the virtual environment (or against an
interpreter that has `requirements.txt` installed). Check which interpreter is
active with:

```bash
python -c "import sys; print(sys.executable)"
```

The package is split so that the simulation core needs only **NumPy**:
`itc.codes`, `itc.channel`, `itc.theory` and `itc.simulate` import without
pandas or matplotlib. Pandas is needed for the result tables and matplotlib
for the figures, both only when `experiments.run_all` is called.

## Reproducibility

* Random seeds are fixed: `SEEDS = (0, 1, 2)` in `itc/simulate.py`.
* Each `(p, scheme, seed)` cell uses an independent, order-independent
  generator derived from `SeedSequence([seed, tag, ...])`, so results do not
  depend on the order in which the cells are run.
* Information bits are shared across schemes for a given seed (**common
  random numbers**), which reduces comparison noise; noise realisations are
  independent.
* 200,000 frames per cell, raised to 400,000 for `p <= 0.02` where the FER
  is tiny. The burst experiment uses 200,000 frames and runs three independent
  channel sequences, because frame errors are correlated under bursts and a
  single sequence would understate the uncertainty.
* Result tables store the number of frames and the number of failed frames,
  not just the ratio, so intervals can be recomputed.
* Figures are **byte-identical** across runs: the PDF timestamp metadata is
  cleared in `plots._save`, so re-running does not create spurious diffs.

## Conventions

* **FER** is counted per frame (any of the 4 decoded bits wrong), never per bit.
* Error bars are **95% Wilson score intervals**. A normal approximation is not
  used because the FER can be as small as `1.2e-3`, where the normal interval
  would extend below zero.
* The closed-form Hamming FER is **exact** for this decoder: syndrome decoding
  returns the right message if and only if the error pattern has weight 0 or 1.
  This is proved in `theory.fer_hamming` and checked exhaustively in
  `tests/test_codes.py`. A systematic gap between simulation and the closed
  form therefore indicates a bug, not a "finite-size effect".
* The interleaver is a **block interleaver of depth 16 frames**: frames are
  written in rows and read out in columns, so bits that are adjacent in the
  transmitted stream belong to different codewords. Cost: one group of 16
  frames must be buffered, i.e. about `16 x 7 = 112` channel uses of latency.
* The burst channel shares **one error sequence** between the interleaved and
  non-interleaved conditions; only the order of the transmitted bits changes.
  The BSC reference is matched to the **realised** flip rate of that same
  sequence, so the marginal error rate is identical across the three
  conditions.

### Gilbert–Elliott parameters

| parameter | value | meaning |
|---|---|---|
| `p_good` | 0.001 | flip probability in the good state |
| `p_bad` | 0.30 | flip probability in the bad state |
| `p_gb` | 0.02 | probability of leaving the good state per bit |
| `p_bg` | 0.25 | probability of leaving the bad state per bit |
| stationary bad state | 0.074 | `p_gb / (p_gb + p_bg)` |
| mean good run | 50 bits | `1 / p_gb` |
| mean bad run | 4 bits | `1 / p_bg` |
| mean error rate | 0.0231 | mixture of the two states |

## Results

FER pooled over the three seeds (1,200,000 frames at `p <= 0.02`,
600,000 otherwise):

| p | uncoded | Hamming(7,4) | repetition |
|---|---|---|---|
| 0.01 | 0.03935 | 0.00209 | 0.00120 |
| 0.02 | 0.07762 | 0.00783 | 0.00473 |
| 0.05 | 0.18559 | 0.04433 | 0.02838 |
| 0.08 | 0.28377 | 0.10224 | 0.07046 |
| 0.10 | 0.34434 | 0.15043 | 0.10766 |
| 0.15 | 0.47845 | 0.28382 | 0.22119 |
| 0.20 | 0.59045 | 0.42338 | 0.35572 |

Burst experiment, 200,000 frames x 3 sequences per cell, average flip rate `p = 0.023`:

| condition | uncoded | Hamming(7,4) | repetition |
|---|---|---|---|
| BSC, matched rate | 0.0893 | 0.0102 | 0.0063 |
| bursts, no interleaving | 0.0702 | 0.0382 | 0.0418 |
| bursts + interleaving | 0.0887 | 0.0105 | 0.0065 |

Three observations worth writing up:

1. **Repetition always has the lowest FER, but it is the least efficient.**
   At `p = 0.10` it uses 12 channel uses for 0.108, while Hamming uses 7 for
   0.150. On a per-channel-use basis Hamming is the better trade.
2. **Bursts hurt the two coded schemes by a factor of 3–6**, because a burst
   places several errors inside one codeword and defeats single-error
   correction or a majority vote. Interleaving restores almost exactly the
   BSC behaviour.
3. **Bursts slightly *help* the uncoded scheme** (0.0893 to 0.0702): with the
   same average flip rate, clustering errors into fewer frames reduces the
   probability that a given frame is hit at all. A "fair" comparison has to
   fix the average rate, which is exactly what the experiment does.

## Figures

| file | content | suggested report section |
|---|---|---|
| `fig1_fer_vs_p` | FER versus `p`, log scale, 95% CI | Results |
| `fig2_analytic_vs_sim` | simulation against closed forms, one panel per scheme | Results / validation |
| `fig3_fer_vs_rate` | FER against code rate at `p = 0.10` | Results / trade-off |
| `fig4_capacity` | `C(p) = 1 - h2(p)` with the three code rates | Discussion |
| `fig5_burst` | BSC vs bursts vs bursts + interleaving | Extension |

Note from `fig4`: at `p = 0.10`, `C = 0.531 < R_Hamming = 0.571`. The code
rate is above capacity, so the 0.150 FER of Hamming(7,4) is not an
implementation artifact; it follows from the information-theoretic limit for
long codes. At `p = 0.05`, `C = 0.714 > 0.571`, so the same code operates
inside the capacity region.

## Layout

```
project3/
├── itc/                 # importable package
│   ├── codes.py         # Hamming(7,4) and repetition codecs
│   ├── channel.py       # BSC, Gilbert-Elliott, block interleaver
│   ├── theory.py        # closed-form FER, capacity, Wilson interval
│   ├── simulate.py      # Monte-Carlo drivers
│   └── plots.py         # five figures
├── experiments/
│   └── run_all.py       # one command regenerates everything
├── tests/
│   └── test_codes.py    # 44 checks incl. the 128 required cases
├── results/
│   ├── raw/             # baseline.csv, burst.csv, ...
│   └── figures/         # PDF + PNG
├── report/              # Chinese report (DOCX + PDF) and its build scripts
├── pyproject.toml
└── requirements.txt
```

## Limitations

* Only one channel model per experiment; the BSC and the two-state
  Gilbert–Elliott model are both memoryless or order-1, so the results say
  nothing about fading or interference.
* The frames are only 4 bits, so "short packet" here is the extreme case;
  the extension direction "longer packets" is not implemented yet.
* Single-error correction only: Hamming(7,4) cannot handle two errors, and
  the report should say so rather than presenting it as a general-purpose code.
* The interleaver depth is fixed at 16; no sweep over depth was performed, so
  the reported recovery is not necessarily optimal.

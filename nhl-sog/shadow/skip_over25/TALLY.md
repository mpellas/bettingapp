# Paper shadow: majority list minus OVER 2.5 sides

Paper only, forward from 20261130. Majority list = 4+ of 7 on the window sheets, deduped to the earliest pass, price = posted Fliff price when captured else DK list price (same as majority/grade_majority.py). Graded from free NHL.com boxscores. Built by /workspace/nhl-sog/challenger_v3/forward_v3.py; not a rule change; goal ~100 graded sides.
Updated 2026-12-24 23:41 PT.

## Running tally (same dates, all three lists)

| list                         |   graded | W-L     |   units |   in_band_graded | in_band_W-L   |   in_band_units |   void |   pending |
|:-----------------------------|---------:|:--------|--------:|-----------------:|:--------------|----------------:|-------:|----------:|
| majority (baseline, 4+ of 7) |     1163 | 616-547 |  -56.94 |              801 | 387-414       |          -55.18 |      3 |         0 |
| skip_over25                  |      936 | 505-431 |  -47.39 |              600 | 292-308       |          -45.72 |      3 |         0 |
| skip_home_under              |      853 | 453-400 |  -37.08 |              594 | 285-309       |          -42.48 |      3 |         0 |

## By day

|     date |   W |   L |   units |   cum_units |
|---------:|----:|----:|--------:|------------:|
| 20261130 |  20 |  18 |   -1.92 |       -1.92 |
| 20261201 |  39 |  28 |    1.71 |       -0.21 |
| 20261202 |   6 |  10 |   -5.84 |       -6.05 |
| 20261203 |  14 |  12 |   -1.79 |       -7.84 |
| 20261204 |   8 |   3 |    3.5  |       -4.34 |
| 20261205 |  29 |  13 |    7.51 |        3.17 |
| 20261206 |   9 |   9 |   -2.83 |        0.34 |
| 20261207 |   7 |   4 |    0.49 |        0.83 |
| 20261208 |  28 |  19 |    3.18 |        4.01 |
| 20261209 |  17 |   6 |    6.16 |       10.17 |
| 20261210 |  40 |  33 |   -1.84 |        8.33 |
| 20261211 |  15 |  10 |    1.76 |       10.09 |
| 20261212 |  45 |  39 |   -3    |        7.09 |
| 20261213 |   2 |   3 |   -1.7  |        5.39 |
| 20261214 |   9 |  22 |  -14.84 |       -9.45 |
| 20261215 |  39 |  39 |   -9.73 |      -19.18 |
| 20261216 |  13 |  15 |   -5.47 |      -24.65 |
| 20261217 |  34 |  25 |    2.39 |      -22.26 |
| 20261218 |  31 |  20 |    4.07 |      -18.19 |
| 20261219 |  27 |  31 |   -9.69 |      -27.88 |
| 20261220 |  25 |  20 |   -2.15 |      -30.03 |
| 20261221 |   9 |  15 |   -9.61 |      -39.64 |
| 20261222 |  39 |  37 |   -7.74 |      -47.38 |

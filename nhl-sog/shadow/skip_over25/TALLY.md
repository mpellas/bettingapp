# Paper shadow: majority list minus OVER 2.5 sides

Paper only, forward from 20261130. Majority list = 4+ of 7 on the window sheets, deduped to the earliest pass, price = posted Fliff price when captured else DK list price (same as majority/grade_majority.py). Graded from free NHL.com boxscores. Built by /workspace/nhl-sog/challenger_v3/forward_v3.py; not a rule change; goal ~100 graded sides.
Updated 2026-12-13 23:39 PT.

## Running tally (same dates, all three lists)

| list                         |   graded | W-L     |   units |   in_band_graded | in_band_W-L   |   in_band_units |   void |   pending |
|:-----------------------------|---------:|:--------|--------:|-----------------:|:--------------|----------------:|-------:|----------:|
| majority (baseline, 4+ of 7) |      595 | 328-267 |   -7.52 |              402 | 204-198       |           -9.71 |      2 |         0 |
| skip_over25                  |      486 | 280-206 |    7.01 |              306 | 165-141       |            6.43 |      2 |         0 |
| skip_home_under              |      433 | 236-197 |   -9.73 |              294 | 145-149       |          -13.99 |      2 |         0 |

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
| 20261212 |  46 |  38 |   -1.37 |        8.72 |
| 20261213 |   2 |   3 |   -1.7  |        7.02 |

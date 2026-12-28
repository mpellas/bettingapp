# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-09 23:46 PT. Graded player-lines: 177

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 177 |    0.6683 |  0.2376 |      49 | 31-18     |       13.82 |      38 | 25-13     |       13.91 |
| A         | 177 |    0.6719 |  0.2393 |      58 | 39-19     |       20.03 |      45 | 28-17     |       13.17 |
| R         | 177 |    0.6686 |  0.2378 |      34 | 21-13     |        8.66 |      24 | 16-8      |        8.74 |
| RS        | 177 |    0.669  |  0.2381 |      29 | 18-11     |        7.77 |      19 | 13-6      |        8.09 |
| RSP       | 177 |    0.6688 |  0.238  |      27 | 17-10     |        7.92 |      20 | 13-7      |        7.14 |
| v4        | 177 |    0.6701 |  0.2386 |      36 | 25-11     |       15.21 |      22 | 15-7      |       10.16 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |       9 | 4-5   |   -2.42 |
| 5+ of 7              | champ   | model does not beat price |      17 | 11-6  |    1.66 |
| 5+ of 7              | v4      | model beats price         |       9 | 4-5   |   -2.5  |
| 5+ of 7              | v4      | model does not beat price |      17 | 11-6  |    1.74 |
| 4 of 7 (logged only) | champ   | model beats price         |      39 | 25-14 |    9.6  |
| 4 of 7 (logged only) | champ   | model does not beat price |      34 | 24-10 |    6.6  |
| 4 of 7 (logged only) | v4      | model beats price         |      30 | 20-10 |    9.85 |
| 4 of 7 (logged only) | v4      | model does not beat price |      43 | 29-14 |    6.35 |
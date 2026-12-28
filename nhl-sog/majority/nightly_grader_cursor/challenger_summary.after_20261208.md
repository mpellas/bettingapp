# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-08 23:40 PT. Graded player-lines: 130

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 130 |    0.6709 |  0.2389 |      39 | 24-15     |       10.07 |      30 | 20-10     |       11.57 |
| A         | 130 |    0.6756 |  0.2411 |      46 | 30-16     |       15.31 |      38 | 24-14     |       12.11 |
| R         | 130 |    0.6718 |  0.2393 |      27 | 16-11     |        5.32 |      20 | 13-7      |        6.35 |
| RS        | 130 |    0.6717 |  0.2393 |      22 | 13-9      |        4.43 |      15 | 10-5      |        5.7  |
| RSP       | 130 |    0.6705 |  0.2388 |      21 | 13-8      |        5.73 |      15 | 10-5      |        5.75 |
| v4        | 130 |    0.6717 |  0.2393 |      29 | 20-9      |       11.87 |      19 | 13-6      |        8.46 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |       7 | 3-4   |   -2.11 |
| 5+ of 7              | champ   | model does not beat price |      14 | 9-5   |    1.3  |
| 5+ of 7              | v4      | model beats price         |       8 | 4-4   |   -1.5  |
| 5+ of 7              | v4      | model does not beat price |      13 | 8-5   |    0.69 |
| 4 of 7 (logged only) | champ   | model beats price         |      31 | 19-12 |    7.03 |
| 4 of 7 (logged only) | champ   | model does not beat price |      22 | 15-7  |    3.42 |
| 4 of 7 (logged only) | v4      | model beats price         |      25 | 16-9  |    7.83 |
| 4 of 7 (logged only) | v4      | model does not beat price |      28 | 18-10 |    2.61 |
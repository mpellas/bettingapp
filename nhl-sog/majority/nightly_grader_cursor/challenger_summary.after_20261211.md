# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-11 23:38 PT. Graded player-lines: 413

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 413 |    0.6803 |  0.2435 |     110 | 65-45     |       20.62 |      85 | 51-34     |       20.23 |
| A         | 413 |    0.6819 |  0.2443 |     128 | 73-55     |       18.72 |     100 | 56-44     |       15.72 |
| R         | 413 |    0.6797 |  0.2433 |      90 | 56-34     |       22.13 |      62 | 39-23     |       18    |
| RS        | 413 |    0.6807 |  0.2438 |      80 | 48-32     |       16.45 |      54 | 34-20     |       16.54 |
| RSP       | 413 |    0.6804 |  0.2436 |      79 | 48-31     |       17.72 |      51 | 32-19     |       15.14 |
| v4        | 413 |    0.6806 |  0.2438 |      86 | 51-35     |       18.76 |      57 | 35-22     |       17.09 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |      26 | 14-12 |   -0.23 |
| 5+ of 7              | champ   | model does not beat price |      34 | 18-16 |   -4.06 |
| 5+ of 7              | v4      | model beats price         |      25 | 14-11 |    0.44 |
| 5+ of 7              | v4      | model does not beat price |      35 | 18-17 |   -4.74 |
| 4 of 7 (logged only) | champ   | model beats price         |      79 | 49-30 |   13.42 |
| 4 of 7 (logged only) | champ   | model does not beat price |      75 | 46-29 |    5.61 |
| 4 of 7 (logged only) | v4      | model beats price         |      65 | 39-26 |   10.13 |
| 4 of 7 (logged only) | v4      | model does not beat price |      89 | 56-33 |    8.9  |
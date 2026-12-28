# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-10 23:43 PT. Graded player-lines: 351

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 351 |    0.679  |  0.2429 |      95 | 57-38     |       19.6  |      72 | 45-27     |       20.67 |
| A         | 351 |    0.6803 |  0.2435 |     113 | 67-46     |       21.49 |      88 | 50-38     |       15.49 |
| R         | 351 |    0.6794 |  0.2431 |      73 | 45-28     |       17.38 |      51 | 33-18     |       16.09 |
| RS        | 351 |    0.6802 |  0.2435 |      64 | 38-26     |       12.47 |      43 | 28-15     |       14.63 |
| RSP       | 351 |    0.6795 |  0.2432 |      64 | 39-25     |       14.51 |      41 | 27-14     |       14.43 |
| v4        | 351 |    0.6795 |  0.2432 |      74 | 46-28     |       20.23 |      48 | 31-17     |       17.56 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |      16 | 6-10  |   -5.42 |
| 5+ of 7              | champ   | model does not beat price |      27 | 16-11 |   -0.14 |
| 5+ of 7              | v4      | model beats price         |      14 | 6-8   |   -3.75 |
| 5+ of 7              | v4      | model does not beat price |      29 | 16-13 |   -1.82 |
| 4 of 7 (logged only) | champ   | model beats price         |      70 | 43-27 |   11.09 |
| 4 of 7 (logged only) | champ   | model does not beat price |      69 | 43-26 |    6.07 |
| 4 of 7 (logged only) | v4      | model beats price         |      58 | 35-23 |    9.34 |
| 4 of 7 (logged only) | v4      | model does not beat price |      81 | 51-30 |    7.82 |
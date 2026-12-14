# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-13 23:41 PT. Graded player-lines: 607

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 607 |    0.6785 |  0.2427 |     151 | 91-60     |       28.67 |     113 | 67-46     |       23.72 |
| A         | 607 |    0.6799 |  0.2434 |     177 | 100-77    |       19.81 |     135 | 75-60     |       16.67 |
| R         | 607 |    0.6794 |  0.2432 |     123 | 75-48     |       25.81 |      83 | 52-31     |       22.58 |
| RS        | 607 |    0.6801 |  0.2435 |     113 | 68-45     |       21.56 |      75 | 46-29     |       18.77 |
| RSP       | 607 |    0.6796 |  0.2433 |     112 | 70-42     |       25.98 |      72 | 44-28     |       17.03 |
| v4        | 607 |    0.6795 |  0.2432 |     119 | 72-47     |       25.08 |      76 | 46-30     |       19.3  |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |      39 | 25-14 |    5.86 |
| 5+ of 7              | champ   | model does not beat price |      45 | 25-20 |   -1.51 |
| 5+ of 7              | v4      | model beats price         |      37 | 24-13 |    5.28 |
| 5+ of 7              | v4      | model does not beat price |      47 | 26-21 |   -0.93 |
| 4 of 7 (logged only) | champ   | model beats price         |     106 | 63-43 |   12.02 |
| 4 of 7 (logged only) | champ   | model does not beat price |     117 | 62-55 |   -7.35 |
| 4 of 7 (logged only) | v4      | model beats price         |      91 | 52-39 |    8.9  |
| 4 of 7 (logged only) | v4      | model does not beat price |     132 | 73-59 |   -4.23 |
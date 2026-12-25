# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-16 23:40 PT. Graded player-lines: 926

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 926 |    0.6851 |  0.246  |     224 | 130-94    |       30.55 |     163 | 93-70     |       24.94 |
| A         | 926 |    0.6862 |  0.2465 |     261 | 144-117   |       19.12 |     186 | 101-85    |       16.09 |
| R         | 926 |    0.6854 |  0.2461 |     189 | 107-82    |       21.5  |     120 | 70-50     |       21.97 |
| RS        | 926 |    0.6849 |  0.2459 |     177 | 99-78     |       17.23 |     112 | 63-49     |       15.8  |
| RSP       | 926 |    0.6843 |  0.2456 |     175 | 100-75    |       21.18 |     113 | 62-51     |       12.07 |
| v4        | 926 |    0.684  |  0.2455 |     176 | 101-75    |       24.48 |     114 | 63-51     |       15.29 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L     |   units |
|:---------------------|:--------|:--------------------------|--------:|:--------|--------:|
| 5+ of 7              | champ   | model beats price         |      56 | 37-19   |    9.5  |
| 5+ of 7              | champ   | model does not beat price |      75 | 39-36   |   -6.94 |
| 5+ of 7              | v4      | model beats price         |      52 | 33-19   |    5.97 |
| 5+ of 7              | v4      | model does not beat price |      79 | 43-36   |   -3.41 |
| 4 of 7 (logged only) | champ   | model beats price         |     158 | 87-71   |    3.97 |
| 4 of 7 (logged only) | champ   | model does not beat price |     184 | 86-98   |  -31.69 |
| 4 of 7 (logged only) | v4      | model beats price         |     129 | 72-57   |    7.55 |
| 4 of 7 (logged only) | v4      | model does not beat price |     213 | 101-112 |  -35.26 |
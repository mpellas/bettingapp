# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-14 23:45 PT. Graded player-lines: 678

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 678 |    0.6839 |  0.2454 |     163 | 95-68     |       24.12 |     121 | 68-53     |       17.63 |
| A         | 678 |    0.6852 |  0.246  |     196 | 108-88    |       15.81 |     143 | 76-67     |       10.54 |
| R         | 678 |    0.6848 |  0.2458 |     135 | 78-57     |       19.55 |      90 | 53-37     |       17.49 |
| RS        | 678 |    0.6852 |  0.246  |     124 | 71-53     |       16.31 |      82 | 47-35     |       13.67 |
| RSP       | 678 |    0.6847 |  0.2458 |     122 | 72-50     |       19.89 |      80 | 46-34     |       12.94 |
| v4        | 678 |    0.6843 |  0.2456 |     129 | 74-55     |       18.98 |      84 | 47-37     |       13.21 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |      41 | 26-15 |    5.73 |
| 5+ of 7              | champ   | model does not beat price |      49 | 26-23 |   -3.77 |
| 5+ of 7              | v4      | model beats price         |      39 | 24-15 |    3.28 |
| 5+ of 7              | v4      | model does not beat price |      51 | 28-23 |   -1.32 |
| 4 of 7 (logged only) | champ   | model beats price         |     118 | 64-54 |    2.14 |
| 4 of 7 (logged only) | champ   | model does not beat price |     132 | 68-64 |  -11.58 |
| 4 of 7 (logged only) | v4      | model beats price         |     100 | 53-47 |    2.01 |
| 4 of 7 (logged only) | v4      | model does not beat price |     150 | 79-71 |  -11.46 |
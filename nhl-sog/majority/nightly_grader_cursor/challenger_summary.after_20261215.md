# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-15 23:45 PT. Graded player-lines: 853

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 853 |    0.6839 |  0.2454 |     204 | 120-84    |       31.35 |     150 | 87-63     |       26.23 |
| A         | 853 |    0.6849 |  0.2458 |     243 | 136-107   |       22    |     172 | 95-77     |       18.52 |
| R         | 853 |    0.6847 |  0.2458 |     170 | 98-72     |       23.13 |     110 | 65-45     |       21.94 |
| RS        | 853 |    0.6843 |  0.2456 |     158 | 90-68     |       18.86 |     101 | 58-43     |       16.78 |
| RSP       | 853 |    0.6836 |  0.2453 |     155 | 91-64     |       23.81 |     101 | 57-44     |       14.05 |
| v4        | 853 |    0.6832 |  0.2451 |     157 | 91-66     |       24.2  |     103 | 58-45     |       16.27 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L    |   units |
|:---------------------|:--------|:--------------------------|--------:|:-------|--------:|
| 5+ of 7              | champ   | model beats price         |      51 | 32-19  |    5.53 |
| 5+ of 7              | champ   | model does not beat price |      71 | 37-34  |   -6.26 |
| 5+ of 7              | v4      | model beats price         |      48 | 29-19  |    2.56 |
| 5+ of 7              | v4      | model does not beat price |      74 | 40-34  |   -3.28 |
| 4 of 7 (logged only) | champ   | model beats price         |     150 | 84-66  |    6.58 |
| 4 of 7 (logged only) | champ   | model does not beat price |     167 | 78-89  |  -28.55 |
| 4 of 7 (logged only) | v4      | model beats price         |     121 | 68-53  |    8.32 |
| 4 of 7 (logged only) | v4      | model does not beat price |     196 | 94-102 |  -30.29 |
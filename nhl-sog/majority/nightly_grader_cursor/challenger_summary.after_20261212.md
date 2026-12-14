# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-12 23:40 PT. Graded player-lines: 589

| variant   |   n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 589 |    0.6785 |  0.2427 |     148 | 89-59     |       27.61 |     112 | 66-46     |       22.37 |
| A         | 589 |    0.6798 |  0.2433 |     174 | 99-75     |       21.1  |     135 | 75-60     |       16.67 |
| R         | 589 |    0.6794 |  0.2432 |     122 | 74-48     |       24.46 |      82 | 51-31     |       21.23 |
| RS        | 589 |    0.6801 |  0.2435 |     113 | 68-45     |       21.56 |      75 | 46-29     |       18.77 |
| RSP       | 589 |    0.6797 |  0.2433 |     112 | 70-42     |       25.98 |      72 | 44-28     |       17.03 |
| v4        | 589 |    0.6795 |  0.2432 |     119 | 72-47     |       25.08 |      76 | 46-30     |       19.3  |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L   |   units |
|:---------------------|:--------|:--------------------------|--------:|:------|--------:|
| 5+ of 7              | champ   | model beats price         |      38 | 24-14 |    5.25 |
| 5+ of 7              | champ   | model does not beat price |      43 | 24-19 |   -1.42 |
| 5+ of 7              | v4      | model beats price         |      36 | 23-13 |    4.68 |
| 5+ of 7              | v4      | model does not beat price |      45 | 25-20 |   -0.84 |
| 4 of 7 (logged only) | champ   | model beats price         |     105 | 62-43 |   10.67 |
| 4 of 7 (logged only) | champ   | model does not beat price |     113 | 61-52 |   -5.04 |
| 4 of 7 (logged only) | v4      | model beats price         |      90 | 51-39 |    7.55 |
| 4 of 7 (logged only) | v4      | model does not beat price |     128 | 72-56 |   -1.92 |
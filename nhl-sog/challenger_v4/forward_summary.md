# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-30 23:40 PT. Graded player-lines: 2294

| variant   |    n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|-----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 2294 |    0.6833 |  0.2451 |     579 | 306-273   |       24.13 |     435 | 229-206   |       29.24 |
| A         | 2294 |    0.685  |  0.2459 |     624 | 318-306   |       -2.68 |     460 | 233-227   |        6.26 |
| R         | 2294 |    0.6825 |  0.2447 |     510 | 267-243   |       17.08 |     352 | 188-164   |       29.85 |
| RS        | 2294 |    0.6824 |  0.2447 |     500 | 264-236   |       19.7  |     349 | 184-165   |       23.87 |
| RSP       | 2294 |    0.6827 |  0.2448 |     491 | 262-229   |       24.63 |     350 | 177-173   |        8.57 |
| v4        | 2294 |    0.6828 |  0.2449 |     474 | 251-223   |       22.43 |     326 | 165-161   |       12.05 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L     |   units |
|:---------------------|:--------|:--------------------------|--------:|:--------|--------:|
| 5+ of 7              | champ   | model beats price         |     158 | 94-64   |    8.59 |
| 5+ of 7              | champ   | model does not beat price |     174 | 100-74  |   -0.54 |
| 5+ of 7              | v4      | model beats price         |     153 | 91-62   |    6.84 |
| 5+ of 7              | v4      | model does not beat price |     179 | 103-76  |    1.2  |
| 4 of 7 (logged only) | champ   | model beats price         |     406 | 225-181 |   10.99 |
| 4 of 7 (logged only) | champ   | model does not beat price |     458 | 223-235 |  -61.14 |
| 4 of 7 (logged only) | v4      | model beats price         |     344 | 190-154 |   12.15 |
| 4 of 7 (logged only) | v4      | model does not beat price |     520 | 258-262 |  -62.29 |
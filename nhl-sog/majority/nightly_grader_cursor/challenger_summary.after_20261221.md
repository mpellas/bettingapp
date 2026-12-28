# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-21 23:43 PT. Graded player-lines: 1505

| variant   |    n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|-----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 1505 |    0.6847 |  0.2457 |     368 | 199-169   |       22.31 |     269 | 147-122   |       27.43 |
| A         | 1505 |    0.6861 |  0.2464 |     409 | 216-193   |       11.17 |     295 | 155-140   |       14.03 |
| R         | 1505 |    0.6846 |  0.2457 |     321 | 170-151   |       13.86 |     218 | 118-100   |       21.24 |
| RS        | 1505 |    0.6838 |  0.2453 |     311 | 166-145   |       13.75 |     208 | 111-97    |       15.92 |
| RSP       | 1505 |    0.6839 |  0.2453 |     305 | 165-140   |       18.95 |     209 | 111-98    |       14.63 |
| v4        | 1505 |    0.6839 |  0.2454 |     294 | 162-132   |       26.22 |     202 | 108-94    |       18.52 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L     |   units |
|:---------------------|:--------|:--------------------------|--------:|:--------|--------:|
| 5+ of 7              | champ   | model beats price         |     104 | 63-41   |    7.22 |
| 5+ of 7              | champ   | model does not beat price |     116 | 59-57   |  -13.78 |
| 5+ of 7              | v4      | model beats price         |      95 | 55-40   |    1    |
| 5+ of 7              | v4      | model does not beat price |     125 | 67-58   |   -7.56 |
| 4 of 7 (logged only) | champ   | model beats price         |     256 | 143-113 |   11.55 |
| 4 of 7 (logged only) | champ   | model does not beat price |     296 | 145-151 |  -37.97 |
| 4 of 7 (logged only) | v4      | model beats price         |     214 | 119-95  |   11.88 |
| 4 of 7 (logged only) | v4      | model does not beat price |     338 | 169-169 |  -38.3  |
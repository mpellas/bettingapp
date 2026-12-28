# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-23 23:48 PT. Graded player-lines: 1686

| variant   |    n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|-----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 1686 |    0.6837 |  0.2453 |     423 | 228-195   |       24.61 |     312 | 170-142   |       30.79 |
| A         | 1686 |    0.6851 |  0.2459 |     465 | 245-220   |       11.88 |     341 | 177-164   |       11.54 |
| R         | 1686 |    0.6837 |  0.2453 |     369 | 194-175   |       12.87 |     250 | 134-116   |       21.4  |
| RS        | 1686 |    0.6829 |  0.2449 |     359 | 192-167   |       16.64 |     243 | 129-114   |       16.73 |
| RSP       | 1686 |    0.683  |  0.2449 |     350 | 189-161   |       20.84 |     242 | 127-115   |       13.67 |
| v4        | 1686 |    0.683  |  0.245  |     336 | 183-153   |       25.34 |     232 | 122-110   |       16.31 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L     |   units |
|:---------------------|:--------|:--------------------------|--------:|:--------|--------:|
| 5+ of 7              | champ   | model beats price         |     116 | 70-46   |    7.77 |
| 5+ of 7              | champ   | model does not beat price |     131 | 69-62   |  -10.02 |
| 5+ of 7              | v4      | model beats price         |     108 | 62-46   |    0.86 |
| 5+ of 7              | v4      | model does not beat price |     139 | 77-62   |   -3.11 |
| 4 of 7 (logged only) | champ   | model beats price         |     290 | 160-130 |    7.8  |
| 4 of 7 (logged only) | champ   | model does not beat price |     333 | 162-171 |  -44.37 |
| 4 of 7 (logged only) | v4      | model beats price         |     241 | 134-107 |   11.72 |
| 4 of 7 (logged only) | v4      | model does not beat price |     382 | 188-194 |  -48.29 |
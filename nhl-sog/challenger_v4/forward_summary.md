# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-26 23:46 PT. Graded player-lines: 1839

| variant   |    n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|-----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 1839 |    0.6846 |  0.2457 |     471 | 249-222   |       18.4  |     349 | 185-164   |       24.09 |
| A         | 1839 |    0.6862 |  0.2465 |     508 | 263-245   |        4.54 |     378 | 192-186   |        4.48 |
| R         | 1839 |    0.6845 |  0.2457 |     410 | 214-196   |       12.03 |     280 | 149-131   |       21.98 |
| RS        | 1839 |    0.6839 |  0.2454 |     398 | 212-186   |       17.75 |     274 | 145-129   |       18.13 |
| RSP       | 1839 |    0.684  |  0.2455 |     388 | 208-180   |       20.99 |     270 | 139-131   |       10.39 |
| v4        | 1839 |    0.6841 |  0.2455 |     376 | 201-175   |       21.2  |     259 | 134-125   |       14.17 |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L     |   units |
|:---------------------|:--------|:--------------------------|--------:|:--------|--------:|
| 5+ of 7              | champ   | model beats price         |     128 | 79-49   |   12.31 |
| 5+ of 7              | champ   | model does not beat price |     138 | 74-64   |   -8.99 |
| 5+ of 7              | v4      | model beats price         |     120 | 71-49   |    5.31 |
| 5+ of 7              | v4      | model does not beat price |     146 | 82-64   |   -1.99 |
| 4 of 7 (logged only) | champ   | model beats price         |     318 | 172-146 |    0.93 |
| 4 of 7 (logged only) | champ   | model does not beat price |     362 | 176-186 |  -47.93 |
| 4 of 7 (logged only) | v4      | model beats price         |     265 | 144-121 |    4.7  |
| 4 of 7 (logged only) | v4      | model does not beat price |     415 | 204-211 |  -51.7  |
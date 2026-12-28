# challenger v4 forward summary (PAPER ONLY, dates >= 20261207)
Updated 2026-12-17 23:42 PT. Graded player-lines: 1054

| variant   |    n |   logloss |   brier |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|-----:|----------:|--------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 1054 |    0.6838 |  0.2453 |     251 | 146-105   |       34.05 |     180 | 104-76    |       29.04 |
| A         | 1054 |    0.6852 |  0.2459 |     289 | 160-129   |       21.26 |     205 | 111-94    |       16.22 |
| R         | 1054 |    0.6844 |  0.2456 |     215 | 121-94    |       22.8  |     139 | 80-59     |       23.09 |
| RS        | 1054 |    0.6839 |  0.2454 |     204 | 114-90    |       18.55 |     129 | 72-57     |       16.18 |
| RSP       | 1054 |    0.6836 |  0.2452 |     199 | 113-86    |       21.63 |     128 | 70-58     |       12.64 |
| v4        | 1054 |    0.6834 |  0.2451 |     195 | 112-83    |       25.73 |     127 | 69-58     |       13.7  |

In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group.

## Forward majority sides split by whether the model beats the posted price

| list                 | model   | split                     |   sides | W-L     |   units |
|:---------------------|:--------|:--------------------------|--------:|:--------|--------:|
| 5+ of 7              | champ   | model beats price         |      65 | 44-21   |   12.05 |
| 5+ of 7              | champ   | model does not beat price |      80 | 43-37   |   -4.86 |
| 5+ of 7              | v4      | model beats price         |      58 | 38-20   |    8.39 |
| 5+ of 7              | v4      | model does not beat price |      87 | 49-38   |   -1.19 |
| 4 of 7 (logged only) | champ   | model beats price         |     185 | 102-83  |    5.15 |
| 4 of 7 (logged only) | champ   | model does not beat price |     212 | 100-112 |  -34.28 |
| 4 of 7 (logged only) | v4      | model beats price         |     149 | 82-67   |    6.72 |
| 4 of 7 (logged only) | v4      | model does not beat price |     248 | 120-128 |  -35.85 |
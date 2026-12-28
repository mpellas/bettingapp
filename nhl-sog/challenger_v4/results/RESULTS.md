# challenger v4: IN-SAMPLE sanity backtest (paper only)

Evaluation dates 2026-11-05..2026-12-05, walk-forward fits (train 2026-10-11 .. day before). **IN-SAMPLE for design choices; forward rows from 2026-12-07 are the only test.**

## 1. Every skater-game, synthetic lines 1.5/2.5/3.5 (mu_A >= 0.9), logloss / Brier (lower is better)

| subset              |     n |   champ_logloss |   champ_brier |   A_logloss |   A_brier |   R_logloss |   R_brier |   RS_logloss |   RS_brier |   RSP_logloss |   RSP_brier |   v4_logloss |   v4_brier |
|:--------------------|------:|----------------:|--------------:|------------:|----------:|------------:|----------:|-------------:|-----------:|--------------:|------------:|-------------:|-----------:|
| all synthetic lines | 19395 |          0.4942 |        0.1634 |      0.4948 |    0.1636 |      0.4939 |    0.1634 |       0.4935 |     0.1632 |        0.4934 |      0.1632 |       0.4933 |     0.1632 |
| line 1.5            |  6465 |          0.6413 |        0.225  |      0.6423 |    0.2254 |      0.6414 |    0.2251 |       0.6409 |     0.2249 |        0.6409 |      0.2249 |       0.6408 |     0.2248 |
| line 2.5            |  6465 |          0.5193 |        0.171  |      0.52   |    0.1711 |      0.5188 |    0.1708 |       0.5184 |     0.1707 |        0.5183 |      0.1707 |       0.518  |     0.1706 |
| line 3.5            |  6465 |          0.3219 |        0.0942 |      0.3221 |    0.0941 |      0.3214 |    0.0942 |       0.3211 |     0.0942 |        0.3211 |      0.0941 |       0.321  |     0.0941 |
| slot changed rows   |  4041 |          0.4906 |        0.1618 |      0.4918 |    0.1621 |      0.4895 |    0.1615 |       0.4876 |     0.1609 |        0.4875 |      0.1609 |       0.4872 |     0.1608 |
| Nov 5-19            |  9273 |          0.4886 |        0.1611 |      0.4897 |    0.1614 |      0.488  |    0.1609 |       0.4867 |     0.1605 |        0.4866 |      0.1605 |       0.4868 |     0.1605 |
| Nov 20-Dec 5        | 10122 |          0.4992 |        0.1655 |      0.4995 |    0.1655 |      0.4993 |    0.1656 |       0.4997 |     0.1658 |        0.4996 |      0.1658 |       0.4992 |     0.1656 |

## 2. Graded DK-line rows (v3-style flat 1u in-band bets: nv5 = side edge >= 5 pts vs no-vig, ev5 = EV >= 5%)

| variant   |    n |   logloss |   nv5_n | nv5_W-L   |   nv5_units |   ev5_n | ev5_W-L   |   ev5_units |
|:----------|-----:|----------:|--------:|:----------|------------:|--------:|:----------|------------:|
| champ     | 1721 |    0.6875 |     447 | 227-220   |      -10.71 |     322 | 163-159   |       -0.09 |
| A         | 1721 |    0.6877 |     485 | 240-245   |      -22.25 |     369 | 182-187   |      -10.54 |
| R         | 1721 |    0.6878 |     391 | 198-193   |      -10.13 |     261 | 130-131   |       -4.42 |
| RS        | 1721 |    0.6857 |     394 | 209-185   |        7.27 |     274 | 144-130   |        9.13 |
| RSP       | 1721 |    0.6857 |     392 | 206-186   |        4.94 |     278 | 145-133   |        7.82 |
| v4        | 1721 |    0.6854 |     374 | 195-179   |        2.82 |     269 | 146-123   |       18.14 |

## 3. Majority sides (ledger), by whether the model's probability beats the posted price

| list    | model   | split                                   |   sides | W-L     |   units |
|:--------|:--------|:----------------------------------------|--------:|:--------|--------:|
| 5+ of 7 | champ   | model beats price (p_side > break-even) |     186 | 104-82  |   -2.74 |
| 5+ of 7 | champ   | model does not beat price               |     186 | 102-84  |   -3.46 |
| 5+ of 7 | v4      | model beats price (p_side > break-even) |     178 | 105-73  |    9.31 |
| 5+ of 7 | v4      | model does not beat price               |     194 | 101-93  |  -15.5  |
| 4 of 7  | champ   | model beats price (p_side > break-even) |     438 | 225-213 |  -25.64 |
| 4 of 7  | champ   | model does not beat price               |     457 | 223-234 |  -59.99 |
| 4 of 7  | v4      | model beats price (p_side > break-even) |     386 | 203-183 |   -8.33 |
| 4 of 7  | v4      | model does not beat price               |     509 | 245-264 |  -77.3  |

Latest-date fitted coefficients: stage1 {'b0': 0.048, 'x_r10': 0.063, 'x_r5': -0.065, 'x_cs': 0.055}; stage2 {'line_up': 0.076, 'line_down': -0.05, 'pp_gain': 0.053, 'pp_loss': -0.012}; stage3 (a,b,c) [-0.032, 0.966, 0.003].

# Challenger shadow track

Challenger `3386583f18` (features: 29, groups ['shrink'], trees 856, k 16.20, trained through 2026-10-16) vs champion `c3ab760178` vs DraftKings no-vig.
Scored slates: 20261017 onward (see challenger/PREREG_3386583f18.md).

Rows: 3988 OK lines with a challenger prediction (250 games, 38 slates); 3 OK lines had no challenger prediction; 0 predictions were produced late (inputs cut at the prior day, so not leaky); 100 flagged stale inputs. 94 rows marked excluded_pre_noon (puck drop before 12:00 PM PT; same rule as grade_report.py).

| model | log-loss | Brier | log-loss minus market | lean z-CLV | lean hit vs implied |
|---|---|---|---|---|---|
| DK no-vig | 0.6838 | 0.2454 | – | – | – |
| champion c3ab760178 | 0.6856 | 0.2462 | +0.0018 [-0.0016, +0.0052] | +0.0072 [+0.0048, +0.0093] | 0.517 vs 0.506 |
| challenger 3386583f18 | 0.6852 | 0.2460 | +0.0014 [-0.0020, +0.0045] | +0.0076 [+0.0052, +0.0099] | 0.516 vs 0.506 |

**Primary 1 (log-loss, challenger - champion):** -0.0004 [-0.0017, +0.0008] over 250 games. Pass needs the upper bound < 0.
**Primary 2 (lean z-CLV, challenger - champion):** +0.0004 [-0.0009, +0.0017]. Pass needs the lower bound > 0.
Window/decision rules: see the prereg. Fewer than 300 lines or 60 games = INCONCLUSIVE, report only.

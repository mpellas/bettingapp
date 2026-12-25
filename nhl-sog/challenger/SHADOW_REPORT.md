# Challenger shadow track

Challenger `3386583f18` (features: 29, groups ['shrink'], trees 856, k 16.20, trained through 2026-10-16) vs champion `c3ab760178` vs DraftKings no-vig.
Scored slates: 20261017 onward (see challenger/PREREG_3386583f18.md).

Rows: 5072 OK lines with a challenger prediction (318 games, 47 slates); 3 OK lines had no challenger prediction; 0 predictions were produced late (inputs cut at the prior day, so not leaky); 854 flagged stale inputs. 94 rows marked excluded_pre_noon (puck drop before 12:00 PM PT; same rule as grade_report.py).

| model | log-loss | Brier | log-loss minus market | lean z-CLV | lean hit vs implied |
|---|---|---|---|---|---|
| DK no-vig | 0.6836 | 0.2452 | – | – | – |
| champion c3ab760178 | 0.6857 | 0.2463 | +0.0021 [-0.0009, +0.0050] | +0.0078 [+0.0058, +0.0098] | 0.513 vs 0.507 |
| challenger 3386583f18 | 0.6854 | 0.2461 | +0.0018 [-0.0010, +0.0045] | +0.0082 [+0.0062, +0.0102] | 0.514 vs 0.506 |

**Primary 1 (log-loss, challenger - champion):** -0.0003 [-0.0015, +0.0008] over 318 games. Pass needs the upper bound < 0.
**Primary 2 (lean z-CLV, challenger - champion):** +0.0004 [-0.0007, +0.0015]. Pass needs the lower bound > 0.
Window/decision rules: see the prereg. Fewer than 300 lines or 60 games = INCONCLUSIVE, report only.

# Challenger shadow track

Challenger `3386583f18` (features: 29, groups ['shrink'], trees 856, k 16.20, trained through 2026-10-16) vs champion `c3ab760178` vs DraftKings no-vig.
Scored slates: 20261017 onward (see challenger/PREREG_3386583f18.md).

Rows: 2338 OK lines with a challenger prediction (164 games, 25 slates); 3 OK lines had no challenger prediction; 0 predictions were produced late (inputs cut at the prior day, so not leaky); 22 flagged stale inputs. 94 rows marked excluded_pre_noon (puck drop before 12:00 PM PT; same rule as grade_report.py).

| model | log-loss | Brier | log-loss minus market | lean z-CLV | lean hit vs implied |
|---|---|---|---|---|---|
| DK no-vig | 0.6825 | 0.2447 | – | – | – |
| champion c3ab760178 | 0.6870 | 0.2469 | +0.0045 [-0.0003, +0.0090] | +0.0083 [+0.0054, +0.0110] | 0.512 vs 0.507 |
| challenger 3386583f18 | 0.6864 | 0.2466 | +0.0039 [-0.0004, +0.0081] | +0.0088 [+0.0058, +0.0118] | 0.508 vs 0.506 |

**Primary 1 (log-loss, challenger - champion):** -0.0006 [-0.0024, +0.0012] over 164 games. Pass needs the upper bound < 0.
**Primary 2 (lean z-CLV, challenger - champion):** +0.0005 [-0.0010, +0.0021]. Pass needs the lower bound > 0.
Window/decision rules: see the prereg. Fewer than 300 lines or 60 games = INCONCLUSIVE, report only.

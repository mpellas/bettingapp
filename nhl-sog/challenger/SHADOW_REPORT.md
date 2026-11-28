# Challenger shadow track

Challenger `3386583f18` (features: 29, groups ['shrink'], trees 856, k 16.20, trained through 2026-10-16) vs champion `c3ab760178` vs DraftKings no-vig.
Scored slates: 20261017 onward (see challenger/PREREG_3386583f18.md).

Rows: 2895 OK lines with a challenger prediction (180 games, 26 slates); 3 OK lines had no challenger prediction; 0 predictions were produced late (inputs cut at the prior day, so not leaky); 100 flagged stale inputs. 94 rows marked excluded_pre_noon (puck drop before 12:00 PM PT; same rule as grade_report.py).

| model | log-loss | Brier | log-loss minus market | lean z-CLV | lean hit vs implied |
|---|---|---|---|---|---|
| DK no-vig | 0.6830 | 0.2450 | – | – | – |
| champion c3ab760178 | 0.6869 | 0.2468 | +0.0040 [+0.0001, +0.0077] | +0.0071 [+0.0044, +0.0099] | 0.511 vs 0.507 |
| challenger 3386583f18 | 0.6861 | 0.2465 | +0.0031 [-0.0006, +0.0069] | +0.0079 [+0.0051, +0.0107] | 0.511 vs 0.506 |

**Primary 1 (log-loss, challenger - champion):** -0.0008 [-0.0023, +0.0007] over 180 games. Pass needs the upper bound < 0.
**Primary 2 (lean z-CLV, challenger - champion):** +0.0008 [-0.0008, +0.0024]. Pass needs the lower bound > 0.
Window/decision rules: see the prereg. Fewer than 300 lines or 60 games = INCONCLUSIVE, report only.

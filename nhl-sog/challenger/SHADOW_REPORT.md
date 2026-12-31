# Challenger shadow track

Challenger `3386583f18` (features: 29, groups ['shrink'], trees 856, k 16.20, trained through 2026-10-16) vs champion `c3ab760178` vs DraftKings no-vig.
Scored slates: 20261017 onward (see challenger/PREREG_3386583f18.md).

Rows: 5680 OK lines with a challenger prediction (358 games, 52 slates); 3 OK lines had no challenger prediction; 0 predictions were produced late (inputs cut at the prior day, so not leaky); 854 flagged stale inputs. 94 rows marked excluded_pre_noon (puck drop before 12:00 PM PT; same rule as grade_report.py).

| model | log-loss | Brier | log-loss minus market | lean z-CLV | lean hit vs implied |
|---|---|---|---|---|---|
| DK no-vig | 0.6834 | 0.2451 | – | – | – |
| champion c3ab760178 | 0.6852 | 0.2460 | +0.0018 [-0.0008, +0.0046] | +0.0078 [+0.0061, +0.0097] | 0.516 vs 0.507 |
| challenger 3386583f18 | 0.6848 | 0.2458 | +0.0015 [-0.0012, +0.0041] | +0.0084 [+0.0066, +0.0102] | 0.516 vs 0.506 |

**Primary 1 (log-loss, challenger - champion):** -0.0003 [-0.0015, +0.0008] over 358 games. Pass needs the upper bound < 0.
**Primary 2 (lean z-CLV, challenger - champion):** +0.0006 [-0.0005, +0.0017]. Pass needs the lower bound > 0.
Window/decision rules: see the prereg. Fewer than 300 lines or 60 games = INCONCLUSIVE, report only.

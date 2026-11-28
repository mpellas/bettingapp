# NFL game-totals (over/under) paper sidecar

Frozen Thu Nov 26, 2026 (America/Los_Angeles) as `nfl_totals_points_rating_v1`.
Paper only. Off the real card until about 100 forward in-band decided sides.

This sidecar does not touch `track.py`, `predict.py`, `prereg_2026_wk5-18_PUBLISHED_20261005.yaml`, `sidecars/spread_model/`, or any SOG logic. No `--rescore`, no Odds API, no Fliff, no invented or backfilled prices.

## Bottom line

**The model shows no edge out of sample.** Walk-forward calibration on prior seasons shrinks the rating total almost entirely onto the market line (w = 0 for every season 2017–2024, 0.056 for 2025, 0.062 frozen for 2026). On 2023–2025 it makes **zero** picks at edge floors 0.03, 0.05 and 0.07, and on the 2026 DK D replay its largest edge is 0.031. Expect the forward ledger to stay essentially empty. It's kept as a frozen, honest paper tracker, not a source of bets.

## What is frozen

- **Ratings:** weighted ridge points-for / points-against team ratings, plus home and indoor-stadium terms. Two rows per game (each team's points). Uses a 4-season lookback, a 365-day half-life and ridge 10, and is fit on **prior weeks only** (strictly `< week` in the same season, plus earlier seasons).
- **Shrink toward the line:** `mu = line + w·(raw − line)`. Both `w` (OLS through 0, clipped to [0, 1]) and `sigma` (clipped to [12, 16]) are calibrated on the previous 4 seasons' walk-forward predictions only. For 2026 that is w = 0.0619 and sigma = 13.01, from 2022–2025.
- **Probabilities:** `p_over = 1 − Φ((line − mu)/sigma)`. Under a continuous normal, pushes are ignored.
- **Pick rule:** at most one side per game, and only when all of these hold:
  - a locked D exists in `[kickoff−12h, kickoff−3h]`
  - both the over and the under have real captured DK prices (no-vig is taken from that pair)
  - `p_model − no-vig ≥ 0.05`
  - the price is −150 or better (plus prices are in)
- **No retroactive picks:** official forward picks start in 2026 week 12, and only for games whose D cutoff is at or after `2026-11-27T00:00Z` (Thu Nov 26, 4:00 PM PT). GB@LA, CHI@DET, PHI@DAL and KC@BUF in week 12 count as research.
- **Not used:** wind and temperature, because nflverse fills those in after the game.

Prereg: `prereg_2026_totals_PUBLISHED_20261126.yaml`
Config sha1 (`models/frozen_config.json`): `af26ffaf7f4a044e76c4f6633949b1931e98721c`

## How the spec was chosen (2010–2022 only; 2023+ never used)

I compared these on dev log-loss and Brier (prototypes are in `dev_notes/`):

| Spec (dev 2010–2022) | Brier | log-loss | Notes |
|---|---|---|---|
| Market line (p = 0.5 / no-vig) | 0.2500 | 0.6931 | baseline |
| League-average total, unshrunk | 0.2633 | 0.7218 | −3.8% ROI at 0.05 |
| Ratings, unshrunk (best: hl 224, ridge 10, indoor) | 0.2557 | 0.7049 | 1,666 picks, −2.1% ROI |
| **Ratings + prior-season shrink (frozen)** | **0.24972** | **0.69259** | 66 picks |
| Same with a bias term | 0.2501 | 0.6933 | rejected: it only re-learns the under lean |

## Backtest results (edge 0.05 unless noted; nflverse closing prices; units only where both odds exist)

| Period | W-L-P | Units | ROI | Hit vs BE | MAE model / Vegas | Brier model / market |
|---|---|---|---|---|---|---|
| Dev 2010–2022 | 35-29-2 | +5.62u | +8.5% | 54.7% vs 50.3% | 10.521 / 10.533 | 0.24972 / 0.25002 |
| OOS 2023–2025 | 0 picks | — | — | — | 10.119 / 10.121 | 0.24996 / 0.25009 |
| Holdout 2025 | 0 picks | — | — | — | 10.389 / 10.393 | 0.24989 / 0.25041 |
| 2019–2024 | 0 picks | — | — | — | 10.352 / 10.352 | 0.2500 / 0.24988 |
| 2026 DK D replay (wk 4–12, research) | 0 picks | — | — | — | 10.327 / 10.332 | 0.24989 / 0.24941 |

Edge sensitivity for dev:

| Edge floor | W-L-P | Units |
|---|---|---|
| 0.03 | 181-144-3 | +34.54u |
| 0.05 | 35-29-2 | +5.62u |
| 0.07 | 10-7-0 | +2.87u |

All dev picks fall in 2010–2016. OOS and holdout have 0 picks at every floor. The dev wins come from the years when prior-season calibration still gave the ratings some weight. Since about 2017, the market has absorbed that signal.

Files: `backtest/results.json`, `walkforward_2010_2025.csv`, `seasonal_walkforward.csv`, `raw_walkforward_predictions_2006_2025.csv`, `research_2026_replay*.csv`.

## Leakage checks (all pass)

- Every 2020+ score corrupted: the 2020 week-1 ratings don't change (diff 0.0).
- Every 2023 week ≥ 5 score corrupted, including same-week games: the 2023 week-5 fit doesn't change (diff 0.0), and the latest game used is 2023 week 4.
- All 345 weekly backtest fits, and the live fit, assert that the latest (season, week) used is earlier than the target week.
- Calibration for season S asserts it uses only seasons S−4 through S−1.
- The indoor flag uses only the stadium's roof history from earlier seasons. Retractable-roof open/closed status is a post-game value and isn't used.

## Forward commands

```
# write locked D picks (run after a game's D lock = kickoff − 3h, before kickoff)
.venv/bin/python sidecars/totals_model/grade_shadow.py --season 2026 --week 12 --picks-only
# write any missing locked picks + grade PENDING results (nflverse, else captured ESPN scoreboard marked final)
.venv/bin/python sidecars/totals_model/grade_shadow.py --season 2026 --week 12
# rebuild backtest + freeze (only if intentionally republishing)
.venv/bin/python sidecars/totals_model/train_and_backtest.py
```

Ledger: `shadow/forward_picks.csv`. Skip reasons: `shadow/forward_considered.csv`. Log: `shadow/forward_log.txt`. The grader exits 0 even on errors (the log has the reason). It refuses to write picks if `common.py`, `model.py` or `dlines.py` no longer match the frozen sha1.

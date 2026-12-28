# NFL point-spread paper sidecar

Frozen Tue Nov 24, 2026 (America/Los_Angeles) as `nfl_spread_power_rating_v1`.
Paper only. Off the real card until about 100 forward in-band decided sides.

This sidecar does not touch `track.py`, `predict.py`, `prereg_2026_wk5-18_PUBLISHED_20261005.yaml`, or the SOG logic. No `--rescore`, no Odds API, no invented or backfilled prices. `nfl_spread.csv` remains raw two-sided ATS data and is not this model's record.

## What is frozen

A leak-free Massey-style power rating (4-season lookback, 16-week half-life, ridge 3) predicts expected home margin from **prior weeks only** (no same-week results). That margin is compared to the market line; cover probability is a normal residual. The model picks **at most one side per game** when:

- a locked D snapshot exists in `[kickoff-12h, kickoff-3h]`
- both sides have a real captured DraftKings price (no-vig from those two prices)
- `p_model − no-vig ≥ 0.05`
- the price is not worse than −150 (plus prices are fine)

Grading is ATS at that D price. Push = 0u.

Prereg: `prereg_2026_spread_PUBLISHED_20261124.yaml`  
Config sha1 (`models/frozen_config.json`): `a40512f3393f8dc7de4f91d7314a5529a388d3a9`

`grade_shadow.py` will not write new picks if `common.py`, `model.py`, or `dlines.py` no longer match the prereg hashes.

## Backtests

Walk-forward units use nflverse closing prices only where both odds already exist. 2026 weeks 4–11 at captured DK D prices are a **labeled research backtest**, not card picks and not toward the 100-side bar.

See `backtest/results.json` and the CSVs beside it. Headline numbers (PT date of this run: Nov 24, 2026):

| Period | Record (W-L-P) | Units | ROI | Hit rate vs break-even |
|---|---|---|---|---|
| Walk-forward 2010–2022 | 860-826-36 | +5.94u | +0.34% | 51.01% vs 50.84% |
| Out of sample 2023–2025 | 218-237-9 | −36.52u | −7.87% | 47.91% vs 52.13% |
| Walk-forward 2010–2025 | 1078-1063-45 | −30.59u | −1.40% | 50.35% vs 51.12% |
| Research 2026 wk 4–11 official (stale D skipped) | 9-27-1 | −18.55u | −50.14% | 25.00% vs 52.34% |

The holdout and the small 2026 research sample do **not** show a durable edge. That is why this stays off the real card until the forward bar is met.

## Forward picks (week 12 on)

```
.venv/bin/python sidecars/spread_model/grade_shadow.py --season 2026 --week 12
.venv/bin/python sidecars/spread_model/grade_shadow.py --season 2026 --week 12 --picks-only
```

Picks are decided at **D**, once `now ≥ kickoff − 3 hours`. A pick is never rewritten; only a PENDING result is filled when the game is final. Ledger: `shadow/forward_picks.csv`. Skip reasons: `shadow/forward_considered.csv`.

The weekly hook at the end of `scripts/track_week.sh` grades results (and will write any pick that was not yet on the ledger, still using only the locked D file and prior-week ratings). That hook cannot change the yards-track exit status (`timeout` + `|| true`). Backup: `scripts/track_week.sh.bak_spread_model_20261124`.

### Pregame D picks for week 12

D is **not** locked yet as of Tue Nov 24, 2026, late afternoon PT. Week 12 actually starts **Wednesday** night, not Thursday:

| Game | Kickoff (America/Los_Angeles) | D locks |
|---|---|---|
| GB at LA | Wed Nov 25, 5:00 PM PT | Wed Nov 25, 2:00 PM PT |
| CHI at DET | Thu Nov 26, 10:00 AM PT | Thu Nov 26, 7:00 AM PT |
| PHI at DAL | Thu Nov 26, 1:30 PM PT | Thu Nov 26, 10:30 AM PT |
| KC at BUF | Thu Nov 26, 5:20 PM PT | Thu Nov 26, 2:20 PM PT |
| DEN at PIT | Fri Nov 27, 12:00 PM PT | Fri Nov 27, 9:00 AM PT |
| Sunday 10:00 AM PT window | Sun Nov 29, 10:00 AM PT | Sun Nov 29, 7:00 AM PT |
| Sunday late window | Sun Nov 29, 1:05–1:25 PM PT | Sun Nov 29, 10:05–10:25 AM PT |
| LV at CLE (SNF) | Sun Nov 29, 5:20 PM PT | Sun Nov 29, 2:20 PM PT |
| CAR at TB (MNF) | Mon Nov 30, 5:15 PM PT | Mon Nov 30, 2:15 PM PT |

To have a pick on file **before kickoff**, run `grade_shadow.py --season 2026 --week 12 --picks-only` after that game's D lock and before kickoff. Do **not** write the pick earlier: the official D line can still move until kickoff − 3 hours.

No new routine was created. The hook that should be added to an **existing** NFL pregame/capture pass (after `ops/ensure_capture.sh`, once D is locked) is:

```
.venv/bin/python sidecars/spread_model/grade_shadow.py --season 2026 --week 12 --picks-only
```

Natural places: the midweek / Thanksgiving night-game pregame capture, and a Sunday morning capture pass at or after 7:00 AM PT (the paused Sunday price-shop is not required). `ops/close_window_capture.sh` is later than D (it starts about 28 minutes before kickoff) but would still land the pick before kickoff as a safety net. If none of those gain this step, the first week-12 picks will be written when `track_week.sh --season 2026 --week 12` runs after the games — still valid paper, but not pregame.

## Commands

```
# train, walk-forward, research backtest, rewrite the freeze file (only if you intend to republish)
.venv/bin/python sidecars/spread_model/train_and_backtest.py

# forward picks / grading (safe to run anytime; no-ops until D is locked)
.venv/bin/python sidecars/spread_model/grade_shadow.py --season 2026 --week 12
```

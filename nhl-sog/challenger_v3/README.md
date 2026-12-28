# challenger_v3 — NHL SOG paper challenger (paper only)

Approved by yinzerduck in the Betting App room, Nov 29 2026 ("Yes"). Read-only on the champion c3ab760178:
it reuses the champion's own mu (logged in picks/ and graded/, or recomputed from the frozen model file for the
all-skater panel) and never retrains, re-locks, or edits a pinned file. No `--rescore`, no Odds API / Fliff credits,
no invented or backfilled prices, no retroactive picks. Real card and majority list rules are unchanged.

## Layers (each a separate variant so each step's effect is visible)
| variant | what it adds |
|---|---|
| champ | champion NB(mu, k=21.86) |
| A | mu x (league shots/team-game this season to date / league level of the seasons the player's prior games come from; 50% last 30 games, 50% career), clip 0.80-1.10 |
| A_Bnb | diagnostic: NB dispersion k refit separately for home and away |
| AB | A + Platt recalibration of P(X >= k) per home/away x threshold (k = 1..5), fit on every skater-game (Oct 11 on, mu >= 0.9) before the date |
| AC | A + per-arena (home team) shot-count factor on mu, residual ratio vs league, 2025-26 at weight 0.5, shrunk with 15 games of prior, clip 0.85-1.15 |
| ABC | A + C, then B refit on top |
| ABCD | ABC + Platt patch per line (1.5 / 2.5 / 3.5+) x model lean vs DK no-vig, fit on graded DK line rows before the date |
All fits are walk-forward: only data dated before the prediction date. Settings in config.json.

## Files
- v3core.py — layers. backtest_v3.py — history evaluation. forward_v3.py — nightly forward. run_nightly.sh — wrapper.
- raw/ — snapshot of every history input (panel with champion mu, slim history, graded OK rows, majority ledger, pass rows).
- results/ — RESULTS.md, metrics_graded.csv, calibration_graded_line_ha.csv, majority_calibration.csv, majority_kept.csv,
  majority_cal_line_side_ha.csv, graded_picks_line_side_ha.csv, graded_preds.csv, majority_preds.csv, params_by_date.jsonl.
- forward_log.csv, forward_summary.md, forward_tags.csv, forward_raw/ (scored rows + fitted params per date, box JSON) — written from 20261130.
- ../shadow/skip_over25/ and ../shadow/skip_home_under/ — graded_sides.csv + TALLY.md (forward from 20261130).

## Commands
    cd /workspace/nhl-sog
    python3 challenger_v3/backtest_v3.py              # snapshot inputs into raw/, then evaluate (uses the frozen model file read-only)
    python3 challenger_v3/backtest_v3.py --from-raw   # Tester1: rebuild results/ from raw/ only (no model, no network); deterministic
    challenger_v3/run_nightly.sh                       # nightly: every slate date from 20261130 through today PT
    challenger_v3/run_nightly.sh 20261130              # one date
    python3 challenger_v3/forward_v3.py --from-raw    # Tester1: regrade forward_log/shadows/tags from forward_raw/ (no network, no model)
    V3_TEST_DIR=/tmp/v3test V3_TEST_FROM=20261127 python3 challenger_v3/forward_v3.py 20261127 20261128   # dry test on past slates; writes only to /tmp

## Forward rules
- Rows: for each player-game, the latest in-window pass file picks/<date>_D_<HHMM>.csv that holds it; all its lines.
- A date's rows are scored once its games are final (home/away comes from the box score; DNP players use their last
  team before the date) and the probabilities are never recomputed. Grading columns refresh for 3 days (NHL box corrections).
- Shadows = majority list (4+ of 7, earliest pass, posted Fliff price else DK; same collect() as majority/grade_majority.py)
  minus OVER 2.5 sides / minus UNDER sides of home-team players (any line). Both TALLY.md files show the full majority
  list on the same dates for comparison. Target ~100 graded sides each before anyone reads anything into them.
- Network: api-web.nhle.com score + boxscore only. Idempotent (re-runs are byte-identical).

## Caveat
The layers were chosen after looking at the Nov 5-28 losses, so the history results are in-sample-ish for design
choices even though every parameter is fit walk-forward. Only forward rows (dates >= 20261130) count as a test.

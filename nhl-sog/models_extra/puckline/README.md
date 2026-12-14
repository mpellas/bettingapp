# NHL game puckline paper model (PAPER ONLY, set up 2026-12-04)

Never a real bet, off the SOG card. Rules: `RULES.md` (fixed before any pick was scored; do not edit, it is hashed).

- Frozen model: `puckline_home.txt`, `puckline_away.txt`, `features.json` (two Poisson LightGBM goal models, trained on
  2021-2025 only, all before 2026-11-23; identical to the files pinned in `models_extra/models/` by FREEZE_LOCK.json).
  `FROZEN.sha1` holds their sha1 plus RULES.md; every script refuses to run on a mismatch. No retraining planned.
- Pick rule: model P(side) vs DK no-vig P(side) (paired opposite side, same snapshot); edge >= 5 pts and price -150 or
  better; one pick per game (largest edge); units at the actual DK price.
- `rebuild_history.py` -> `rebuilt_picks.csv`, `rebuilt_summary.txt`: REBUILT record (not live, written after the
  fact) for games since 2026-11-23 using the graded D-window DK prices. Does not count toward the bar.
- `score_today.py YYYYMMDD` (PT date): pregame forward picks from the latest captured DK snapshot (tag D or C,
  captured before puck drop) for games not yet started. Writes `forward_picks.csv` (picks) and `forward_evals.csv`
  (every game evaluated, all sides, pick or not). First valid evaluation per game is final; never rewritten.
  Refuses started games. Test flags: `--asof ISO_UTC` (simulated clock), `--out DIR`, `--dry`.
- `grade.py`: fills PENDING results from `extra_markets/graded/nhl_puckline.csv`, computes forward W-L, units, ROI vs
  break-even, bar n/100, and replaces the `puckline` item in `models_extra/shadow/last_run.txt`. Called by
  `extra_markets/grade_extra_nhl.py` right after `grade_shadow.py` (which is hash-pinned and untouched).
- Prices are never invented or backfilled. A game with no DK pair (or no snapshot before the daily pass) is not scored.
- Limitation: with the single daily window pass, only games with a captured snapshot at that time get a forward
  evaluation; later games (5:00 PM PT and after) are not scored unless the script runs again before their start.
- Review bar: ~100 forward graded in-band picks. Judge by W-L and units at actual prices, not outcomes alone.

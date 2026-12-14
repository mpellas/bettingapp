# NHL total-saves PREGAME paper scorer (PAPER ONLY, set up 2026-12-05)

Never a real bet, off the SOG card. Rules: `RULES.md` (fixed before any pick was scored; hashed in `FROZEN.sha1`).

Why: `models_extra/grade_shadow.py` (frozen) scores the `saves` / `saves_bc` shadow models only after the game (its
features need the goalie's post-game row), so those ledger rows have written_before_start False and a goalie who did not
play never gets a side. This folder locks each side before puck drop.

- Model and side rule: the frozen `models_extra/models/saves.txt` + `saves.json`, `train_and_backtest.load_saves`,
  `prior_bias` and `attach_prices_and_pick`, called unchanged (see RULES.md). `saves_bc` = saves + prior-games bias.
  Neither knows who starts. Prices: latest captured DraftKings D snapshot (150-210 min out) already on the box. No
  Fliff / Odds API credits, no invented prices.
- Starter: Daily Faceoff + GameDay Tweets via Tester2's logger (`tester2-review/goalie_log_20261129/goalie_log.py
  snapshot`, run with `--out goalie_snap/` here). Confirmed -> scored; projected (all sources agree, no alternating /
  back-to-back flag) -> scored and labeled; anything else -> not scored. The starter only decides whether a line is
  scored; it never changes the side.
- `score_today.py YYYYMMDD` (PT date): refreshes the 2026 NHL stats (same free incremental refresh as grade_shadow),
  scores every not-started game that has a D snapshot, writes
  - `forward_picks.csv`: one row per model per side, with scored_utc, start_utc, written_before_start, starter_status
    (confirmed/projected), starter_sources, snapshot file, price, edge, in_band, result, units.
  - `forward_evals.csv`: every scored goalie-line (pick or not). A scored goalie-game is final, never rewritten.
  - `skipped_log.csv`: not scored and why (starter reasons, unknown team, no NHL id).
  - `goalie_snap/`: our own copy of each starter snapshot (raw pages + log) for audit.
  Idempotent. Test-only flags (need `--out`): `--asof ISO_UTC`, `--replay` (stats before the game date only),
  `--no-starter-filter`, `--starter-log`, `--no-fetch`, `--no-refresh`, `--dry`.
- `grade.py`: fills PENDING results from the real NHL goalie stats (`data/forward/goalie_all.pkl`, refreshed nightly by
  grade_shadow), cross-checks against the ESPN-graded nhl_saves.csv, prints one line and replaces the `saves pregame`
  item in `models_extra/shadow/last_run.txt`. Hooked into `extra_markets/grade_extra_nhl.py` right after the puckline
  step (original saved as `grade_extra_nhl.py.bak_saves_pregame_20261205`); that script runs nightly from
  `majority/grade_majority.py`.
- `validate.py [SCRATCH]`: replays every game since 2026-11-23 (stats before each game date + placeholder rows) and
  compares with `shadow/forward_picks.csv`; also checks the starter rule against Tester2's log. Scratch output only.
- Limitation: a game is scored only if a D snapshot exists when the script runs and the game has not started. With one
  daily pass, run it right after the pass's capture; games whose D window opens later are not scored.
- Review bar: ~100 forward graded in-band pregame sides per model. Judge by W-L and units at the locked price.

## Routine line (1:15 PM PT window pass, after the capture step)
    cd /workspace/nhl-sog && .venv/bin/python models_extra/saves_pregame/score_today.py $(TZ=America/Los_Angeles date +%Y%m%d)

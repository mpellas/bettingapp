# challenger_v4: NHL SOG paper challenger (PAPER ONLY, display/shadow only)

Approved by yinzerduck in the Betting App room, Dec 6 2026 ("Progress with all recommended updates"). Read-only on the frozen champion c3ab760178
(reuses the champion's own mu via challenger_v3/v3core.py, never retrains, re-locks or edits a pinned file). No `--rescore`, no Odds API / Fliff
credits, no backfilled prices/results, no retroactive picks. **Forward picks count from 2026-12-07 only.** Real card and majority rules unchanged.

## Layers (each a separate logged variant so each step's effect is visible)
| variant | adds |
|---|---|
| champ | champion NB(mu, k=21.86) |
| A | v3 layer A: league-level rescale (this season's league shots/team-game to date vs the level of the seasons the player's games come from; 31.6 in 2021-22 -> ~27.4 now), clip 0.80-1.10 |
| R | recency: ridge Poisson on log(mu_A): ln(r10/mu), ln(r5/mu), ln(season-to-date/mu) (Tester1's correction: weight recent + current season more) |
| RS | pregame ice time: today's DailyFaceoff line slot / PP unit (stored D snapshots) vs usual slot (mode of prior <=10 stored DFO slots, >=3 obs; else TOI rank in team roster; usual PP1 = PP1 in >=50% of stored slots else top-5 PP TOI). line_up, line_down, pp_gain, pp_loss |
| RSP | opponent D-unit (pairing) feature from free shift charts + play-by-play (oppd.py): ln(today's projected opp D unit shots-against rate / usual unit), ln(unit / league) |
| v4 | hot streak as its own input: logit P(X>=k) = a + b*logit(p) + c*(hits5_k/5 - p) on top of RSP (config use_pairing=true; set false to build v4 on RS) |
All fits are walk-forward, ridge-shrunk, 2026-27 games only (from 2026-10-11, the champion's out-of-sample period), dated strictly before the slate.

## Files
v4core.py (layers), oppd.py (opponent D feature), build_slots.py (stored DFO slots/D pairs from captures/ -> dfo_slots.csv, dfo_dpairs.csv),
pull_onice.py (free shift+PBP per game -> onice/<gameId>.csv), backtest_v4.py (IN-SAMPLE sanity check -> results/), forward_v4.py (nightly forward log),
run_nightly.sh, calibration_o25.py (report only), pairing_poc.py (single-game on-ice demo), config.json.
Forward outputs (created from 2026-12-07): forward_log.csv, forward_summary.md, forward_majority.csv, forward_raw/<date>/ (scored rows + fitted params, never recomputed).

## Nightly command (do NOT create routines here; the user will)
    cd /workspace/nhl-sog && challenger_v4/run_nightly.sh
Run after ensure_capture/fetch has refreshed data/s2026.pkl and the night's games are final (e.g. late night PT or next morning, same slot as challenger_v3/run_nightly.sh).
It pulls on-ice data for newly completed games, rebuilds dfo_slots.csv from captures/, scores each player-line once, grades finals, writes the summary. Idempotent.
One date: `challenger_v4/run_nightly.sh 20261207`. Regrade only, no network/model: `python3 challenger_v4/forward_v4.py --from-raw`.
Dry test on past slates, writes only to /tmp: `V4_TEST_DIR=/tmp/v4test V4_TEST_FROM=20261203 python3 challenger_v4/forward_v4.py 20261203 20261204 20261205`.

## Caveats
- The layers were chosen after looking at Nov 5-Dec 5 losses: backtest_v4.py is IN-SAMPLE for design. Only forward rows count (goal ~100 graded sides per bet group).
- ~9% of 2026-27 games (155, Oct 22-Nov 29 days) return empty shift charts from api.nhle.com; those games have no on-ice data (treated as missing, not invented).
- Slot (stage RS) and pairing (RSP) features are 0 / "unknown" for any game without a stored D snapshot with lineups.

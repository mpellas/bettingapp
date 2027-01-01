# PRE-REGISTRATION: assists/points paper test (market + defense, player model), paper only

Status: binding from the commit that adds this file to `main`. Requested by yinzerduck (Mike) on 2026-12-18 9:04 PM PT ("Build an assist/points paper test model").
This test never feeds the SOG card, sheets, gates, picks or bets.

## Why
The Dec 18 review found that DraftKings under-adjusts its assists and points O/U prices for how much the opponent gives up (Nov 16–Dec 18 lines; game-clustered 95% ranges).

- Measured by opponent expected goals against per game over its last 20 games (MoneyPuck), over hits beat the no-vig price by:
  - assists: +1.9 points per SD (+0.3 to +3.4);
  - points: +1.8 (0.0 to +3.6).
- DraftKings' price itself moved only about 0.6–0.8 points per SD.
- About 8 such inputs were tested, so this may be chance. No group of lines beat the vig.

## What is logged (every window pass, Total Points and Total Assists O/U pairs from the latest extra D snapshot)
- **DK:** the DraftKings no-vig P(over) at the D snapshot.
- **MD, market + defense:** `logit p = logit(DK) + b × z_xga`.
  - b = 0.1110 for points and 0.1258 for assists (logistic fit, 7,161 lines from 204 games, slates 20261116 to 20261217).
  - z_xga = (opponent expected goals against per game over its last 20 games before the slate − 3.1734) / 0.3513. MoneyPuck, all situations; fewer than 5 games means z = 0.
- **PL, player model:** `lam = rate60 × exp_toi / 60 × exp(c + d_gf × z_gf + d_xga × z_xga)`, with P(over) from a Poisson distribution.
  - rate60 is the player's assists (or goals + assists) per 60 from NHL boxscores. 2026-27 games count fully and 2025-26 games at half weight.
  - rate60 is shrunk with 4 hours at the 2025-26 league rate for his position and ice-time tier.
  - exp_toi is his mean TOI over his last 10 2026-27 games, and needs at least 3.
  - z_gf is his team's goals per game over its last 20 games.
  - Constants (Poisson fit on 15,741 skater-games, 2026-10-15 to 2026-12-17):
    - assists: c = 0.0041, d_gf = −0.0114, d_xga = 0.1095;
    - points: c = 0.0027, d_gf = −0.0075, d_xga = 0.1054.
  - K = 4 hours was picked among 2, 4, 6 and 10 by log-likelihood of actual outcomes on the fit rows, never against the market. The ice-time tiers were added after the 10-hour version ran about 2.5 points low on the players DraftKings lines.
- **PLB:** 0.25 × PL + 0.75 × DK.
- **Constants and pins:** all constants are in `config.json`. `FROZEN.sha1` pins `common_pt.py`, `fit_pt.py`, `score_pt.py`, `grade_pt.py`, `build_data_pt.py` and `config.json`, and the scorer refuses to run on any mismatch.
- **In-sample log loss** (fit lines, report only):

  | Market | DK | MD | PL | PLB |
  | --- | --- | --- | --- | --- |
  | Points | 0.67261 | 0.67150 | 0.67632 | 0.67250 |
  | Assists | 0.61541 | 0.61411 | 0.61563 | 0.61426 |

- **Dry run:** a replay of the Dec 10–17 passes (1,906 graded lines, 54 games) had MD − DK at +0.0010 (−0.0019 to +0.0037). That replay is a slice of the fit window, and it already shows how noisy this is.

## Data
- **`build_data_pt.py`** runs each morning before the first window pass. It refreshes:
  - `player_box.csv`, from NHL api-web boxscores, adding new games and re-pulling the last 3 days;
  - `data/mp_all_teams.csv`, an untracked cache of MoneyPuck game-by-game team data.
- **MoneyPuck credit:** data courtesy of MoneyPuck.com, used for non-commercial paper testing. The raw file is not committed. Only the per-line `opp_xga_r20` value goes into the log.
- **If MoneyPuck fails:** the previous file is kept, and with no file z_xga = 0. Those lines are still logged.
- **Results:** taken from `extra_markets/graded/nhl_points.csv` and `nhl_assists.csv`, using the "over" row of the same event, ESPN id and line. Voids are excluded. *(Amended 2027-01-01: results now come from NHL box scores; see the amendment below.)*

## Forward window
- **Start:** lines scored at or after 2026-12-19 4:00 AM PT that were written before puck drop.
- **End:** 6,000 graded lines from at least 200 games. If that isn't reached by the Jan 31, 2027 slate, the result is INCONCLUSIVE.
- **Interim looks:** `grade_pt.py` writes interim summaries; they are report only.

## Decision (at the window's end)
Comparisons use the mean per-line log loss difference on the same lines, with a game-clustered 95% bootstrap (2,000 draws, seed 5). "Beats" means the upper bound is below 0.

1. **Primary:** MD minus DK, points and assists pooled. If MD beats DK, DraftKings' assists/points prices under-adjust for opponent defense on fresh games.
2. **Secondary:**
   - MD minus DK for each market separately;
   - PL minus DK;
   - PLB minus DK.
3. **Paper bets (report only):** take the MD side when its probability exceeds the D price's implied probability (vig included) by at least 2 points, at −150 or better, 1 unit at the D price. Report W-L, units and ROI with a game-clustered 95% range.
4. **Real money:** any move to real bets needs yinzerduck's approval. The minimum bar is a passing primary and paper-bet ROI with a 95% lower bound above 0.

No changes mid-window. A bug gets a dated amendment in this file.

## Amendment 2027-01-01: results source

Approved by Mike in chat on 2027-01-01.

**Problem.** The results file (`extra_markets/graded/nhl_<market>.csv`) is built from the extra-market line captures, which are
not in git. After the move to the GitHub pipeline on Dec 31, the results for the Dec 19–30 slates existed only on the old
runner, so the pipeline's summary counted Dec 31 only (68 lines from 2 games instead of about 2,700).

**Change.** `grade_pt.py` now takes each line's result from NHL box scores: `player_box.csv` (goals and assists per skater-game
from api-web boxscores, refreshed each morning by `build_data_pt.py`, already part of this test), matched on the player's
NHL id (`nhl_id`) and the slate date as the game date (lines are scored on game day; a player plays at most one game a
date). points = goals + assists; assists = assists. A player with no box row did not play and has no result, as a void
did before. `--results extra` keeps the original source for comparison. Nothing else changes: the forward log, window,
models, comparisons, bootstrap, paper-bet rule and decision rules are as registered. Only `grade_pt.py` is re-pinned in
`FROZEN.sha1`: afb6d08f2d2baa9c78a8a421af63b2ff172741f2 -> afcb2cd42ff8468ac00f6e81c1010f1ec5d99eb1.

**Check.** On the old runner's own forward log through the Dec 30 slate, the new source gives 2,632 graded lines from 71
games (the old summary: 2,631 from 71). Every comparison matches to about four decimals (primary +0.00380 vs +0.00381;
95% range +0.00108 to +0.00676 vs +0.00107 to +0.00673), and the paper bets are identical (58 bets, 16 wins, −22.17u).
On Dec 31, where both sources exist, all 130 lines agree, and every matched player's team agrees with the log.


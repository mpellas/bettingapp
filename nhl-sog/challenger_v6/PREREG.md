# PRE-REGISTRATION: challenger v6 (v5-B + opponent shot blocking, plus a 25/75 DK blend), paper only

Status: binding from the commit that adds this file to `main`. Approved by yinzerduck (Mike) on 2026-12-18 in chat ("Add anything into the model that provides any value").
Champion `c3ab760178` and challenger v5 are unchanged. v6 reads v5's frozen helpers and constants but never changes them. It never feeds lists, sheets, gates, picks or bets.

## Why
The Dec 18 review tested every candidate input against the champion's 5,201 logged predictions (Oct 17–Dec 17):

- **Already in v5:** the shrink (slope 0.86) and team strength from the moneyline.
- **No value found:**
  - DailyFaceoff line slot and power-play unit;
  - game total, home/road and position;
  - MoneyPuck opponent shot attempts, unblocked attempts, expected goals, high-danger shots and 5v5 attempts per 60;
  - penalties taken or drawn;
  - the team's own attempts.
- **One addition with value:** opponent shot blocking. Using NHL boxscore blocks over the opponent's last 20 games, each +1 SD meant about 2.5% fewer shots than predicted (95% range −4.6% to −0.6%). That's one of about 10 inputs tested, so it may be chance. This test settles it.
- **Model plus market:** a 25% model / 75% DK no-vig mix had a slightly lower log loss than DK alone (−0.0008, range −0.0015 to 0.0000).

## Variants (constants frozen in `config.json`, fitted once by `fit_v6.py` on 2026-12-18)
- **v5_B:** challenger v5 variant B, unchanged (a = 0.3047, b = 0.8596, c = 0.3054, k = 21.8645).
- **v6:** `mu_v6 = mu_B × exp(−0.0236 × z)`, where `z = (opp_blocks − 13.934) / 1.509`.
  - `opp_blocks` is the opponent's mean blocked shots per game over its last 20 completed 2026 games before the slate date, taken from `team_blocks_2026.csv` (NHL api-web boxscores).
  - With fewer than 5 games, z = 0.
  - The opponent is found from the player's team in the D snapshot's DailyFaceoff lineup.
- **v6_blend:** `p = 0.25 × p_v6 + 0.75 × DK no-vig P(over)` at the pass's D line. The 0.25 weight is fixed from the Dec 18 review.
- P(over) uses the same NB formula and k as the champion and v5.

## Scoring
- `challenger_v6/score_v6.py <DATE> <HHMM>` runs inside every window pass as a non-fatal step, right after challenger v5.
- It appends to `challenger_v6/forward_log.csv`. The log is append-only, and the first write of a line wins.
- `build_blocks_v6.py` refreshes the blocks file each morning. It re-pulls the last 3 days so NHL corrections land.
- **Pinned in `FROZEN.sha1`:** `common_v6.py`, `fit_v6.py`, `score_v6.py`, `grade_v6.py`, `build_blocks_v6.py`, `config.json`, plus v5's `common_v5.py` and `config.json`.
- The scorer refuses to run on any hash mismatch.
- **Checked before locking:** on the Dec 18 passes, v6's v5_B probabilities and team win probabilities match v5's own log exactly (113 of 113 lines).

## Forward window
- **Start:** lines scored at or after 2026-12-19 4:00 AM PT, which is Saturday's first window pass.
- **Only lines written before puck drop count.**
- **Grading:** the champion's own grading (`graded/<slate>.csv`, status OK only).
- **End:** 1,500 graded lines from at least 100 games.
  - If that isn't reached by the Jan 31, 2027 slate, the result is INCONCLUSIVE.
  - Interim looks are report only.

## Decision (at the window's end)
Each comparison is the mean per-line log loss difference on the same lines, with a game-clustered 95% bootstrap interval (2,000 draws, seed 5). "Beats" means the upper bound is below 0.

1. **Primary:** v6 minus champion.
2. **Does blocking add anything:** v6 minus v5_B. If v6 doesn't beat v5_B, blocking is dropped, whatever the primary says.
3. **Market check:** v6_blend minus DK no-vig. If the blend beats DK, the model adds information beyond the market. Even then it isn't a betting signal by itself, since betting still needs prices that beat that fair line by more than the vig.

**What follows:**
- Promoting anything means a new champion recipe, which needs yinzerduck's approval and goes through `prereg/RETRAIN_PLAN_2026-27.md`.
- The betting bar is unchanged.
- No changes mid-window; a bug gets a dated amendment here.

## Amendment 2026-12-18 8:50 PM PT (live model change; scoring rules unchanged)
yinzerduck approved putting opponent blocking into the live model (`blocks_adj.py`, `models/blocks_adj.json`). From Dec 19 the pass file's `mu` is the blocking-adjusted live mean and the frozen LightGBM mean moves to `mu_raw`. The scorer now reads `mu_raw` when present (`getattr(r, 'mu_raw', r.mu)`), so "champion" here still means the frozen LightGBM c3ab760178 exactly as preregistered. Checked on the Dec 18 slate: p_champ and p_b identical to the logged values on all 113 matching lines. FROZEN.sha1 re-pinned for the scorer change only.

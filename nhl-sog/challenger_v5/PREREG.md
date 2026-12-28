# PRE-REGISTRATION: challenger v5 (shrink + team strength), paper only

Status: binding from the commit that adds this file to `main`. Approved by yinzerduck (Mike) on 2026-12-18 in chat ("yes - run that test this weekend").
Champion: `c3ab760178`, unchanged. v5 is a layer on top of the champion's mean. It never feeds lists, sheets, gates, picks or bets.

## Why
The Dec 18 review (5,201 logged champion predictions, Oct 17–Dec 17) found two gaps:

1. **The predictions are too spread out.**
   - Actual shots = 0.30 + 0.86 × predicted (95% range on the slope 0.77–0.94).
   - Low-mean players were under-predicted by 12%, and players predicted at 3+ shots were over-predicted by about 5%.
2. **Team strength is missing.**
   - Within the same game, favorites' players beat their predictions by about 8 points more than underdogs' players (+0.6 to +15.1, 151 games since Nov 22).

There was no drift: actual/predicted was 1.007 overall, and every month's range included 1.

## Variants (constants frozen in `config.json`, fitted once by `fit_v5.py` on 2026-12-18)
- **A (shrink):** `mu_A = 0.3047 + 0.8596 × mu_champion`.
- **B (shrink + team strength):** `mu_B = mu_A × exp(0.3054 × (team_win_p − 0.5))`.
  - `team_win_p` is the no-vig DraftKings moneyline for the player's team, taken from the latest D game-line snapshot captured at or before scoring.
  - The player's team comes from the DailyFaceoff lineup in the game's D snapshot.
  - If either is missing, B = A for that line.
- **Probabilities:** P(over) = 1 − NB.cdf(floor(line), k, k/(k+mu)), with the champion's k = 21.8645. That's the same formula as `predict.py`. With the champion's mean, the scorer reproduces logged `p_model_over` exactly.
- **Fit data:**
  - a and b: OLS on all 5,201 player-games (one line each) logged Oct 17–Dec 17.
  - c: one-parameter Poisson MLE with offset log(mu_A), on the 2,369 player-games that had a D moneyline (Nov 22–Dec 17).
  - Those games are in-sample and never count toward the result.

## Scoring
- `challenger_v5/score_v5.py <DATE> <HHMM>` runs inside every window pass, as a non-fatal step in `window_pass.sh` right after the champion's picks file is written.
- It reads only that pass's `picks/<DATE>_D_<HHMM>.csv`, the D snapshot and the D game lines.
- It appends to `challenger_v5/forward_log.csv`. The log is append-only, and the first write of a line wins.
- Each row records `scored_utc`, `start_utc` and `written_before_start`.
- **Files pinned in `FROZEN.sha1`:** `common_v5.py`, `fit_v5.py`, `score_v5.py`, `grade_v5.py`, `config.json`. `score_v5.py` refuses to run if any pin fails.

## Forward window
- **Start:** lines scored at or after 2026-12-18 1:00 PM PT (the first cloud-session window pass is 1:20 PM PT).
- **Only lines written before puck drop count.**
- **Grading:** the champion's own grading (`graded/<slate>.csv`, status OK only), so voids are identical.
- **End:** the window ends at 1,500 graded lines from at least 100 games.
  - If that isn't reached by the Jan 31, 2027 slate, the result is INCONCLUSIVE.
  - Weekend and other interim looks (`grade_v5.py` → `forward_summary.md`) are report only.

## Decision (at the window's end)
- **Primary:** mean per-line log loss of P(over at the DK line), B minus champion, on the same lines, with a game-clustered 95% bootstrap interval (2,000 draws, seed 5).
  - **B BEATS CHAMPION** if the upper bound is below 0.
- **Secondary:** A minus champion, judged the same way.
- **Market check (report only, decides nothing):** A and B minus DK no-vig. A result below DK with the upper bound under 0 would be the first evidence that any NHL SOG model beats DraftKings' price. It still wouldn't be a betting signal by itself.
- **What follows:**
  - Promoting B or A would mean a new champion recipe. That needs yinzerduck's approval and goes through the retrain plan's process (`prereg/RETRAIN_PLAN_2026-27.md`), as a challenger rather than a retrain.
  - Nothing here changes the betting bar, which is about 100 forward graded in-band sides judged at the real price.
- **No changes mid-window.** If a bug is found, it gets a dated amendment here, and lines scored before the fix are reported separately.

## Amendment 2026-12-18 8:50 PM PT (live model change; scoring rules unchanged)
yinzerduck approved putting opponent blocking into the live model (`blocks_adj.py`, `models/blocks_adj.json`). From Dec 19 the pass file's `mu` is the blocking-adjusted live mean and the frozen LightGBM mean moves to `mu_raw`. The scorer now reads `mu_raw` when present (`getattr(r, 'mu_raw', r.mu)`), so "champion" here still means the frozen LightGBM c3ab760178 exactly as preregistered. Checked on the Dec 18 slate: p_champ and p_b identical to the logged values on all 113 matching lines. FROZEN.sha1 re-pinned for the scorer change only.

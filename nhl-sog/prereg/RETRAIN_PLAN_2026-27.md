# PRE-REGISTRATION: scheduled retraining of the NHL SOG champion, 2026-27

Status: binding from the commit that adds this file to `main`. Approved by yinzerduck (Mike), 2026-12-14.
Scope: the NHL SOG champion only. It does not cover the extra models (points, saves, puckline), the challengers, or NFL.
Any change to this plan is a new dated version, and a change can only take effect before the retrain it affects.

## Why
- **The champion already sees new games.** All 26 of `c3ab760178`'s inputs are rolling stats: the player's last 5, 10 and 30 games, career, rest, the opponent's last 20 and the team's last 20. Each night's games change the next day's predictions with no retraining.
- **Retraining only changes the weights.** The weights were fit on 231,750 skater-games through 2026-10-10.
- **It isn't drifting.**
  - Predicted over rate vs actual: 47.4% vs 46.9% (Oct 17–Nov 15) and 48.3% vs 48.3% (Nov 16–Dec 13).
  - This season had added about 19,000 skater-games by Dec 13, so a retrain now would barely move it.
- **The rule:** retrain on a fixed schedule, test the result as a candidate, and never retrain because of results.

## The recipe (copied from the champion; nothing else changes)
- **Code:** `features.py` and `freeze.py` exactly as pinned in `FREEZE_LOCK.json`.
- **Features:** the same 26 features.
- **Rows:** skater-games with `n_prior >= 5`.
- **LightGBM params:** `{"objective": "poisson", "learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 200, "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1, "verbose": -1, "seed": 7}`.
- **Trees:** 1,067, the same count as the champion: `python3 freeze.py 1067`.
- **Dispersion k:** fit in-sample, the way `freeze.py` already does it.
- **Data:** every regular-season game (`gameTypeId=2`, as `fetch.py` pulls it) from `data/s*.pkl`, through the cutoff date and nothing after it.
- Changing features, params, the tree count or the k method is a challenger, not a retrain. It needs its own prereg, like `challenger/PREREG_3386583f18.md`.
- If another model has been promoted to champion by the cutoff date, this plan applies to that model, using its own frozen recipe.

## Schedule (the only two retrains this season)

| Retrain | Data cutoff | Train on | Forward window |
| --- | --- | --- | --- |
| R1, mid-season | games through Sun Jan 31, 2027 | Mon Feb 1, 2027 | slates from Tue Feb 2, 2027 |
| R2, off-season | the last 2026-27 regular-season game | within 14 days of that game, before the 2027-28 opener | the first slates of 2027-28 |

- **No other retrains.** A losing stretch, a winning stretch, or an interesting result is not a reason to retrain.
- **Fixing bad data:**
  - If the training data for R1 or R2 is found wrong before the window's first graded slate, rerun that same retrain on corrected data and write down why.
  - After that slate the window stands as it is.

## How each retrain is run (it never touches the live champion)
1. **Refresh the data.** Run the normal nightly refresh, then check it's complete: every regular-season game through the cutoff is present, with at least 30 skater rows per game. If games are missing, stop and fix the data before training.
2. **Train in a scratch copy, never in `nhl-sog` itself.** `freeze.py` overwrites `models/CURRENT`.
   - `cp -a nhl-sog /workspace/retrain_<YYYYMMDD>`
   - In the copy, drop rows after the cutoff from `data/s2026.pkl` (one pandas filter), and record the sha1 of every `data/s*.pkl` used.
   - In the copy, run `python3 verify_freeze.py` (it must print ok), then `python3 freeze.py 1067`.
3. **File the candidate.** Copy `models/model_<hash>.txt` and `.json` from the scratch copy into `nhl-sog/retrain/<R1|R2>/`.
   - Write `CANDIDATE.md` with: hash, model-file sha1, `trained_through` (must equal the cutoff), rows, k, tree count, and the data sha1s.
   - `models/CURRENT` in `nhl-sog` stays `c3ab760178`.
   - A rerun of `freeze.py` can differ in the last float digits (multithreading). The file written on retrain day is the pinned artifact.
4. **Check the scorer.** The candidate is scored by `retrain/score_candidate.py`, which must be written and sha1-pinned before Jan 31, 2027. Before first use it must pass this check:
   - Pointed at `c3ab760178`, it reproduces the champion's logged `mu` within 1% on at least 99% of the lines in the Nov 30–Dec 13, 2026 D files.
   - That's the same check the Dec 14 review ran, which got 1,125 of 1,133.
   - It cuts history at games before the slate date. A late run is labeled late but isn't leaky.

## Forward window (the test)
- **Lines:** exactly the champion's D file for each slate (`picks/<date>_D.csv`).
- **Grading:** the champion's graded file (`graded/<date>.csv`, status OK only), with the same voids.
- **Separation:** the candidate never feeds the lists, sheets, picks or bets during the window.
- **Length:**
  - The window runs until 1,000 OK lines from at least 60 games are graded.
  - R1: if that isn't reached by Wed Mar 31, 2027, the result is INCONCLUSIVE.
  - R2: the deadline is Nov 30, 2027, also INCONCLUSIVE if missed.
- **Interim looks:** report only. They change nothing.

## Decision (at the window's end)
- **Primary:** mean per-line log loss of P(over at the DK line), candidate minus champion, on the same lines.
- **Calibration guard:** the candidate's mean P(over) over the window must be within 2.0 points of the actual over rate.
- **PROMOTE-ELIGIBLE** if the primary is at or below 0 and the calibration guard passes.
  - A tie goes to the candidate. Both models share one recipe, so the candidate only adds data.
  - The window is there to catch a broken or worse refit, not to prove an improvement.
- **KEEP the champion** if the primary is above 0, the guard fails, or the window is INCONCLUSIVE.
- **Report only, never part of the decision:**
  - each model's log loss and Brier score minus DK no-vig, with game-clustered 95% intervals;
  - lean-side W-L and units at 5+ point edges in band;
  - D→C z-CLV, which is noisy while close captures fail.
  - *(Added 2027-01-01, report only, approved by the owner in chat:)* calibration by line slot: each model's mean predicted shots vs actual for DailyFaceoff lines 1–4 and pairs 1–3 (`ev_base` in each pass's GATE file), with game-clustered 95% intervals. The champion ran about 4.5% high on bottom-six forwards through Dec 31 (z −1.5; IDEAS row 41).
- **Promoting:**
  - Needs yinzerduck's approval.
  - Copy the candidate's model files into `models/` and point `models/CURRENT` at the new hash.
  - Re-lock with `python3 verify_freeze.py lock "promote retrain <R1|R2> <hash>"` and add a NOTES.md entry.

## What promotion does not do
- **It doesn't make anything bettable.** Promotion only changes which model drives the paper lists.
- **The betting bar is unchanged:** the existing review bars still apply before any real money (about 100 forward graded in-band sides, judged by W-L and units at the real price).
- **Retraining isn't expected to create an edge.** The champion's accuracy currently matches DraftKings' no-vig price (Oct 17–Dec 13 Brier difference +0.0006, range −0.0010 to +0.0023).

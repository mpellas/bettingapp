# PRE-REGISTRATION: cal2, a frozen mean layer on the live champion (spread fix + pooled shot rate), paper only

Status: binding from the commit that adds this file with `FROZEN.sha1` to `main`. Approved by yinzerduck (Mike) on 2026-12-30 in chat ("Yes", to writing the two pre-registrations into the repo).
Champion: `c3ab760178+blk`, unchanged. cal2 never feeds lists, cards, gates, sheets, picks or bets.
Replaces `sidecars/cal1`, which was never pre-registered. cal1's log isn't evidence, and it's retired from this commit (see `sidecars/cal1/README.md`).

## Why
Two Dec 29 reviews (read-only, results in IDEAS.md rows 33–34) found two separate problems with the champion's mean:
1. **It's too spread out.** The slope of shots on ln(mu) is 0.876 (0.809 to 0.946), z −3.4: low-volume players are rated too low and high-volume players too high.
2. **It under-uses each player's longer history.** A pooled shot rate (past seasons included, recent games weighted more, tuned on 2022–25 only) predicts shots beyond the champion at z 5.1. It still clears (z 4.5) after controlling for the spread problem, so it's a separate finding. Two reviews found it independently; the ice-time review's rate half is the same signal.

Combined, weekly walk-forward (Nov 2–Dec 27, 4,281 lines), cal2 minus champion:
- shot-count log loss −0.0026 (−0.0050 to −0.0002);
- P(over) log loss −0.0016 (−0.0034 to +0.0004);
- P(over) log loss vs DK −0.0004 (−0.0032 to +0.0022).

Neither part beats DK at |z| ≥ 3. This is a test of better predictions, not a betting signal.

## Rule (constants in `config.json`)
- `mu_cal2 = exp(0.0605 + 0.9188 × ln(mu) + 0.4521 × ln(mu_pool / mu))`, where `mu` is the logged live mean in `graded/<slate>.csv`.
- `mu_pool = rate × (average TOI of the player's previous ≤ 5 games, in hours)`.
- `rate = max((Σ w·shots + 2.0·m) / (Σ w·hours + 2.0), 0.1)` over all the player's earlier regular-season games, 2021 on. `w = 2^(−games back / 50) × 0.7^(seasons back)`.
- `m` is a frozen 2025-26 rate by position and ice-time tier (tier from his previous ≤ 10 games' average TOI):
  - Forward cuts 12 / 15 / 18 min; defense 17 / 20 / 23 min.
  - The values are in `config.json`.
- P(over) = 1 − NB.cdf(floor(line), k, k/(k + mu_cal2)), with k = 21.8645, the champion's.
- **Fit:**
  - b0, b1 and b2 come from a Poisson regression on 5,433 status-OK live-slate lines, Oct 17–Dec 27 (343 games), using the blocking-adjusted mean rebuilt point-in-time.
  - The pool settings come from the rate review's tuning on 2022–25.
  - All of it is in-sample, and none of those lines ever count.
- **Reproduction:** `common_cal2.py` reproduces the rate review's pooled rate on 22,280 of 22,283 2026 player-games. The other 3 sit exactly on a tier cut and round differently.

## Scoring
- cal2 is a fixed function of each line's logged pre-game mean and of game logs from before that game. So `grade_cal2.py` computes it at grading time, and no live scorer or `window_pass.sh` change is needed.
- Game logs come from `nhl-sog/data/s<yr>.pkl` on the box, or `data/nhl/<yr>/skater_shots.parquet` in the public repo.
- **Lines:** every status-OK line in `graded/<slate>.csv`, the same voids as the champion.

## Window
- **Start:** the Jan 5, 2027 slate. That's after v5 and v6 reach their end size, so this test and `pick_rule_test` take the two shots slots.
  - If the Jan 4 health check doesn't show both v5 and v6 complete, a dated amendment here, committed before Jan 5's first pass, moves the start to the first slate after both are.
- **End:** the first whole slates totaling 4,000 scored lines from at least 200 games, expected around mid-February.
- **If the champion changes first** (graded `model_hash` other than `c3ab760178+blk`, e.g. an R1 promotion), the window ends at the slate before the change.
  - The decision still applies if at least 2,000 lines from 100 games are in. Otherwise it's INCONCLUSIVE.
- INCONCLUSIVE if the size isn't reached by the Mar 31, 2027 slate.
- A change to `models/blocks_adj.json` is flagged by `WATCH.sha1`. It gets a dated amendment here before the next pass.

## Decision (game-clustered bootstrap by gameId, 2,000 draws, seed 5)
- **Primary:** mean NB log loss of actual shot counts, cal2 minus champion, same lines. The 95% upper bound must be below 0.
- **Guard 1:** mean P(over at the DK line) log loss, cal2 minus champion (`p_model_over`), must be at or below 0.
- **Guard 2:** cal2's mean P(over) must be within 2.0 points of the actual over rate.
- **PASS** = primary and both guards. Otherwise FAIL, or INCONCLUSIVE as above.
- **Report only:**
  - cal2 and champion minus DK no-vig;
  - over rates by line (1.5 / 2.5 / 3.5+) and by volume (mu < 1.75 / 1.75–2.5 / ≥ 2.5);
  - P(0 shots).
- **Power (planning):** about 0.55 if the walk-forward gain (−0.0026) holds. About 2.5% false-pass chance if there's no real gain.
  - P(over) log loss can't be the primary: it would need more than 20,000 lines.

## What follows
- **A PASS** leads to a review and the owner's sign-off, then a new version `c3ab760178+blk+cal2`. Going live edits `predict.py`, which needs a dated freeze amendment.
- **cal2's constants are void** for any other champion, including an R1 candidate. A new champion needs its own fit and test.
- **No changes mid-window.** A bug gets a dated amendment, with earlier lines reported separately.

## Two-test cap (`IDEAS.md` rule 3)
- From Jan 5 the two shots tests are this one and `pick_rule_test`.
- R1's forward window (from Feb 2) is the scheduled refit check under rule 6, not an idea test (see the IDEAS.md rule 3 note).

## Pinned
- `FROZEN.sha1`: `common_cal2.py`, `grade_cal2.py`, `config.json`. The grader refuses to run on a mismatch.
- `WATCH.sha1`: `models/CURRENT`, `models/blocks_adj.json`, `models/model_c3ab760178.json`. A change is reported, not fatal.
- If the box's copies of watched files differ from these hashes at its first pull, re-record `WATCH.sha1` before Jan 5 with a dated line here.

## Running it
`python3 sidecars/cal2/grade_cal2.py` after the nightly grade. It writes `sidecars/cal2/forward_summary.md`. Interim looks are report only.
Backtest check (in-sample, report only): `--since 20261017 --until 20261227 --all` gives primary −0.0031, P(over) −0.0019, calibration gap +0.1 pts.

# Code and process audit (current)

**As of:** Dec 14, 2026, `main` at `9a880fb1`.

This is the only audit file. Each new audit replaces it, and earlier versions are in git history. Audits so far: Nov 11, Nov 20, Nov 22, Nov 28, Nov 29, Dec 14.

Units are 1u flat at the captured price. "Range" means a game-clustered 95% bootstrap interval. Everything is paper. No real-money lists are running.

## Bottom line
- **The data and code are sound.**
  - 1,125 of 1,133 champion predictions since Nov 30 reproduce from the frozen model.
  - The Dec 13 BOS@CAR graded lines match an independent box score (18 of 18).
  - The freeze checks and all NFL pins match.
- **No track shows an edge.**
  - Every NHL extra model is now clearly losing.
  - The majority list's loss is still statistically real.
  - The champion is about as accurate as DraftKings' price, and no more.
- **NFL capture is fixed.** NHL game coverage is better since Dec 8 but not complete.

## Open items, most serious first
1. **A pinned NFL file was edited without a recorded amendment.**
   - `sidecars/spread_model/grade_shadow.py` is pinned in `prereg_2026_spread_PUBLISHED_20261124.yaml` and changed between Nov 29 and Dec 14.
   - The edit is a harmless dtype fix, but there's no note of it, and the weekly reports say no frozen hashes changed.
   - `verify_freeze` only covers model, common and dlines, so nothing caught it.
   - Fix: record a dated amendment with the new sha1.
2. **NHL games are missed.**
   - Since Nov 29, 35 of 107 games got no lines. Only 6 of 45 have been missed since the one-pass limit was lifted on Dec 8.
   - Closing prices are missing for all or most lines on Dec 1, 2, 4, 5 and 7.
3. **NHL extra-model forward picks are still written after puck drop.**
   - `models_extra/shadow/forward_picks.csv`: all 473 are labeled `written_before_start=False`, and the summary still counts them.
   - The pregame saves and puckline sidecars are the honest tests.
4. **Losing shadow models print "bar REACHED: review before promoting"** (points, saves, saves_bc). The message should give a pass/fail verdict.
5. **Capture race.**
   - On Dec 14, BUF@OTT was missed because the capture loop refreshed the D snapshot during the window pass.
   - `predict.py` then refused it twice with "snapshot newer than now".
6. **Repo size.**
   - The repo is 4.27 GB. The Dec 14 push added 748 MB, and 788 MB is duplicate files. GitHub recommends staying under 5 GB.
   - Raw OddsPapi pulls take 623 MB, and three 23 MB feature caches are committed.
7. **Ticket IDs and balances are still in git history.** They're gone from the current files (Nov 29). Removing them from history needs a history rewrite.
8. **Things that can't be rerun from a clone of the repo:** `shadow/edge8_band` and `oddspapi_test/score/score_pinnacle.py` hard-code `/workspace/...` paths (edge8 now takes env overrides for some of them).
9. **`nfl-props/ops/capture_check.py` isn't run by anything.** Captures recovered anyway (see Fixed), but the check is manual.

## Fixed (verified)

| Date | Fix |
| --- | --- |
| Nov 20 | Graders page through the NHL stats API's 100-row cap (PR #1) |
| Nov 28 | Shadow grader scores new games nightly, with a model md5 check |
| Nov 28 | Team data keeps both rows per game |
| Nov 28 | NFL grader keeps negative numbers |
| Nov 28 | Hard-coded backtest numbers and the ±1-day date fallback removed |
| Nov 28 | Results since Nov 19 regraded |
| Nov 29 | NHL pick code hash-locked: `verify_freeze.py`, 54 files |
| Nov 29 | `window_pass.sh` added; in live use, 76 runs logged |
| Nov 29 | `nhl-sog/requirements.txt` added |
| Nov 29 | `fetch_extra_stats.py` paging fixed |
| Nov 29 | Puckline message reads the real file |
| Nov 29 | Ticket IDs, balances and copied bets files removed from the current tree |
| Nov 29 | NFL capture stop rule: decision recorded (continue; weeks 9–11 excluded) |
| Nov 29 | Capture check counts missing pregame files |
| Dec 5 | Pregame saves sidecar: all 107 picks written 48–208 minutes before puck drop, rules hashed (a pregame puckline sidecar was also added) |
| Dec 6 | Rest test rebuilt after the NHL game endpoint started returning "Invalid filter" |
| Dec 14 | NFL capture recovered: week 12 lost 14% of lines and week 13 lost 0%, after 79% and 58% in weeks 10–11 |
| Dec 14 | NFL spread picks mostly before kickoff: 17 of 19 |

## Current results (paper)

| Track | Record |
| --- | --- |
| Majority list (4+ of 7), Nov 5–Dec 13 | 854-762, −79.3u, ROI −4.9% [−9.4%, −0.3%] |
| Majority, 4 of 7 only | −78.4u |
| Majority, 5+ of 7 in band | 156-129, +13.2u, ROI +4.6% [−7.5%, +16%] |
| Champion lean, 5+ pt edge, in band, Oct 17–Nov 29 | 450-432, −25.7u |
| Champion lean, same rule, Nov 30–Dec 13 | 121-89, +26.8u (season about break-even) |
| Saves, pregame (from Dec 5) | 22-32, −13.1u |
| Saves, after-start ledger | 75-74, −8.3u |
| Points | 328-407, −42.0u |
| Puckline, pregame | 3-11, −7.9u |
| NFL yards track, z-CLV weeks 5–13 | +0.0005 (flat) |
| NFL spread, forward | 9-10, −1.7u |
| NFL majority list, week 13 | 33-46 |

- The 5+ of 7 in-band slice isn't significant. It was one of about a dozen slices checked.
- The Pinnacle test (Nov 29) found DraftKings beat Pinnacle's fair price on only 3.7% of majority sides.
- Neither challenger v3 nor v4 beats the champion's log loss.

## What's statistically significant

| Finding | Result | Usable? |
| --- | --- | --- |
| DraftKings prices SOG overs about 2 pts high (Oct 11–Nov 27, 3,434 lines) | Overs 47.2% vs 49.3% no-vig; range −3.7 to −0.5 pts | No. Every under still lost 3.0% to the vig |
| Majority list loses | ROI −4.9% [−9.4%, −0.3%] | Yes, as a reason not to bet it |
| NHL points and assists milestone overs lose | −15% to −20% | Avoid |
| Champion vs DraftKings no-vig, Oct 17–Dec 13 | Brier +0.0006 [−0.0010, +0.0023] | No difference |
| Pinnacle vs DraftKings no-vig (729 lines) | Brier +0.0009 [−0.0004, +0.0021] | No difference |
| NFL sacks, carries and solo-tackle unders hit 63%, 58% and 56% at the line | Strong against 50% | Unknown without real prices |

About 50 tests were run, so anything near p = 0.05 is probably chance.

- Since Nov 30, dropping over-2.5 sides turned the majority list from −7.5u into +7.0u. That fits the overs bias. Track it; don't bet it.

## Logic gaps (unchanged)
1. **The 7-test vote double-counts.**
   - The champion and challenger agree on 92% of sides.
   - The TOI and opponent tests repeat inputs the champion already uses.
   - No single test predicts results.
2. **The lineup test is one-sided** (`evidence.py` `score_side`). An injury flag votes against the over but never for the under, and PP1 always votes over.
3. **NFL spread has no QB or injury inputs.** Its 5-point floor then selects games where the market knows more.
4. **The puckline model treats the two teams' goals as independent.** That ignores empty-net goals.

## Retraining
- Retraining is pre-registered in `nhl-sog/prereg/RETRAIN_PLAN_2026-27.md` (PR #3).
- Two retrains only: data through Jan 31, 2027, and after the regular season.
- Same recipe, trained in a scratch copy, tested forward against the champion. Nothing is retrained because of results.

## Method and scripts
- `scripts/missing_scan.py <repo_root>` lists local imports and script names that don't resolve to a file in the repo.
- `scripts/test_team_dedupe.py nhl-sog/models_extra/fetch_extra_stats.py` runs the team de-duplication unchanged against a mocked two-rows-per-game API.
- Statistics are one-off pandas runs over `nhl-sog/graded/`, `nhl-sog/sheets/`, `nhl-sog/majority/graded_sides.csv`, `nhl-sog/models_extra/`, `nhl-sog/oddspapi_test/score/` and `nfl-props/data/track/`.
  - Intervals use 1,500–2,000 bootstrap draws of whole games.
  - Prediction reproduction rebuilds features from history strictly before each slate date.

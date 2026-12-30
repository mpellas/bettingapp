# Code and process audit (current)

**As of:** Dec 29, 2026, `main` at `ba87ec5` plus this update. The repo was deleted and recreated as a slim export on Dec 28 (first commit `7f178b6`). Commit IDs quoted further down come from the old repository and no longer exist.

This is the only audit file. Each new audit replaces it, and earlier versions are in git history (from Dec 28 on). Audits so far: Nov 11, Nov 20, Nov 22, Nov 28, Nov 29, Dec 14, Dec 20, Dec 25, Dec 27 (an independent review, merged here), Dec 29.

Units are 1u flat at the captured price. "Range" means a game-clustered 95% bootstrap interval. Everything is paper except two small Novig orders on Dec 19 (off-list lines, logged privately).

## Bottom line (Dec 29)
- **The integrity checks all pass:**
  - **Freeze lock:** 56 of 56 files.
  - **Paper-test pins:** v5, v6, points, puckline and saves all match.
  - **Graded results:** 0 mismatches against the official counts across 6,694 rows.
  - **Majority record:** recomputes exactly, with no duplicates.
- **Predictions reproduce from data available before each slate.** Dec 27: all 99 within 1%. The largest gap is 0.9%, from NHL stat corrections applied after the pass. That isn't look-ahead.
- **Privacy is clean:** no secrets, in plain files or inside the compressed bundles, and no Novig prices, fills or bet logs tracked.
- **The main change is money-facing.** On Dec 28 the DK −150 price band was removed from the Novig list and from the 5+ of 7 record. The season data says the band was doing real work:

| 5+ of 7 sides | Record | Units | ROI (95% range) |
| --- | --- | --- | --- |
| In band (−150 or better), season | 217-186 | +11.5 | +2.9% (−6 to +12) |
| Outside band (worse than −150), season | 156-104 | −15.4 | −5.9% (−16 to +4) |
| In band, since Dec 14 | 61-57 | −1.7 | −1.5% |
| Outside band, since Dec 14 | 51-30 | −1.2 | −1.5% |
| Over 1.5, in band, season | 71-42 | +17.2 | +15.3% |
| Over 1.5, outside band, season | 83-47 | −0.2 | −0.1% |

  - Dropping the band adds the group that lost money over the season.
  - The Over 1.5 result comes entirely from in-band prices.
  - The health card and weekly report now show the all-prices record: season 373-290, −3.9u. It isn't comparable with cards from before Dec 28.
  - The price policy is the owner's call. Recommendation: keep the band for Over 1.5, or show the in-band and all-prices records side by side.

### New on Dec 29
1. **`ops/book_settings.json` isn't in the repo, and `window_pass.sh` stops at its first step without it.** `book_display.py status` raises FileNotFoundError, so any fresh clone or rebuilt box can't run a pass. It holds no secret. Fix: commit it, or treat a missing file as "not paused".
2. **New code hard-codes the box's `/workspace` path.**
   - `fliff_prices.py` loads `/workspace/nhl-sog/ops/book_display.py` when it starts.
   - 4 such lines across `fliff_prices.py`, `fliff_repull.py`, `book_display.py` and `champion_leans.py`.
   - These break anywhere except the box. Fix: use paths relative to the file.
3. **The slot-veto overs tracker is backfilled from Oct 11, so its numbers are in-sample.**
   - It reports vetoed overs at 171-154, −2.5u.
   - Among those with a model edge of 5+ points it reports 36-27, +4.07u, on 63 sides.
   - Treat these as exploratory, not evidence, unless a forward start date is fixed.
4. **The Paper trader step was removed from the window pass.** No issue: it was inactive.
5. **This snapshot lags the box by a day.** Game logs end Dec 27, so `check_freshness.py` reports STALE on the repo copy only. That's expected for a snapshot.

### Dec 27 open items, rechecked Dec 29
| Item | Status |
| --- | --- |
| Odds API credits could stop every pass | **Partly mitigated.** While the book pause is on, the Fliff step is skipped. With the pause off it's still a stopping step with no credit floor. |
| Novig list record shown only as the season number | **Open, and now changed.** The list has no price band and the cards show the all-prices record. No "since Dec 14" or in-band view. |
| Challenger team data counts shootout goals from Dec 14 | **Open.** `challenger/fetch_team.py` is unchanged. |
| IDEAS rows 30–31 queue new features for R1 | **Open.** Both still say "Candidate feature for Feb 1, 2027 R1 retrain". |
| R1 scorer due by Jan 31 (`retrain/score_candidate.py`) | **Open.** No `retrain/` folder, and it isn't in the decision queue. |
| NFL spread grader overrides pinned `dlines._amer` | **Open.** `nfl-props/sidecars/spread_model/grade_shadow.py:55-59`. |
| `fetch_extra_stats.py` can write empty caches | **Open.** Unchanged. |
| cal1 has no pre-registration or pins | **Open.** Forward rows keep accumulating without rules. |
| Silent failures (a failed challenger turns "5+ of 7" into 5+ of 6) | **Open.** |
| Health card probes the dead NHL stats API | **Open.** 2 references in `ops/health_check.py`. |
| Dated audit file `reviews/audits/2026-12-27-repo-and-process-audit.md` | **Merged here and removed.** The verified items are in the tables above and in the Dec 27 notes below. |

### Dec 27 independent review (merged)
A separate reviewer checked the box's Dec 27 dated audit claim by claim. The dated audit was mostly accurate.
- **Over-rated:** two of its Highs, the points/saves fetch and the NFL injury snapshot, are really Medium.
- **Kept as High, for a different reason:** credits. The Fliff step is fatal and has no credit floor.
- **It missed:** the challenger shootout goals, IDEAS rows 30–31, the R1 prerequisites and the NFL override.
- **The reviewer's own Highs:**
  - Novig prices were still downloadable from the old repo. That's resolved, because the repo was deleted.
  - The money-facing list rests on the weeks used to choose it.
  - The credit crash risk.
- **Confirmed fine:** the pins, no look-ahead, the graded results and the majority ledger.

## Bottom line (Dec 25, 6 PM)
- **Most open items are closed, and the fixes check out.** Verified in this update:
  - the freeze lock (56 files, re-locked under a recorded amendment);
  - the neutral-site matching;
  - the `+blk` label;
  - the challenger's freshness logic;
  - the extra-model relabeling;
  - the pipeline fingerprints;
  - the rebuilt slates, kept apart from the forward ledger;
  - the Novig history scrub.
- **Three things still need action:**
  1. The challenger's team data stops at Dec 15, and nothing refreshes it.
  2. The `cal1` paper sidecar has no pre-registration or pins.
  3. The NFL freshness check still isn't called.
- **Expect one warning on the next health card:** "Pipeline fingerprints: CHANGED window_pass.sh". The baseline was recorded just before the `cal1` line was added. It's a true change, and it clears the following day.

## Bottom line (Dec 25)
- **The plumbing is still sound.**
  - The freeze lock passes (56 files), and every paper-test pin matches.
  - The new freshness check passes on current data and catches the failures it targets. In tests, it flagged 11 missing games when one day was dropped from the game logs, and flagged blocking data a day behind.
  - No secrets are in the tree: no Odds API key, Slack webhook or private key.
  - Since Dec 23 the box posts the new health card, with drift and the decision queue.
- **Two process gaps.**
  - The freshness check exists, but nothing calls it before a pass.
  - Novig price files were committed to the public repo.
- **Results, unchanged in kind.**
  - 5+ of 7 in band, season: 208-181, +8.3u, ROI +2.1% (−7.8% to +11.1%).
  - Closing-line value: +0.17 pts (+0.01 to +0.33). The range sits just above 0 for the first time.
  - Over 1.5 is still the strongest slice.
  - v5 and v6 are slightly worse than the raw model so far, and both ranges include 0.

## Bottom line (Dec 20)
- **The NHL plumbing is sound.**
  - Features are point-in-time: all 149 raw model means on Dec 19 reproduce exactly, and no graded result can reach a prediction.
  - The blocking adjustment uses the opponent's blocks on every row checked.
  - v5, v6 and points_test score and grade what their PREREGs say. Every frozen constant refits exactly, and every hash pin matches.
  - The majority record reproduces exactly: 5+ of 7 in band is 187-160, +9.51u, ROI +2.74% through Dec 19.
  - 101 graded rows match live NHL box scores.
- **The inference is weak.**
  - 5+ of 7 in band is one cut chosen after seeing the same data. Its range is −8.0% to +13.1%.
  - The 4-of-7 in-band group from the same machinery loses significantly: −8.0% [−13.8%, −2.6%].
  - Closing-line value on 5+ sides is about 0 (+0.16 pts).
  - The champion and challenger votes have the same sign 92% of the time.
  - **Not evidence of an edge. Don't size real money on it.**

## Bottom line (Dec 14, carried over)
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

### Evening recheck, Dec 25 (commit `6696ff12`)
| Item | Status | Notes |
| --- | --- | --- |
| Daily graded sync | Can't verify from the repo | It's in the runbook's morning step. Confirm the box routine runs it. |
| One spread for all volumes | Paper sidecar `cal1` | See new item A. |
| Pin gaps | Fixed | The health check fingerprints `fetch.py`, `capture.py`, `grade.py` and `window_pass.sh` and warns on any change. In this audit's dry run it flagged the `window_pass.sh` edit. |
| Blocking label | Fixed for new passes | `predict.py` stamps `c3ab760178+blk` from Dec 19, and `grade.py` strips the suffix. Pass files from Dec 19–22 keep the old label. |
| Challenger stale flag | Logic fixed; data stale | See new item B. |
| Neutral-site games | Fixed | `predict.py` matches on both teams plus the date, with a home-only fallback. The puckline model swaps to the NHL's home team. Re-locked under `FREEZE_AMENDMENT_20261225.md`; `verify_freeze` passes. |
| NFL freshness | Improved; not called | It now reads timestamps inside the files, but the NFL pass still doesn't run it. |
| Extra-model picks after puck drop | Fixed | All 1,660 are labeled non-forward and left out of totals, so forward is now n = 0. Their records were negative: points −3.3%, saves −10.6%. |
| Ungraded slates | 5 of 10 rebuilt | In `graded/rebuilt/`, separate from the forward ledger. 5 dates had no saved captures. Two rebuilt dates (Nov 8, Nov 15) used closing prices as the decision price, so they're fine for calibration but not for closing-line value or ROI. |
| Novig files in history | Fixed | No longer reachable from `main`. Old clones must reset. Copies made before the rewrite can't be recalled. |

**New items A–C:**
- **A. `cal1` has no pre-registration or pins.**
  - The sidecar logs forward probabilities on every pass, but there's no `PREREG.md` (start, size, pass rule) and no `FROZEN.sha1`.
  - `params.json` can be refit at any time. A refit during the test would mix parameter sets in one forward record.
  - The fit covers Oct 11–Dec 22, including rebuilt slates. Walk-forward log loss beats the champion by 0.00041 but is still 0.0018 worse than DK.
  - It fixes the 3.5 line (error +3.07 → +0.75 pts) but worsens the 2.5 line (−1.29 → −2.22).
  - It's a third shots paper test, while `IDEAS.md` allows two. That needs the owner's sign-off on record.
  - Fix: freeze `params.json` and `log_cal1.py`, write a `PREREG.md`, add its pins to the health check, and add it to the decision queue.
- **B. The challenger's team data is a week old.**
  - `challenger/team_games.pkl` stops at Dec 15, and `challenger/fetch_team.py` isn't called by the window pass, the runbook or the freshness check.
  - The challenger, one of the 7 tests, has been voting on week-old team data. The fixed flag will stay on until the refresh runs.
  - Tested in this audit: `fetch_team.py` brought the file through Dec 22 (148 new team-games). The file was then restored.
  - Fix: run it each morning after `fetch.py`.
- **C. The health check now writes a file** (`ops/pipeline_fingerprints.json`), but its header still says read-only. Minor: update the header.

### New on Dec 25
**Recheck, 3:55 PM PT (commit `6c8f5ec9`):**
- **Item 2 is fixed.** `window_pass.sh` runs `ops/check_freshness.py` as a fatal step after the freeze check and before `predict`, so a stale pass stops with no picks. By design, an NHL API outage now stops passes too.
- **Item 6 is fixed.** `fetch.py` retries each game up to 3 times, after 2 and then 4 seconds. The same commit moved a misplaced `else` that had been attached to the cache-folder check: with no `shadow/edge8_band/box_cache` folder, the old code would have rebuilt `s2026.pkl` from the refreshed games alone. The existing guard against writing a file under 95% of the old row count would have stopped that write, so no data was at risk.
- **Item 3 now has a recurring tool, but nothing runs it.**
  - `ops/sync_graded_actuals.py` copies corrected counts into `graded/*.csv`, touching only `actual`.
  - Tested in this audit: a dry run over all 59 files found 0 changes. On a copy with one result deliberately altered, it restored the official count and changed no other column.
  - Nothing in the repo calls it. The runbook's morning step now lists it right after the fetch (added in this update); the box routine needs the same line.
- **Still open:**
  - item 5 (one spread for all volumes);
  - item 7 (10 ungraded slates);
  - the NFL freshness check, still not called;
  - Dec 20 items 3–5: the blocking label, pin gaps (`fetch.py` and `window_pass.sh` changed again, still unpinned) and neutral-site games;
  - the challenger's stale flag;
  - extra-model picks written after puck drop.

**Recheck, 3:50 PM PT (commit `90bf6420`):**
- Item 1 is fixed in the current tree. The Novig folders are untracked and ignored, and the local copies were kept. The files are still in git history.
- Item 3 is fixed for now. All 6,390 graded actuals now match the corrected game logs (0 mismatches). It was a one-time correction, though, so it will drift again until a daily regrade step exists.
- Item 4 is fixed. The assists/points summary shows 1,089 lines from 32 games.
- Still open: item 2 (`window_pass.sh` still doesn't call the freshness check), item 5, item 6 (no retry in `fetch.py`) and item 7.

1. **Novig price data is in the public repo (important).**
   - The Dec 25 sync committed `nhl-sog/novig_capture/probe/` (20 files) and `nhl-sog/novig_capture/snapshots/` (3 folders, 42 files).
   - That's about 9.5 MB of Novig bids and take prices from Dec 21–22.
   - The capture script's own header says these stay local. The Novig member agreement bars redistributing price data.
   - Fix, on the box, so local copies stay: add both folders to `.gitignore`, then run `git rm -r --cached nhl-sog/novig_capture/probe nhl-sog/novig_capture/snapshots` and commit. Removing them from history needs a rewrite (owner's call).
2. **The freshness check isn't called by the pass (important).**
   - `ops/check_freshness.py` works, but `window_pass.sh` doesn't run it, and neither does anything else in the repo.
   - Fix: add `run freshness 1 $PY ops/check_freshness.py` before `predict`, so a STALE result stops the pass. Or record where the box runs it.
   - It doesn't cover the v6 blocking copy, the points-test data, lineup age or odds capture age. The daily health check covers the first two.
   - The NFL check (`nfl-props/ops/check_freshness.py`) isn't called either. It judges freshness by file modification time, which a git checkout resets. Timestamps inside the files would be safer.
3. **Graded files keep pre-correction results.**
   - 19 of 2,144 graded actuals from Dec 1–22 differ from the corrected official count, and 6 of those flip the result.
   - `fetch.py` now refreshes the last 5 days, and the majority grader uses the corrected counts.
   - But `graded/<date>.csv` is never regraded, and the site, health check, weekly report, closing-line value and calibration all read it.
   - Fix: regrade the last 5 days each morning.
4. **The assists/points summary has been stuck since Dec 22.**
   - Health cards show 547/6000 lines and 17/200 games every day since Dec 22.
   - Running `points_test/grade_pt.py` on the same repo data gives 1,089 lines from 32 games.
   - The morning routine isn't running the grader, or runs it before the extra-markets grader. The runbook lists it.
5. **One fixed spread for every player (calibration).**
   - Every player gets NB k = 21.86.
   - Where the model expects 3–4 shots, actual variance is 3.39 against the model's 3.90.
   - The mean is off too: 1.35 predicted vs 1.46 actual where it expects 1–1.5 shots, and 3.33 vs 3.20 where it expects 3–4.
   - Together these overprice overs at 3.5. Last 14 days: model 42.5% vs actual 38.5%.
   - Fix: fold a volume-dependent spread into the pending recalibration version (`c3ab760178+cal1`).
6. **The morning fetch is more fragile.**
   - `fetch.py` now re-downloads 5 days of games on every run, about 4 requests per game.
   - One failed game aborts the whole run. Nothing is half-written, and the freshness check would catch the gap, but expect more failed mornings.
   - Fix: retry the fetch once before failing.
7. **10 slates have games but no graded file:** Oct 21–23, Oct 30, Nov 6–8 and Nov 13–15. Captures exist for several, so a backfill may be possible.
8. **Fixed in this update:** `novig/read_lines.py` didn't parse player names in Novig's real format ("Timo Meier 5.5 SHOTS_ON_GOAL"). It now reads Novig's public catalog by default, with no key. Tested on the Dec 22 snapshot: 850 lines, and all 20 list sides matched.

### Dec 20 items, rechecked Dec 25
- **1 (Novig list on the 5+ record):** unchanged, by owner decision. Over 1.5 is the candidate to test forward.
- **2 (freshness):** partly fixed; see new item 2.
  - The challenger's `stale_inputs` flag is still on for every Dec 22 row.
  - The sheet's fresh-data check is unchanged.
- **3 (blocking label):** unchanged. `predict.py` hasn't changed since Dec 19.
- **4 (pin gaps):** unchanged.
  - `capture.py`, `fetch.py`, `grade.py` and `window_pass.sh` are still unpinned.
  - `fetch.py` changed Dec 25 (stat-correction refresh). That's allowed, but not recorded in the lock.
- **5 (neutral-site games):** unchanged.
- **6 (minor):** stat corrections are partly fixed; see new item 3. Paper-test graders stopping at their target wasn't rechecked.
- **Dec 14 carried item 3:** unchanged. All 1,660 extra-model forward picks are still `written_before_start=False`.

### New on Dec 20 (NHL, independent review)
1. **The Novig list rests on the 5+ in-band record, which shows no edge (critical).**
   - Sources: `novig/novig_post.py`, `majority/grade_majority.py:282-286`, `site/build_site.py`.
   - The ROI figures in `novig_post.py`'s header (+3.7% at DK prices, +11.4% at no-vig) don't reproduce on the current data.
   - Resting orders at fair minus 2 points mostly fill when news has moved against you.
   - Fix: keep it paper, or 1-contract size at most, until a pre-registered forward window shows the 95% range above 0.
2. **A failed morning refresh would go unnoticed (important).**
   - `predict.py` has no freshness check on `data/s2026.pkl`.
   - In a simulation, a missed 3-day refresh after the manual drop moved P(over) up to 5.8 pts and flipped 13% of champion votes.
   - The challenger's stale flag has been stuck on since Dec 18 (dead team endpoint).
   - The sheet's fresh-data check now compares the file with itself.
   - Fix: refuse or flag a pass when the game logs end more than 2 days before the slate.
3. **Blocking went live before its own test could settle it (important).**
   - The v6 test has about 15% power to confirm a −2.5%/SD effect.
   - The adjustment already changed 32 of 330 champion votes and 2 of 24 5+ sides on Dec 19–20.
   - "Champion c3ab760178" now names two predictors: raw before Dec 19, blocking-adjusted after.
   - Fix: label the live predictor separately, such as c3ab760178+blk, and keep `mu_raw` for comparisons.
4. **Pin gaps (important).**
   - `capture.py`, `fetch.py`, `grade.py` and `window_pass.sh` aren't covered by `verify_freeze.py`.
   - `grade.py` changed on Dec 18 to read `s2026.pkl`.
5. **Neutral-site games (important).**
   - `predict.py` matches games by home team only, so the Dec 20 CHI/OTT game (ESPN lists OTT as home, NHL lists CHI) was dropped.
   - The puckline model gave home ice to ESPN's home team.
   - Fix: match on the unordered team pair plus date.
6. **Minor.**
   - 40 graded actuals predate NHL corrections, and 11 of them flip the result. Regrade the last 3 days each morning.
   - The paper-test graders don't stop at their sample-size target.
   - v6's stated reason for the 25/75 blend weight doesn't reproduce exactly.

### Carried over from Dec 14 (not rechecked)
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
| Dec 18 | NHL stats API skater endpoint dead (HTTP 400); `fetch.py` rebuilt from api-web plus TOI reports (validated on 19,079 rows), `grade.py` reads `s2026.pkl`, Dec 14–17 graded |
| Dec 18–20 | Challenger v6 and the assists/points test locked before their forward windows; all pins verified on Dec 20 |
| Dec 21–23 | Daily health check, then drift and the decision queue, running on the box (Slack cards since Dec 23) |
| Dec 25 | `fetch.py` refreshes the last 5 days so NHL stat corrections reach the game logs; the majority grader uses the corrected counts |
| Dec 25 | Freshness checks added (`nhl-sog/ops/check_freshness.py`, `nfl-props/ops/check_freshness.py`); the NHL one was tested in this audit (not yet called by the pass) |
| Dec 25 | Keyless Novig quote capture from the public catalog (`novig/capture_novig_quotes.py`; log git-ignored) |
| Dec 25 | `novig/read_lines.py` reads the public catalog and parses player names correctly |
| Dec 25 | Novig probe and snapshot prices untracked and ignored (still in history) |
| Dec 25 | 20 graded files corrected against the official counts (0 mismatches remain); points-test summary regraded (1,089 lines, 32 games) |
| Dec 25 | `window_pass.sh` runs the freshness check as a fatal step before `predict` |
| Dec 25 | `fetch.py` retries each game 3 times; misplaced `else` fixed |
| Dec 25 | `ops/sync_graded_actuals.py` added (copies only `actual`; tested); listed in the runbook's morning step |
| Dec 25 | Freeze amendment: `+blk` label, challenger local freshness, neutral-site matching, extra-model relabeling; lock re-written and verified |
| Dec 25 | Pipeline fingerprints in the daily health check |
| Dec 25 | 5 missing slates rebuilt into `graded/rebuilt/` (not forward) |
| Dec 25 | Git history rewritten without the Novig files |

## Current results (paper)

| Track | Record |
| --- | --- |
| Majority list (4+ of 7), Nov 5–Dec 13 | 854-762, −79.3u, ROI −4.9% [−9.4%, −0.3%] |
| Majority, 4 of 7 only | −78.4u |
| Majority, 5+ of 7 in band | 156-129, +13.2u, ROI +4.6% [−7.5%, +16%] |
| Majority, 5+ of 7 in band, through Dec 19 | 187-160, +9.5u, ROI +2.7% [−8.0%, +13.1%] |
| Majority, 4 of 7 in band, through Dec 19 | ROI −8.0% [−13.8%, −2.6%] |
| NFL yards props, weeks 5–13, model side at assumed −110 | 52.5% hit [49.7, 55.1]; receiving 54.8%, rushing 47.5% |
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

## Recommendations (Dec 20): how the NHL model gets better
Tested on 5,477 champion player-games (Oct 17–Dec 19, 342 games), one line per player-game. Effects on shots are measured beyond the model's `mu_raw`, and effects on the over beyond DK no-vig at D. Intervals use a 400-draw game-clustered bootstrap. About 25 tests were run, so the bar is |z| ≥ 3.0. Nothing reached it.

**Data: leave the features alone for now.**

| Input | Effect on shots vs model | Verdict |
| --- | --- | --- |
| Opponent starts its backup goalie (post-game starters) | **+10.8% (+3.8 to +19.1)** after b2b and win-prob controls | Only lead; upper bound. Dec 21 re-check with backups defined from prior starts only: −0.2% (−4.4 to +4.3); weakened (`nhl-sog/IDEAS.md` row 29) |
| Today's PP1 / line slot / lineup changes (DailyFaceoff, D snapshot) | −1.1% / −0.3% per SD / ±2% | Nothing |
| Linemates' shots/60 | −0.3% per SD | Nothing |
| Opponent 5v5 or penalty-kill shot suppression, attempts, xGA (MoneyPuck) | within ±1.1% per SD | Nothing beyond `opp_sa_r20` |
| Back-to-backs, travel of 2+ time zones | +1% to +5%, all ns | Weak |
| DK moneyline / game total | +2.4% / −1.7% per SD, ns | Weak; v5-B tests it |
| Arena scorer bias | −0.1% per SD; rink effects barely persist | Nothing |
| DK line movement open to D | +0.25 pts vs D price, ns | Nothing |

**Logic.**
1. **Replace the 7-test vote with one blended probability:** `p = 0.25 × p_model_cal + 0.75 × DK no-vig`.
   - A walk-forward model built on the seven votes is worse than DK (+0.0016 log loss).
   - The 25/75 blend, calibrated on Oct 17–Nov 22 only, beats DK on Nov 23–Dec 19: −0.0012 [−0.0021, −0.0003].
   - Sides it favors gain +0.22 pts of closing-line value [+0.16, +0.29]. That rises with the edge, from +0.07 (edge ≤ 2) to +0.44 (edge > 10).
2. **Calibrate the mean:** log E[shots] = 0.11 + 0.86 × log(mu).
   - The fit is stable across halves and improves second-half log loss by 0.0011.
   - NB k (forward 21.6) is fine.
   - Overs at the 3.5 line are overpriced by both the model and DK: actual 0.40 vs 0.43 / 0.46.
3. **Price is the whole game.**
   - DK's SOG hold is 7.4%, about 3.7 pts a side. The blend's typical edge is 0.9 pts.
   - At DK's no-vig fair price, sides with a blend edge of at least 1 pt returned +5.9% [+1.8%, +9.7%] on 2,560 sides. Each point paid above fair costs about 2% ROI.
   - Never bet DK's posted SOG price on this model.
   - Fliff was worse than DK in 28 of 38 quotes.
   - `novig_post.py` should use the blended p as fair, not DK no-vig.
   - These are exploratory cuts (4 thresholds, 2 calibrations), so treat +5.9% as a hypothesis.
4. **Sizing:**
   - Flat minimum stakes until a forward test passes.
   - Then quarter Kelly on the blended edge, capped at 1% per side, 2% per game and 5% per day.
5. **Testing:**
   - Make closing-line value the primary metric. About 72 sides detect +0.5 pts, while ROI needs about 2,900 bets to detect +5%.
   - Freeze rule, code hash, price source, start date and N.
   - Kill rule: stop if CLV's upper bound is below 0 after 150 sides.

**Top 5 next steps.**

| # | Step | Value | Effort |
| --- | --- | --- | --- |
| 1 | Pre-register "blended probability + near-fair price" as the only money rule; retire the 5-of-7 vote for money | Highest: only out-of-sample win over DK, positive CLV | Low |
| 2 | Log every Novig quote, fill and close to measure the achievable price, and check adverse selection on resting orders | Very high: 1 pt of price ≈ 2% ROI | Medium |
| 3 | Ship the mean recalibration plus a data-freshness guard as a newly named champion version (e.g. `c3ab760178+cal1`) | Medium | Low |
| 4 | ~~Opponent-backup goalie test~~ Dropped Dec 21: the as-of re-check found nothing (IDEAS.md row 29) | n/a | n/a |
| 5 | Stop feature-hunting and vote expansion. Take blocking out of the live mean until v6 ends, or keep it labeled | Medium: protects against fooling ourselves | Low |

Item 5's blocking change is the owner's call. Blocking went live on Dec 18 at his request. It moves picks little, because picks weight the books at 95%, but it does change the 7-test votes.


### Improvement loop (Dec 21)
- **Daily:** `nhl-sog/ops/health_check.py` posts to #nhl-cards. It is read-only and runs on the box at no cost. It covers:
  - data freshness and locks;
  - yesterday's grading;
  - the 5+ in-band record and the closing-line value of those sides;
  - drift: 14-day predicted vs actual over rate by line, warning at 3 SE;
  - a decision queue: paper tests at their target or end date, retrain R1, and weekly flags.
- **Weekly (Mondays, run by the health check):** `nhl-sog/ops/weekly_report.py` covers:
  - season calibration by line, position and shooter volume;
  - 28-day log loss, model and 25/75 blend vs DK;
  - weekly closing-line value for 5+ in-band sides and for blend-favored sides;
  - a fixed list of 9 candidate inputs re-tested at |z| ≥ 3;
  - paper-test standings.

  Full tables go to `nhl-sog/reports/weekly/<date>.md`.
- **`nhl-sog/IDEAS.md`** logs every idea, with its test, result and status (28 rows so far), plus the rules for promotion.
- **First weekly run, through Dec 19:** no flags.
  - Closing-line value: blend-favored sides +0.22 pts (+0.16 to +0.29, n 2,177); 5+ in-band sides +0.16 (−0.01 to +0.33).
  - 28-day log loss vs DK: blend −0.0010 (−0.0020 to 0.0000), model +0.0001.
  - Strongest candidate: home ice, shots +5.3% (z 2.2).
- Reviews run only when the owner asks ("run a review"), at decision points.

## Retraining
- Retraining is pre-registered in `nhl-sog/prereg/RETRAIN_PLAN_2026-27.md` (PR #3).
- Two retrains only: data through Jan 31, 2027, and after the regular season.
- Same recipe, trained in a scratch copy, tested forward against the champion. Nothing is retrained because of results.

## Method and scripts
- Dec 20: the independent review re-ran the frozen fits, pins, the majority grader and 101 live box-score spot checks. It also ran the residual tests above. These were one-off pandas/numpy runs over `nhl-sog/picks/`, `graded/`, `majority/`, `data/s2026.pkl`, the challenger and points_test logs and the MoneyPuck cache, with read-only access to the repo.
- `scripts/missing_scan.py <repo_root>` lists local imports and script names that don't resolve to a file in the repo.
- `scripts/test_team_dedupe.py nhl-sog/models_extra/fetch_extra_stats.py` runs the team de-duplication unchanged against a mocked two-rows-per-game API.
- Statistics are one-off pandas runs over `nhl-sog/graded/`, `nhl-sog/sheets/`, `nhl-sog/majority/graded_sides.csv`, `nhl-sog/models_extra/`, `nhl-sog/oddspapi_test/score/` and `nfl-props/data/track/`.
  - Intervals use 1,500–2,000 bootstrap draws of whole games.
  - Prediction reproduction rebuilds features from history strictly before each slate date.

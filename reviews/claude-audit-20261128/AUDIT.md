# Claude audit: Nov 28, 2026 push, majority rule, logic gaps and statistics

Independent, read-only review of `main` at `5a33c24` ("Sync paper tracks through Nov 28", pushed Nov 28, 2:33 PM PT). The only change is this new folder. Earlier rounds: the Nov 11 full review, the Nov 20 grader-paging fix (PR #1), and the Nov 22 review of `7e632cc`.

Data windows: NHL SOG lines Oct 11 to Nov 27, majority list Nov 5 to Nov 27, NFL track weeks 4 to 12. Unless noted, P/L is 1u flat at the captured DraftKings D-snapshot price. "95% range" means a game-clustered bootstrap interval.

## Bottom line

- The fixes from the Nov 22 review are real, and the data and predictions check out.
- No track shows an edge.
- The NFL prereg's own stop rule has triggered, and nothing records a decision on it.
- The 4-of-7 majority rule loses, and the loss is statistically real.
- The only robust significant finding is that DraftKings prices SOG overs about 2 points high. Betting every under still loses to the vig.

---

## 1. Review of the Nov 28 push

### Fixed since Nov 22 (each one checked)
- `models_extra/grade_shadow.py` now scores new games nightly with an md5 model check, and keeps the selection-period results separate from forward results.
- `fetch_extra_stats.py` keeps both team rows per game (`dedupe_key` uses `gameId + teamId`). Run against a mocked two-rows-per-game API, it now keeps 30 rows for 15 games. Before the fix it kept 15. See `scripts/test_team_dedupe.py`.
- The NFL extra-markets grader keeps negative numbers. The team's notes say 19 rows were corrected and no result flipped.
- The hard-coded points walk-forward numbers are gone, and so is the ±1-day date fallback, which had attached the wrong game to 19 picks.
- Results since Nov 19 were regraded correctly. Did-not-play voids are back to a normal 0.4–1.4% a day.

### What holds up
- **Frozen files:** all 15 NFL prereg pins match, both new sidecar preregs match all 6 of their pinned files, and the NHL champion `c3ab760178` and its pick rules are unchanged.
- **Predictions:** 1,504 of 1,505 logged predictions since Nov 11 reproduce exactly from `features.py` and the frozen model.
- **Box score:** for Nov 27 TB–OTT, all 11 graded lines and both team shot totals (TBL 20, OTT 21) match an independent box score.
- **Secrets:** none found in the 6,062 changed files. The repeated 32-character hex strings are Odds API event IDs, not keys.

### Problems, most serious first
1. **The NFL stop rule triggered.** Weeks 10 and 11 had 77% and 57% of lines voided for missing closes. The prereg's kill criteria say two weeks over 20% mean "stop and fix capture," and nothing in `NOTES.md` records that decision.
   - Week 9 lost 91% of its lines to the outage but was never flagged, because the rule doesn't count missing pregame files.
2. **"Forward" picks are written after games start.**
   - All 329 NHL `models_extra` forward picks were first written after puck drop.
   - Two of the 3 NFL spread picks were written after kickoff, one of them while PHI@DAL was still in progress.
   - The models are md5-checked, so these are probably the picks the rule would have made. But the NHL pick code isn't hash-locked the way the NFL sidecars are (`verify_freeze`), so nothing proves it.
3. **No edge anywhere.**

   | Track | Record |
   | --- | --- |
   | Majority list, Nov 5–27 | 474-443, −60.4u |
   | Edge-8 rule | 24-8 before it was chosen, 22-22 (−3.6u) since |
   | Points model, selection + forward | 199-240, −18.8u |
   | NFL spread, 2023–25 backtest | −7.9% |
   | NFL spread, 2026 research weeks | 9-27-1 |

   - By `challenger/SHADOW_REPORT.md`'s own numbers, the champion SOG model now scores measurably worse than DraftKings' no-vig price.
   - The points shadow prints "bar REACHED, review before promoting." It should not be promoted.
4. **Saves is the one result worth watching, cautiously.**
   - It's 20-10 (+7.4u) forward, and `saves_bc` is 19-6. But 27 of the 30 picks are unders.
   - Betting every saves under over the same games went 25-20 (+3.5%), so the model's unders did better than the rest.
   - With 30 picks and about 20 trackers running, one looking this good by chance is likely.
   - The over/under labels on saves lines check out.
5. **The NFL sidecars mostly don't run before kickoff.**
   - Totals isn't scheduled at all. It last ran Thursday afternoon, so it never saw Friday's DEN@PIT.
   - Spread runs only from Tuesday's grading.
   - By design, totals made zero picks across three out-of-sample seasons, so its 100-side bar will never be reached.

### Smaller issues
- `grade_shadow.py` (around line 243) prints "puckline: outcome-only (no graded captured puckline prices yet)", but `extra_markets/graded/nhl_puckline.csv` has 77 graded rows. The message is hard-coded.
- `fetch_extra_stats.py` (line 86) stops paging after one 100-row page if the API ever drops its `total` field (`if not data or start >= j.get('total', 0): break`). That's the same silent-truncation risk fixed in the graders.
- `shadow/edge8_band/nightly_shadow.py` and `run_nightly.sh` call scripts at hard-coded `/workspace/tester1-review` paths. Copies exist only under `reviews/`, so the tracker can't be rerun from GitHub.
- The spread and totals preregs (dated Nov 24 and 26) first appear in this commit, so GitHub can't back their dates.
- `extra_markets/grade_extra_nhl.py` (line 295) calls `grade_shadow.py` with `timeout=120`. On a slow API night that night's shadow grading is skipped. The only trace is a one-line "shadow models skipped" message, and the parent run still succeeds.

### Still open from earlier reviews
- Captures keep failing:
  - Nov 12 lost 140 of 141 closes.
  - Nov 13–15 have no graded results.
  - Routines stopped after `predict.py` four times on Nov 25.
- DraftKings ticket IDs and balances are still in `nhl-sog/NOTES.md`, and there's a new copy of the bets file at `reviews/tester1-review/nhl_check_20261126/in/user_bets.csv`.
- The repo is 2.95 GB, with about 623 MB of duplicate file copies.

---

## 2. Does the 4-of-7 "majority pass" rule hold up?

No. It's the worst-performing part of the majority list. It wins slightly more than it loses, but at the prices taken it needs about 55% to break even.

Source: `nhl-sog/majority/graded_sides.csv`, Nov 5–27, graded at the captured prices.

| Sides | Record | Win rate vs needed | Units | ROI |
| --- | --- | --- | --- | --- |
| All majority sides | 474-443 | 51.7% vs 55.5% | −60.4u | −6.6% |
| Passed exactly 4 of 7 | 319-313 | 50.5% vs 55.0% | −51.5u | −8.2% |
| Passed 5 of 7 | 133-108 | 55.2% vs 56.6% | −4.2u | −1.7% |
| Passed 6–7 of 7 | 22-22 | 50.0% vs 56.5% | −4.7u | −10.5% |

- The 95% range for ROI is −12.6% to −1.1% overall and −14.9% to −2.1% for the 4-of-7 sides. Both exclude break-even.
- The only positive slice is 5 of 7 within the price band: 83-70, +5.4u. That's one of about a dozen slices checked, and its range runs from −13% to +19%, so it's noise.
- Short stretches looked good: the week of Nov 9 was +6.6u. The week of Nov 23 was −45.9u.
- Paying more juice made it worse. Sides priced worse than −150 won 56.3% but needed 63.6%.
- Volume-shadow sides that agreed with the majority list went 242-229 (−48.9u).

Recommendation: paper only. Keep logging and grading at real prices, and stake nothing until a rule clears its own 100-plus-side bar.

---

## 3. Logic gaps

1. **The 7-test vote is closer to 6 votes, and none of them predicts results.** The champion and challenger agree on 92% of sides, so the same opinion gets two votes. This table joins every spreadsheet side from Oct 17 to Nov 27 to its result: 5,768 sides, both sides of every line.

   | Sides where this test agreed | ROI |
   | --- | --- |
   | Every side (just the vig) | −7.1% |
   | Line movement (best) | −4.0% |
   | TOI trend | −4.0% |
   | Opponent | −4.1% |
   | Challenger | −5.7% |
   | Champion | −6.5% |
   | Shrunk recent form | −8.6% |
   | Lineup (worst) | −11.4% |

   - Sides passing 5 of 7 returned +2.6% overall, but −1.9% since Nov 5, when the lists started. The gain came from before the rule existed.
2. **The TOI and opponent tests double-count.** The champion already uses recent TOI, power-play TOI and opponent shots allowed.
3. **The lineup test is one-sided** (`evidence.py` `score_side`). An injury flag votes against the over but never for the under, and being on PP1 always votes over.
4. **NFL spread has no QB or injury inputs.** Its 5-point `EDGE_FLOOR` then picks exactly the games where the market knows something the ratings don't, which fits its 9-27-1 record. The totals model is shrunk so hard toward the market line that it almost never bets.
5. **The puckline model treats the two teams' goals as independent.** That ignores empty-net goals, which pile up in exactly the close games a puckline bet depends on.

**Correction to the Nov 20 review:** that review said the champion's biggest disagreements with DraftKings lose the most. With data through Nov 27 that's no longer true. Its lean side improves as the gap grows:

| Gap with DK | ROI |
| --- | --- |
| 0–3 pts | −9.0% |
| 3–5 pts | −4.8% |
| 5–8 pts | −2.9% |
| 8+ pts | −0.8% |

None of these is profitable, and only the 0–3 bucket is reliably negative.

---

## 4. Missing code

From `scripts/missing_scan.py`, a scan of every `.py`/`.sh` file for local imports and referenced scripts not in the repo.

- **No script runs the window pass end to end.** The order (predict → challenger → shop gate → recent form → build sheet → Fliff prices → room post) lives only in the routine prompts, which aren't in the repo. When the routine stopped after `predict.py` four times on Nov 25, the rest was run by hand.
- **The nightly shadow trackers point at old folder paths.** Three scripts are called at hard-coded reviewer paths (see section 1).
- **`nhl-sog` has no requirements file.** The NFL project has one.
- **No routine prompts and no binding NHL prereg are in the repo.**
- Nothing else referenced in the code is missing.

---

## 5. What's statistically significant

| Finding | Result | Usable? |
| --- | --- | --- |
| DraftKings prices SOG overs about 2 points high | Overs hit 47.2% vs 49.3% no-vig; range −3.7 to −0.5 pts; 3,434 lines | No. Every under still lost 3.0% |
| Majority list loses | −6.6% ROI; range −12.6% to −1.1% | Yes, as a reason to stop |
| NHL points and assists milestone overs lose | −15% to −20% ROI | Avoid them |
| Champion vs DraftKings no-vig (Brier) | No measurable difference | No |
| NFL sacks unders 63%, carries unders 58%, solo tackles unders 56% at the D line | Strong against 50% | Unknown. ESPN's feed has no NFL prop prices, and these unders are usually heavily juiced |

About 50 tests were run, so anything near p = 0.05 is probably chance. Only the SOG over bias and the NFL sacks result clear that bar.

---

## 6. Suggested next steps

1. Record a decision on the NFL capture stop rule, and count missing pregame files as capture failures.
2. Hash-lock the NHL pick code (like the NFL `verify_freeze`), and run forward picks before puck drop and kickoff, writing a timestamp with each pick.
3. Schedule the NFL totals and spread sidecars before kickoff.
4. Move the window-pass order out of the routine prompts into one runnable script, and add `nhl-sog/requirements.txt`.
5. Fix the hard-coded puckline message, the `total`-less paging stop and the `/workspace/tester1-review` paths.
6. Remove DraftKings ticket IDs, balances and the copied bets file from the repo.
7. Paper-test NFL sacks, carries and solo-tackle unders against real prices from a priced source, such as the Odds API.

---

## Appendix A: outside code that fills the gaps above

None of these is vetted, and most repos have few stars. Read the code before running any of it, and check each site's terms before scraping.

- **Sharp price benchmark:** OddsPapi (free tier includes Pinnacle SOG props and historical odds), The Odds API `player_shots_on_goal` market, SportsGameOdds (paid; carries PrizePicks, Underdog and Pinnacle with no-vig fair odds).
- **Lineup, shift and power-play data:** `HarryShomer/Hockey-Scraper` (`pip install hockey_scraper`, play-by-play and shifts), `RentoSaijo/nhlscraper` (R), `Zmalski/NHL-API-Reference` (endpoint docs), `jjurgill14/nhl-props` (projected lineups and starting goalies).
- **Starting goalies:** `aptmac/dfs-helper-nhl` (scrapes goaliepost.com).
- **Pick'em line shopping:** `auroradan/PrizePicks-Prop-Finder` (PrizePicks vs The Odds API), `DevanshDaxini/Sports-EV-Bot`, `ethanellington/Underdog-fantasy-scraper`.
- **Modeling references:** `mgiancola9/nhl-props` (calibrated XGBoost plus EV), `LeSingh1/edge-nhl` (isotonic calibration), `MaxwellMcQuide/NHL-xGoal` (LightGBM xG).

## Appendix B: method and scripts

- `scripts/missing_scan.py <repo_root>` lists local imports and referenced script names that don't resolve to a file in the repo (excludes `reviews/`).
- `scripts/test_team_dedupe.py nhl-sog/models_extra/fetch_extra_stats.py` runs `fetch_season` and `dedupe_key` unchanged against a mocked API that returns two team rows per game.
- The statistical checks were one-off pandas runs over:
  - `nhl-sog/graded/2026????.csv`
  - `nhl-sog/sheets/*_D_*_picks.xlsx`
  - `nhl-sog/majority/graded_sides.csv`
  - `nhl-sog/extra_markets/graded/`
  - `nfl-props/sidecars/extra_markets/graded/`
  - `nfl-props/data/track/*.summary.json`
- How the checks were run:
  - Units use American-odds payouts; break-even is the mean implied probability of the prices taken.
  - Intervals are 1,500–2,000-draw bootstraps that resample whole games.
  - Signal tests keep both sides of every line, keyed on slate, player, line and side.
- Prediction reproduction rebuilt features with `features.feats()` from history strictly before each slate date and compared them to logged `mu` (1,504 of 1,505 within 1%).

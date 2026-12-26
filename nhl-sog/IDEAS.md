# NHL idea log

Every model idea gets a row here, with the date, what was tested, the result and its status. Update rows in place. A new idea gets its row before it's tested.

## Rules
1. **The bar for exploratory tests is |z| ≥ 3.** More than 25 tests have been run this season, so anything near p = 0.05 is probably chance.
2. **Passing that bar earns a locked paper test, not a model change.** Each paper test needs a `PREREG.md` and a `FROZEN.sha1`, with the rule, start date, size and kill rule fixed before its first slate.
3. **At most two shots-on-goal paper tests run at once**, so each one gets enough games. Right now that's v5 and v6. The assists/points test is a separate market.
4. **Promotion needs all of these:**
   - the paper test passes its pre-registered rule;
   - a review;
   - the owner signs off.

   The result ships as a newly named model version (e.g. `c3ab760178+cal1`), never as an edit to the current one.
5. **Rejected ideas aren't re-tested by hand.** `ops/weekly_report.py` re-tests the fixed candidate list below every Monday and flags only at |z| ≥ 3.
6. **Retrains follow `prereg/RETRAIN_PLAN_2026-27.md` only:** R1 on Feb 1 (games through Jan 31) and R2 after the regular season.
7. **The daily health check and the weekly report only report.** Their flags go to the decision queue. Nothing changes until the owner says "run a review" and signs off.

## Weekly candidate list (fixed; changing it is a dated edit here and in `ops/weekly_report.py`)
Each input is tested two ways:
- its effect on shots beyond the live model mean;
- its effect on the over beyond DK no-vig.

Both use game-clustered standard errors.

| Input | Why it's watched |
| --- | --- |
| Team on a back-to-back | +1% to +5% on Dec 20, not significant |
| Opponent on a back-to-back | Same |
| Home ice | Through Dec 19: shots +5.3% (z 2.2), over +2.5 pts (z 1.7) |
| Defenseman | Calibration by position |
| Ice-time trend (last 5 vs last 30) | The model uses levels; trend may add something |
| Power-play time trend (last 5 vs last 30) | Same |
| Player beat his line, last 10 | Re-tests the rejected "beats their line" idea |
| DK line move, open to D | Nothing on Dec 20 |
| Opponent xGA, last 20 (MoneyPuck) | Nothing for shots on Dec 20; skipped if the MoneyPuck cache is missing |

## Ideas

| # | Date | Idea | Test | Result | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Nov | Challengers v3 and v4 | Forward log loss vs the champion | Neither beat the champion | Rejected |
| 2 | Nov 27 | DK prices SOG overs high | 3,434 lines vs no-vig | Overs 47.2% vs 49.3% (−3.7 to −0.5 pts) | Real but not bettable: unders still lose to the vig. Watched in calibration |
| 3 | Nov 29 | Pinnacle as the fair price | 729 lines, Brier vs DK no-vig | No difference; DK beat Pinnacle's fair price on 3.7% of majority sides | Rejected |
| 4 | Nov 30 | Drop over-2.5 sides from the majority list | Exploratory | −7.5u → +7.0u since Nov 30 | Watching; not bet |
| 5 | Dec 13 | 5+ of 7, in band (−150 or better) | One of about 12 slices | ROI +2.7% (−8.0% to +13.1%) through Dec 19 | Not proven; tracked daily |
| 6 | Dec 18 | Players who "beat their line" | Odd/even persistence; walk-forward top/bottom 20% | r = −0.08; ROI −8.1% (−14% to −2%) | Rejected (re-tested weekly) |
| 7 | Dec 18 | Shrink + team strength (challenger v5) | Paper test, `challenger_v5/PREREG.md` | 255 of 1,500 lines at Dec 19 | Paper test (ends Jan 31) |
| 8 | Dec 18 | Opponent blocking | Paper test v6; live in the champion's mean | Live by owner decision Dec 18 (`prereg/LIVE_BLOCKS_AMENDMENT_20261218.md`) | Live + paper test (v6) |
| 9 | Dec 18 | Opponent hits, takeaways, giveaways | Effect on SOG and points | −0.3% per SD (−2.3 to +2.0) | Rejected |
| 10 | Dec 18 | Opponent defense (MoneyPuck xGA) → assists/points overs | vs DK no-vig | +1.9 / +1.8 pts per SD | Paper test (`points_test`) |
| 11 | Dec 18 | Player rate model for assists/points | Paper | n/a | Paper test (`points_test`) |
| 12 | Dec 18 | Opponent defensemen (5v5 on-ice) → SOG | Beyond the live model | +0.9% per SD (−1.1 to +3.2); in/out −0.2% | Rejected |
| 13 | Dec 18 | Opponent defensemen → assists/points | vs DK no-vig | +2.1 / +2.3 pts per SD, both ranges above 0 | Lead; overlaps the points test's team xGA, so no separate test |
| 14 | Dec 18 | A forward vs one specific defenseman | Head-to-head 5v5 | Median 4.9 minutes, too thin | Rejected |
| 15 | Dec 20 | Opponent starts its backup goalie | Post-game starters, controls for back-to-backs and win probability | +10.8% shots (+3.8 to +19.1); an upper bound | Weakened. Re-checked Dec 21 (row 29) with the backup defined only from starts before the date: −0.2% (−4.4 to +4.3). Don't pre-register unless something new supports it |
| 16 | Dec 20 | PP1, line slot, lineup changes (DailyFaceoff) | Beyond the live model | −1.1% / −0.3% per SD / ±2% | Rejected |
| 17 | Dec 20 | Linemates' shots/60 | Beyond the live model | −0.3% per SD | Rejected |
| 18 | Dec 20 | Opponent 5v5/PK suppression, attempts, xGA → SOG | Beyond `opp_sa_r20` | Within ±1.1% per SD | Rejected (xGA re-tested weekly) |
| 19 | Dec 20 | Back-to-backs; travel of 2+ time zones | Beyond the live model | +1% to +5%, not significant | Watching (back-to-backs re-tested weekly) |
| 20 | Dec 20 | DK moneyline and game total | Beyond the live model | +2.4% / −1.7% per SD, not significant | In v5-B (paper) |
| 21 | Dec 20 | Arena scorer bias | Beyond the live model | −0.1% per SD; rink effects barely persist | Rejected |
| 22 | Dec 20 | DK line movement, open to D | vs D price | +0.25 pts, not significant | Rejected (re-tested weekly) |
| 23 | Dec 20 | Replace the 7-test vote with a 25/75 blend (25% model, 75% DK no-vig) | Calibrated Oct 17–Nov 22, tested Nov 23–Dec 19 | Log loss vs DK −0.0012 (−0.0021 to −0.0003); CLV of favored sides +0.22 pts. v6's forward window so far: +0.0022 (+0.0001 to +0.0040), worse than DK on 149 lines | Paper test (v6). Owner keeps the 7-test vote for the list |
| 24 | Dec 20 | Recalibrate the mean: log E[shots] = 0.11 + 0.86 × log(mu) | Fit on halves | Second-half log loss −0.0011; stable across halves | Paper sidecar since Dec 25 (`sidecars/cal1`, approved by the owner), the third shots test. Needs a `PREREG.md` and pins before its forward record counts |
| 25 | Dec 20 | Near-fair price rule: bet only when the blend's edge is ≥ 1 pt at DK no-vig or better | Exploratory (4 thresholds, 2 calibrations) | +5.9% (+1.8% to +9.7%) on 2,560 sides | Proposed hypothesis; needs a pre-registered forward test with real Novig fills |
| 26 | Dec 20 | Log every Novig quote, fill and close | Measures the price actually achievable, and adverse selection | n/a | Proposed |
| 27 | Dec 20 | Quarter-Kelly sizing on the blended edge (caps: 1% per side, 2% per game, 5% per day) | n/a | n/a | Proposed, only after a forward test passes |
| 28 | Dec 21 | Home ice | First weekly report, through Dec 19 | Shots +5.3% (z 2.2); over +2.5 pts (z 1.7) | Watching; below the bar |
| 29 | Dec 21 | Starting goalie quality: weak goalies keep games open, so shots rise | Exploratory, fixed before running (`research/goalie_quality/check.py`). Starters from NHL boxscores. Quality = shrunk save % before the game: (saves + 2000 × league sv%) / (shots against + 2000), z-scored. Three inputs: (a) opponent starter quality, (b) mean quality of both starters, (c) opponent starter is a backup (under 50% of his team's starts before the date, team has 5+ games); (c) is also run with an opponent back-to-back control. Each tested on shots beyond the live model mean and on the over beyond DK no-vig, game-clustered SE, bar \|z\| ≥ 3. Champion era, graded lines with status OK | 4,825 lines, 302 games (Oct 17–Dec 19). Shots beyond the model: (a) +0.3% per SD (−1.8 to +2.5); (b) −0.1% (−2.1 to +1.9); (c) −0.2% (−4.4 to +4.3); (c2) −0.6% (−4.9 to +3.9). Over vs DK: all within ±2.3 pts, \|z\| ≤ 1.4. Results in `research/goalie_quality/results.csv` | Rejected |
| 30 | Dec 25 | Penalties and referees (expected power-play time) | Candidate feature for Feb 1, 2027 R1 retrain (`research/r1_features/fetch_refs_penalties.py` pulls `gameInfo.referees` from `gamecenter/{gameId}/right-rail` and `summary.penalties` from `landing`) | Endpoints verified live Dec 25 | Queued for R1 (Feb 1, 2027) |
| 31 | Dec 25 | NHL EDGE zone starts / zone-time share | Candidate feature for Feb 1, 2027 R1 retrain (`research/r1_features/fetch_edge_zones.py` snapshots `zoneTimeDetails` from `edge/skater-detail/{playerId}/20262027/2` point-in-time) | Endpoint verified live Dec 25 (`offensiveZonePctg`, `offensiveZoneEvPctg`, `defensiveZonePctg`) | Queued for R1 (Feb 1, 2027) |

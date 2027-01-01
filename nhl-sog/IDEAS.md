# NHL idea log

Every model idea gets a row here, with the date, what was tested, the result and its status. Update rows in place. A new idea gets its row before it's tested.

## Rules
1. **The bar for exploratory tests is |z| ≥ 3.** More than 25 tests have been run this season, so anything near p = 0.05 is probably chance.
2. **Passing that bar earns a locked paper test, not a model change.** Each paper test needs a `PREREG.md` and a `FROZEN.sha1`, with the rule, start date, size and kill rule fixed before its first slate.
3. **At most two shots-on-goal paper tests run at once**, so each one gets enough games. Right now that's v5 and v6, which end at 1,500 lines from 100 games (about Jan 3). From the Jan 5, 2027 slate it's `pick_rule_test` and `sidecars/cal2` (rows 32–34). The assists/points test is a separate market.
   - Dec 30 note: R1's forward window (from Feb 2) is the scheduled refit check under rule 6 and the retrain plan, not an idea test, so it isn't counted against this cap. The owner can reverse this before Feb 2.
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
| 7 | Dec 18 | Shrink + team strength (challenger v5) | Paper test, `challenger_v5/PREREG.md` | 255 of 1,500 lines at Dec 19; 1,126 lines / 73 games at Dec 29 | Paper test (ends at 1,500 lines / 100 games, about Jan 3; Jan 31 is only the deadline). Dec 29 review: about 10–20% power for realistic effects, so a "no beat" isn't evidence against it |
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
| 24 | Dec 20 | Recalibrate the mean: log E[shots] = 0.11 + 0.86 × log(mu) | Fit on halves | Second-half log loss −0.0011; stable across halves | Retired Dec 30. The Dec 29 review found cal1 leak-free but contaminated (fit mixed raw and blocking-adjusted means, included Oct 11–16 and rebuilt rows, and `fit_cal1.py` rewrites `params.json` each run); its forward log isn't evidence. Replaced by the pre-registered `sidecars/cal2` (rows 33–34) |
| 25 | Dec 20 | Near-fair price rule: bet only when the blend's edge is ≥ 1 pt at DK no-vig or better | Exploratory (4 thresholds, 2 calibrations) | +5.9% (+1.8% to +9.7%) on 2,560 sides | Proposed hypothesis; needs a pre-registered forward test with real Novig fills |
| 26 | Dec 20 | Log every Novig quote, fill and close | Measures the price actually achievable, and adverse selection | n/a | Proposed |
| 27 | Dec 20 | Quarter-Kelly sizing on the blended edge (caps: 1% per side, 2% per game, 5% per day) | n/a | n/a | Proposed, only after a forward test passes |
| 28 | Dec 21 | Home ice | First weekly report, through Dec 19 | Shots +5.3% (z 2.2); over +2.5 pts (z 1.7) | Watching; below the bar |
| 29 | Dec 21 | Starting goalie quality: weak goalies keep games open, so shots rise | Exploratory, fixed before running (`research/goalie_quality/check.py`). Starters from NHL boxscores. Quality = shrunk save % before the game: (saves + 2000 × league sv%) / (shots against + 2000), z-scored. Three inputs: (a) opponent starter quality, (b) mean quality of both starters, (c) opponent starter is a backup (under 50% of his team's starts before the date, team has 5+ games); (c) is also run with an opponent back-to-back control. Each tested on shots beyond the live model mean and on the over beyond DK no-vig, game-clustered SE, bar \|z\| ≥ 3. Champion era, graded lines with status OK | 4,825 lines, 302 games (Oct 17–Dec 19). Shots beyond the model: (a) +0.3% per SD (−1.8 to +2.5); (b) −0.1% (−2.1 to +1.9); (c) −0.2% (−4.4 to +4.3); (c2) −0.6% (−4.9 to +3.9). Over vs DK: all within ±2.3 pts, \|z\| ≤ 1.4. Results in `research/goalie_quality/results.csv` | Rejected |
| 30 | Dec 25 | Penalties and referees (expected power-play time) | Candidate feature for Feb 1, 2027 R1 retrain (`research/r1_features/fetch_refs_penalties.py` pulls `gameInfo.referees` from `gamecenter/{gameId}/right-rail` and `summary.penalties` from `landing`) | Endpoints verified live Dec 25. Dec 29 test (row 35): opponent penalties taken, team penalties drawn, their product, power-play role interactions and referee crews (history retrievable from `right-rail`; pre-game posting unconfirmed). Only team penalties drawn cleared (z −3.0, opposite sign to the idea, fading) | Rejected. Couldn't enter R1 anyway: the retrain plan keeps the same 26 features, so new features need a challenger |
| 31 | Dec 25 | NHL EDGE zone starts / zone-time share | Candidate feature for Feb 1, 2027 R1 retrain (`research/r1_features/fetch_edge_zones.py` snapshots `zoneTimeDetails` from `edge/skater-detail/{playerId}/20262027/2` point-in-time) | Endpoint verified live Dec 25 (`offensiveZonePctg`, `offensiveZoneEvPctg`, `defensiveZonePctg`). Dec 29: the endpoints return season-to-date totals only and no snapshots were saved, so there's no point-in-time history; a faceoff-based zone-start proxy showed nothing (z −0.8) | Untestable for now. Would need daily snapshots from a start date (about 5,000 lines by early March). Couldn't enter R1 (26 features locked) |
| 32 | Dec 29 | 7-test vote audit: which tests matter, best threshold, better selection rules | All 7 votes rebuilt for 12,116 sides (matched logged `agrees_n` 2,325 of 2,325). About 85 candidate rules; walk-forward fits scored Nov 5–Dec 27. Edge = hit minus DK no-vig at D; CLV toward the side | **Over 1.5 at 5+:** +9.2 pts (+3.7 to +14.6), n 320, z 3.3; before lists existed +13.0 (n 77). **Model edge ≥ 4 pts:** edge +2.8, CLV +0.24 (z ≈ 7), positive 11 of 11 weeks. 5+ is the best threshold; 6–7 adds nothing; exactly 4 has none. Fitted vote models and performance weights were worse than DK. The opponent, lineup and line-move tests add nothing; line move costs CLV (−0.16, z −7). Market above 60%: edge near 0. One side per game doesn't help | Paper test `pick_rule_test` from Jan 5 (both rules, Bonferroni) |
| 33 | Dec 29 | The champion's mean is too spread out | Slope of shots on ln(mu); weekly walk-forward of mean fixes, dispersion variants and blend weights (about 28 tests) | Slope 0.876 (0.809 to 0.946), z −3.4. Walk-forward mean fix −0.0007 P(over) log loss, not significant. Dispersion by volume, generalized Poisson and refit or split blend weights: no gain. The fixed 25/75 blend is the only probability ahead of DK (−0.0008, −0.0016 to −0.0000) | Combined with row 34 into `sidecars/cal2` (paper, from Jan 5). Keep 25/75 as a display reference; don't refit it |
| 34 | Dec 29 | Pooled player shot rate: own past seasons, recent games weighted more | 8 rate estimators pre-declared, tuned on 2022–25 only, scored on 5,433 lines. Beyond the model (Poisson, offset log mu) and beyond DK | Best (half-life 50 games, last season × 0.7, light prior): z 5.1 beyond the model, still 4.5 after the spread control; beyond DK z 2.9 (below the bar). Shrinking toward position or role averages adds little. The ice-time review's rate half is the same signal | Combined with row 33 into `sidecars/cal2` (paper, from Jan 5). Not a betting signal |
| 35 | Dec 29 | New pre-game inputs: penalties and power-play chances, referee crews, zone starts, missing teammates, opponent even-strength vs penalty-kill suppression | 26 pre-declared tests, beyond the model and beyond DK | Only team penalties drawn (last 20) cleared: shots −2.8% per SD, z −3.0, opposite to the idea and fading (second half z −1.1). Missing same-position top teammate (real pre-game DailyFaceoff lineups): +4.5%, z 1.4. Knowing tonight's actual penalties would matter (z 6.1), but pre-game proxies barely predict them (r 0.13–0.17) | Rejected. Team penalties drawn: re-check forward only (Dec 28–Jan 31) at R1 time; pre-register only if it holds |
| 36 | Dec 29 | Two-step model: predicted ice time × shots per minute | Oracle ceiling, walk-forward TOI models, 54 tests | Knowing tonight's TOI would be worth −0.016 log loss, but pre-game models explain only 5–8% of the TOI swing. The TOI step adds nothing (z −1.2). The shot-rate half clears (z 4.7) but is row 34's signal. Nothing beats DK. The `recent_form.py` mean used as a list gate is worse than both the champion and DK | Rejected (TOI model). Rate part merged into row 34 |
| 37 | Dec 29 | Display-only card changes from the vote audit | n/a | Show model edge beside each side and sort by it; flag sides the market has above 60%; show the vote count without the line-move test | Proposed. Needs the owner's ask; no paper slot needed |
| 38 | Dec 31 | Drop or flip the line-move vote (it costs CLV: −0.16, z −7) | `research/kit/examples/move_vote.py`, all scored sides Oct 17–Dec 29 (in-sample: the audit used the same weeks) | Current 5+ of 7: edge +5.0, CLV +0.12 (n 913). Drop move (5+ of 6): edge +4.7, CLV +0.31 (n 348). Flip move: edge +1.0, CLV +0.39 (n 1,056); flipping costs −4.0 pts of edge (z −2.1) despite better CLV. The move is part of 565 of the 913 5+ sides | Rejected (flip). Drop: no edge gain, fewer sides; leave the vote as is |
| 39 | Dec 31 | Puck line paper model on the card (underdog +1.5, model edge 5+) | `research/kit/examples/puckline_review.py`: every 2026-27 game Oct 1–Dec 30 (573) with DraftKings open/close puck lines from ESPN's odds feed; frozen model, trained on 2021-22..2025-26, so out of sample | Worse than DK: log loss +0.027 vs close (z +3.3). No information beyond the close (coef −1.15, z −1.2). The model overrates +1.5 underdogs: 69.9% vs DK close 62.4% vs actual 62.2%, so almost every game shows a false 5+ pt edge. Card rule: 63-67, −14.2u at open prices, edge vs close −4.6 (z −1.1); bigger model edges did worse (10+ pts: −2.9). Live forward picks: 14-21, −8.6u | Recommend taking puck lines off the card (owner's call). Any fix (e.g. an empty-net / score-state margin model) needs a new frozen version and a fresh forward record |
| 40 | Jan 1 | 5+ of 7 defensemen (pairing from the DailyFaceoff slot in each pass's GATE file) | 5+ of 7 list sides Nov 5–Dec 31 joined to `ev_base` / `pp_base` (716 of 728); edge = hit − DK no-vig at D, game-clustered bootstrap; beyond the model and beyond DK on all 5,927 graded lines. About 30 slices looked at in this drill, so the bar matters | **All D: 112-58, +29.9u, edge +13.6 (+6.1 to +20.7), z 3.65** (136 games). Pairs 1–2: 103-51, +14.8, z 3.8; pair 3: 7-6. D on PP1: 79-43, z 3.0. Overs 72-39 and unders 40-19 both positive. Forwards on the same list: 304-254, −23.8u, edge +1.3 (z 0.6). On all lines, D (or any pair) predicts nothing beyond the model (z 1.3) or DK (z 0.1): not a general mispricing; it's how the 7 votes do on defensemen | Cleared the bar. Queued for the next shots paper test: both slots are full (`pick_rule_test`, `sidecars/cal2`) until they finish. Shown as a tag on the cards page meanwhile (display only) |
| 41 | Jan 1 | No bottom-six forward overs (DailyFaceoff line 3 or 4) | Same data as row 40 | 5+ of 7 F3+F4: 43-53, −21.0u, edge −9.4 (z −1.8); **overs 20-33, −18.6u, edge −16.8 (−29.9 to −3.8), z −2.5**. Line 4 alone 2-11 (n 13). Lines 1–2: 255-198, edge +3.3 (z 1.4). On all lines the champion runs 4.5% high on bottom-six shots (z −1.5 beyond the model; z −0.8 beyond DK) | Below the bar; watching. Tagged on the cards page. Calibration by line slot added to the R1 report (report only) |

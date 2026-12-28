# Pinnacle walk-forward score (NHL SOG, paper only)

Scored already-graded sides from Nov 5, 2026 on against Pinnacle historical odds from OddsPapi (`pinnacle+30`). Paper only: no bets were placed, frozen files were not touched, and no The Odds API credits were used.

## Ledger used

**Primary source:** `/workspace/nhl-sog/majority/graded_sides.csv` (mtime Nov 28, 2026, 11:43 PM PT). 1,013 sides from Nov 5 through Nov 28 (1,004 graded W/L + 9 voids).

This file **includes NHL.com boxscore corrections.** On Nov 28, `grade_majority.py` was changed to re-pull live boxscores for recent days so later NHL.com corrections override game-night values.

**Tester2's corrected snapshot** (through Nov 27 only) is `/workspace/bettingapp-export/nhl-sog/majority/graded_sides.csv` (mtime Nov 28, 2026, 6:57 AM PT): 925 sides (917 W/L + 8 voids). Through Nov 27 the live ledger is identical to this snapshot, field for field:

- overall 474-443
- exactly 5 of 7, in-band: 83-70, +5.35u (the audit's 83-70 +5.4u is this group, units rounded)
- 5 or more of 7, in-band: 96-83, +4.41u

No ledger under `/workspace/tester2-review` was newer than Nov 26, so that corrected snapshot (and the current live file, which matches it through Nov 27) is the Tester2-corrected source.

The live ledger also adds the Nov 28 slate (88 sides: 48-39-1). Those sides are included in the Pinnacle score.

**Reconciliation vs the pre-correction bak** (`majority/graded_sides.csv.bak_20261128`): 15 sides have a different `actual`; 4 also flip W/L, all L to W. Full list: `ledger_boxscore_corrections.csv`.

Flips: Adrian Kempe UNDER 2.5 (4/7 in-band), Boone Jenner OVER 1.5 (4/7 in-band), Filip Hronek OVER 1.5 (6/7 in-band), Logan Cooley OVER 1.5 (4/7 in-band). Hronek is the flip that moves 5-or-more in-band from 95-84 to 96-83 through Nov 27. Exactly 5/7 in-band is unchanged at 83-70.

## Method

1. Walk-forward primary: Pinnacle's last active over and under at our line with `createdAt` at or before that side's D-snapshot `captured_utc`. If either leg is missing, the side is marked `no Pinnacle price at snapshot` and excluded, with no fallback. The pair is de-vigged multiplicatively (normalize 1/decimal). EV% vs fair is `(DK decimal × Pinnacle fair probability − 1) × 100`. "DK beat Pinnacle fair" means that EV is positive. "Pinnacle-favored side" means fair probability on our side is above 50%.
2. Secondary (close / CLV-style): the same comparison using the last active tick strictly before OddsPapi `trueStartTime`. Every matched side had a close pair.
3. If Pinnacle's line for that player is not our line, the side is excluded. Lines are not converted, and no prices are invented.
4. Player IDs were mapped from one `GET /v4/players?sportId=15` call (729 NHL-roster names, all 32 teams) and matched on normalized name plus team. Conservative first-name aliases (Mitch/Mitchell, Max/Maxim, Mike/Michael, Ben/Benjamin, Jake/Jacob, Egor/Yegor) and a comma-swap for OddsPapi's "Danila, Yurov" form were used only when the result was unique. Two Elias Pettersson sides were left unmatched because Vancouver has both Elias Fredrik and Elias Nils in the directory. Names missing from the directory were not guessed: Connor Bedard (3), Pavel Dorofeyev (3), Mathieu Olivier (3), Kirill Marchenko (2), and one each of Nick Robertson, Quinn Hughes, Nick Schmaltz, Kiefer Sherwood, Erik Gustafsson, Kyle Palmieri, and Beckett Sennecke.

Official skipped sides are every unique Fliff-check side in `picks/202611*_post.txt` from Nov 5 on (148 unique sides from 152 posts). From Nov 5 on, `card_decisions.csv` has only list-level NO BETS rows, so none of these were bet. Official W/L uses actual SOG in `graded/<date>.csv` even when official status is `VOID_noC` (those rows still have shot counts). Two Nov 29 Fliff checks — Ryan Donato OVER 1.5 and Brock Faber UNDER 2.5, Minnesota Wild at Chicago Blackhawks — are excluded as not yet graded. Official card sides from Nov 5 on: none (the only `card` rows in `card_decisions.csv` are from October).

## Quota

6 billable OddsPapi requests used on this key in total (4 from the coverage test, plus 1 `/v4/fixtures` for NHL Nov 5–25 and 1 `/v4/players`). 244 of 250 remain. Historical-odds for 122 games (113 new, 9 reused) did not use quota. Account checks are free.

## Results

All times and file mtimes are America/Los_Angeles. Units are flat 1u at the recorded DK price.

### (a) Majority of tests — all graded sides (Nov 5–28)

N input 1,013; matched 784; excluded 229.

Excluded by reason: name in the directory but no Pinnacle SOG for that player in that game 129; line differs 70 (mostly our 1.5 vs Pinnacle 2.5, or 2.5 vs 1.5); name not in the OddsPapi directory 18; no Pinnacle price at snapshot 10; ambiguous name 2.

- W-L-P **390-387-7**; units at the DK price **−65.87u**
- DK beat Pinnacle's snapshot fair price on **29 of 784 (3.7%)**; average EV vs fair **−6.44%**
- Sides that beat Pinnacle: 10-19, −8.52u; sides that did not: 380-368, −57.35u
- Close: DK beat Pinnacle's close fair price on 44 of 784 (5.6%); average EV vs close −6.15%

### (a) exactly 4 of 7, in-band

N input 502; matched 414; excluded 88.

W-L-P **195-217-2**; **−33.06u**. DK beat fair on 24 of 414 (5.8%); average EV **−6.05%**. Beat: 9-15, −5.52u; did not: 186-202, −27.53u.

### (a) exactly 4 of 7, outside-band

N input 202; matched 142; excluded 60.

W-L-P **75-67-0**; **−23.65u**. DK beat fair on **0 of 142**; average EV **−7.34%**.

### (a) exactly 5 of 7, in-band

N input 169; matched 133; excluded 36. This matched sample is above the 100-side bar.

W-L-P **68-62-3**; **−2.03u**.

- DK beat Pinnacle's snapshot fair price on **4 of 133 (3.0%)**; average EV vs fair **−6.67%**
- Sides that beat Pinnacle: 1-3, −2.00u; sides that did not: 67-59, −0.03u
- Close: DK beat close fair on 6 of 133 (4.5%); average EV vs close −6.41% (those 6 went 4-2, +1.97u)

### (a) exactly 5 of 7, outside-band

N input 92; matched 60; excluded 32.

W-L-P **34-24-2**; **−4.46u**. DK beat fair on 1 of 60 (1.7%); average EV **−5.95%**.

### (a) exactly 6 of 7, in-band

N input 27; matched 23; excluded 4.

W-L-P **11-12-0**; **−2.13u**. DK beat fair on **0 of 23**; average EV **−7.16%**.

### (a) exactly 6 of 7, outside-band

N input 15; matched 9; excluded 6.

W-L-P **5-4-0**; **−0.93u**. DK beat fair on **0 of 9**; average EV **−8.47%**.

### (a) exactly 7 of 7, in-band

N input 1; matched 1; excluded 0.

W-L-P **1-0-0**; **+0.80u**. DK did not beat fair (EV −5.57%). Sample of 1.

### (a) exactly 7 of 7, outside-band

N input 5; matched 2; excluded 3 (all line differs).

W-L-P **1-1-0**; **−0.41u**. DK beat fair on 0 of 2; average EV **−5.28%**.

### (a) 5 or more of 7, in-band

N input 197; matched 157; excluded 40. This matched sample is above the 100-side bar.

W-L-P **80-74-3**; **−3.36u**.

- DK beat Pinnacle's snapshot fair price on **4 of 157 (2.5%)**; average EV vs fair **−6.73%**
- Sides that beat Pinnacle: 1-3, −2.00u; sides that did not: 79-71, −1.36u
- Close: DK beat close fair on 6 of 157 (3.8%); average EV vs close −6.36% (those 6 went 4-2, +1.97u)

For comparison, the full ledger (including sides we could not match to a Pinnacle line) is 105-88, +6.54u through Nov 28, and 96-83, +4.41u through Nov 27.

### (b) Official skipped sides (Fliff-check sides posted Nov 5 on; every list was NO BETS)

N input 148 unique sides; matched 109; excluded 39 (no Pinnacle SOG 20; line differs 12; name not in directory 4; not yet graded 2; no Pinnacle price at snapshot 1).

W-L-P **57-52-0**; **−5.06u**.

- DK beat Pinnacle's snapshot fair price on **5 of 109 (4.6%)**; average EV vs fair **−5.41%**
- Sides that beat Pinnacle: 2-3, −0.15u; sides that did not: 55-49, −4.91u
- Close: DK beat close fair on 5 of 109 (4.6%); average EV vs close −5.28%

### (c) Official card sides from Nov 5 on

N = 0. No official card plays after October. Nothing to score.

## Verdict

The 5-of-7 in-band group, and the 5-or-more in-band group, did **not** beat the sharp price. They ran hot relative to Pinnacle.

On the walk-forward sample we could actually score (133 sides for exactly 5/7 in-band, 157 for 5-or-more; both above the 100-side bar), DraftKings beat Pinnacle's no-vig snapshot price on only 3.0% and 2.5% of sides, and the average EV vs that fair price was about −6.7%. The matched 5/7 in-band sides went 68-62-3 for −2.03u; 5-or-more in-band went 80-74-3 for −3.36u. Almost all of the raw-ledger profit in these groups sits on sides that were still worse than Pinnacle's fair price. That is what running hot looks like: a slightly winning W-L at a systematically worse-than-sharp number, not an edge over the sharp book.

This is a description of the sample, not a significance claim. 100 graded sides is the bar for considering a shadow; these matched groups clear that count, but the price comparison is one-sided against us.

The official Fliff-check skips show the same pattern (57-52, −5.06u, 4.6% beat fair, average EV −5.41%).

## Output files

- `/workspace/nhl-sog/oddspapi_test/score/pinnacle_sides.csv` — one row per side, including exclusions
- `/workspace/nhl-sog/oddspapi_test/score/excluded_sides.csv` — exclusions only
- `/workspace/nhl-sog/oddspapi_test/score/summaries.json` — machine-readable group stats
- `/workspace/nhl-sog/oddspapi_test/score/ledger_boxscore_corrections.csv` — the 15 actual diffs vs the pre-correction bak
- `/workspace/nhl-sog/oddspapi_test/score/score_pinnacle.py` — scorer
- Raw historical pulls: `/workspace/nhl-sog/oddspapi_test/hist/` (122 fixture files)
- Player directory cache: `/workspace/nhl-sog/oddspapi_test/07_players_sport15.json`

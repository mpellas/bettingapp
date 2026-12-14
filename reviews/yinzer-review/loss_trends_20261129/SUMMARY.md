# Shooter-level loss trends (NHL SOG paper sides)

Paper only. Built 2026-11-29 PT (America/Los_Angeles) from local nhl-sog ledgers.
No live API calls, no invented prices or closes, no edits to live or frozen files.

Rebuild the CSVs with `python3 analyze_loss_trends.py`. This narrative matches
those outputs (baselines, W-L, units, Wilson 95% intervals).

## Groups and baselines

- **Official card / FINAL CALL**: 12-6 (18 graded), +3.27u at captured price (ROI +18.2%), win% 66.7% (n=18, too small to tell from luck). Same 18 sides as `graded/three_records_sides.csv` bucket `card` (ledger was +3.30u at DK list price; two Fliff offers slightly change units). No official card plays after 2026-10-27.
- **Majority-of-tests list (4+ of 7)**: 522-482 (1004 graded, 9 voids), -62.41u at captured price (ROI -6.2%), win% 52.0% (Wilson 95% 48.9%–55.1%). Ledger `majority/graded_sides.csv`, 2026-11-05 through 2026-11-28.
- **All scored in-band sides** (one model side per player-game-line, posted price no worse than -150): 1262-1355 (2617 graded, 18 voids, 22 ungraded), -174.78u (ROI -6.7%), win% 48.2% (Wilson 95% 46.3%–50.1%). Date window 2026-10-17 through 2026-11-28. Sheets list both market sides; this group keeps one side (a Fliff-check/DK-bet row if one exists, otherwise the side with the larger model-minus-no-vig edge) and only if that side is in band. 2438 of 2657 in-band rows were Skipped on the sheet (model lean that did not clear the gates). The 219 listed Fliff-check sides in this set went 113-104, -4.91u.

## What actually stands out

At most a few slices are worse than their group baseline in a way that is hard to chalk up to luck. Team and slot flags with n around 30 are listed only as weak candidates.

1. **OVER 2.5 is the one shooter/line pattern that repeats in both large groups.**
   - Majority: OVER 2.5 went 72-99 (n=171), 42.1% (Wilson 35.0%–49.6%), -27.90u. The 49.6% upper bound is below the 52.0% majority baseline. It is still 68-94, 42.0% (34.6%–49.7%), -27.27u after dropping Colorado Avalanche shooters. Forwards 61-83; defense 11-16 (n=27, too noisy alone). UNDER 2.5 was 75-69, -17.67u. All 2.5 lines together were 147-168, -45.57u — most of the majority unit hole. 1.5 lines were 349-289, -14.04u.
   - In-band model sides: OVER 2.5 went 150-207 (n=357), 42.0% (Wilson 37.0%–47.2%), -49.42u, still 141-194, 42.1% without COL or VAN shooters. In-band OVER overall was 495-583 (45.9%, 43.0%–48.9%), -108.84u; UNDER was 767-772 (49.8%), -65.94u.

2. **Official-card losses (all six; the group is too small for a trend):**
   - Anders Lee (UTA), OVER 1.5, Pittsburgh Penguins at Utah Mammoth (20261019_1518), 1 shot, -150 DK, -1.00u
   - J.T. Miller (NYR), UNDER 1.5, Anaheim Ducks at New York Rangers (20261019_1247), 2 shots, +125 DK, -1.00u
   - Emmitt Finnie (DET), OVER 1.5, Detroit Red Wings at Calgary Flames (20261024_1609), 0 shots, -105 DK, -1.00u
   - Jesper Bratt (NJD), OVER 1.5, Los Angeles Kings at New Jersey Devils (20261024_0922), 0 shots, -190 DK, -1.00u
   - Sebastian Aho (CAR), OVER 2.5, Carolina Hurricanes at St. Louis Blues (20261024_1307), 1 shot, +100 DK, -1.00u
   - Tom Wilson (WSH), UNDER 2.5, Buffalo Sabres at Washington Capitals (20261024_1307), 3 shots, -200 DK, -1.00u
   Unders on the official card were 10-2, +5.81u; overs 2-4, -2.54u. That split is descriptive only (n=18).

3. **Team of shooter, in-band only (may be game-level; Tester2 owns that):** Colorado Avalanche shooters 38-75 (n=113, 13 games), 33.6% (Wilson 25.6%–42.7%), -38.63u; Vancouver Canucks shooters 20-39 (n=59, 11 games), 33.9% (Wilson 23.1%–46.6%), -20.65u. Both upper bounds sit below the 48.2% in-band baseline. Majority COL was 11-18 (n=29), -8.68u, but its Wilson interval (22.7%–56.0%) still includes the 52% majority baseline.

4. **Weak majority-only candidate, not distinguishable from luck:** slot `F_3rd+PP1` went 13-17 (n=30), -7.19u (ROI -24.0% vs group -6.2%). Wilson 27.4%–60.8% includes the baseline. Porter Martone (PHI) is 1-5 of that slice (mostly OVER 1.5). Do not treat this as a rule.

5. **What did not stand out on the majority list (n large enough to look):** forwards 418-386 and defense 104-96 are both 52.0%. Daily Faceoff f1/f2/f3 and PP1/PP2 are all near the 52% baseline (f4 is 5-12, n=17, too small). Agree 5-of-7 was 143-112, -0.61u; 4-of-7 was 355-346, -56.34u. Position, TOI, volume, and edge buckets with n≥20 do not have a Wilson upper bound below the majority baseline.

## Notable repeat losers (majority list)

Full lists are in `repeat_losers.csv`. These are the majority names with 4+ losses or a 0-fer of 3+; each n is still small.

- Tommy Novak (PIT): 0-6, -6.00u, mixed OVER/UNDER (the side flipped and both lost)
- Morgan Geekie (BOS): 0-5, -5.00u, all UNDER (he kept clearing the line)
- Porter Martone (PHI): 1-5, -4.33u, mostly OVER 1.5
- Jake Guentzel (TBL): 1-5, -4.20u
- Joel Eriksson Ek (MIN): 2-5, -3.36u
- Brayden Schenn (NYI): 0-4, -4.00u, all OVER 1.5
- Matt Coronato (CGY): 0-4, -4.00u
- Mavrik Bourque (NSH): 0-4, -4.00u
- Sidney Crosby (PIT): 0-4, -4.00u, all OVER 2.5 (fits the line-side pattern above)

Official card: no player with 2+ losses (Maxim Shabanov (MIN) was 2-0).

## Data gaps

- Official card n=18 is below the n<20 rule; no shooter-level split of the official card can be separated from luck.
- Majority ledger starts 2026-11-05; the in-band sheet universe starts 2026-10-17. They are not the same window.
- 22 in-band sides from 2026-11-29 (Minnesota Wild at Chicago Blackhawks, Vancouver Canucks at Boston Bruins) stay ungraded: IDs were filled, but there is no `graded/20261129.csv` and this run does not call the live NHL API, so today's games are not treated as finished.
- Daily Faceoff even-strength line is missing on 2 of 1004 majority and 13 of 2617 in-band graded sides. `pp_now` is blank on 83 majority and 239 in-band sides; many of those are genuinely not on a PP unit, so this is not all missing data.
- Team and pregame F/D position are filled for every graded official, majority, and in-band side.
- 9 majority voids (push or DNP) are out of the W-L totals, as are 18 in-band voids.

## Definitions and caveats

- Official card = `graded/three_records_sides.csv` bucket `card` (FINAL CALL marker or an explicit card/hold row, not list-level NO BETS). Confirmed no official card sides after 2026-10-27 (and none from Nov 5 on, matching NOTES.md).
- Majority = `majority/graded_sides.csv` as already graded. Units are the ledger's captured-price units (Fliff if offered at the listed line, else DK). Shop-at and later re-pulls are never used.
- In-band units use the same captured-price rule. This group is a model-side diagnostic, not the official card; most rows were Skipped on the sheet. Listed Fliff-check in-band (113-104, -4.91u) is the closer "would have been posted" subset and does not show a clear OVER split (34-35 overs, n=69).
- Win% is not comparable across price buckets because juice differs; ROI is the better comparison there. The +101 to +150 majority slice has a low win% but nearly the same ROI as the group, so it was not flagged.
- Buckets with n<20 are reported in `bucket_stats.csv` but marked too small. Even n≥20 slices can share the same games. This file does not do game-level analysis.
- Position is the pregame D-capture `slot` (F vs D). Daily Faceoff line/PP are `ev_now` / `pp_now` from the same-pass GATE file. TOI is pregame `toi_r5`. Volume is model mu. Edge is model minus no-vig, in probability points, on the taken side.
- Every player mention includes their team abbreviation from a local source (GATE `team_dfo`, else `shadow/s2026_live.pkl` / `majority/shadow_volume.csv`).

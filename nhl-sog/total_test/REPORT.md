# NHL book game total vs SOG props: paper test (Dec 21, 2026)

Paper only. Read-only on all pipeline files. Nothing wired into cards, gates or routines. Frozen champion c3ab760178 untouched; verify_freeze.py: ok (56 files).

## Data inventory
- Graded SOG lines: graded/2026*.csv, Oct 11 - Dec 20, 2026. 6,194 lines; kept 6,129 (dropped 46 VOID_dnp, 19 VOID_pulled_before_close; kept 760 VOID_noC, which have shot counts). 385 games. 12,258 sides.
- DK opening totals: ESPN public odds feed (provider 100), fetched read-only into total_test/espn_odds/ (414 events). Open line + open over/under juice for all 385 graded games. Matches cache_t1/espn_totals.csv open/close on all 143 overlapping games and matches gamelines open line/juice on all 205 gamelines games.
- D-pass totals (decision snapshot, 150-210 min before puck drop, with juice): captures/*/gamelines/, 1,849 files, 205 games, Nov 22 - Dec 21. D-tag: 851 snapshots / 197 games; C-tag (close window): 998 / 180 games. 176 of 385 graded games (Nov 22 - Dec 20, 2,754 lines) have a D-pass total; its capture time equals the graded decision capture exactly.
- Gap: 66 graded games Nov 9 - Nov 22 have no D-pass total on file; only open (pick-time) and ESPN close.
- Close totals: ESPN close for 385/385 graded games; used descriptively only, never as a pick-time input.
- Totals are only 5.5 or 6.5 (open: 105 games at 5.5, 280 at 6.5). No 6.0 games.
- 2025-26 history: cache_t1/espn_totals.csv s2025, 1,313 games (open 1,310, close 1,309; 937 DK, 376 ESPN BET), no juice. Joined to 2025-26 champion-recipe predictions (/workspace/nhl-feature-tests-20261103/preds_2025_26.pkl): 46,562 player-games, 1,309 games. No prop prices exist for past seasons.

## As-of rule
Pick-time total = D-pass snapshot when captured (Nov 22 onward), else the DK open. Open-to-close movement is descriptive only.
Steam = change in implied expected total from open to D-pass; implied = line + 2.36 * Phi^-1(no-vig P(over total)); toward Over if > +0.10, toward Under if < -0.10, else flat. D games: 30 toward Over, 97 flat, 49 toward Under.
Prices: actual DK decision price; units = flat 1u. Band: price >= -150.

## Main results (see bucket_results.csv, contrasts.csv, oos_results.csv, hist_2025_26_results.csv)
See final summary.

## Results summary
All sides, pick-time total: UNDER >=6.5 2272-2092 (52.1%), -192.28u, ROI -4.4%, resid vs champ -0.002, vs DK +0.013; UNDER <=5.5 892-873 (50.5%), ROI -7.2%, vs DK +0.001. OVER >=6.5 2092-2272 (47.9%), ROI -9.2%; OVER <=5.5 873-892 (49.5%), ROI -7.5%.
Contrasts (UNDER, >=6.5 minus <=5.5): ROI +0.028 [-0.026, +0.082]; resid vs DK +0.012 [-0.018, +0.040]. OVER: ROI -0.017 [-0.073, +0.039].
Steam toward Over, all sides: UNDER ROI -7.8% vs -4.5% flat / -11.1% toward Under; OVER ROI -4.8% vs -9.6% flat / -4.6% toward Under.
OOS (walk-forward weekly, ridge logit): adding total/steam never improves log-loss beyond noise; the 25/75 audit blend stays best.
2025-26: over-hit residual vs champion +0.0053 (>=6.5) vs -0.0030 (<=5.5); difference CI [-0.0006, +0.0174].

# Extra NHL paper models — backtest (22 Nov 2026, rerun after review)

**Rerun 22 Nov 2026, evening, after a code review.** Every number below comes from one full run of the committed
`train_and_backtest.py` (`backtest_results.json`, ~30 s; nothing is hard-coded or reused). The data was refetched
with the fixed `fetch_extra_stats.py` (team rows keyed by game and team; stats through 21 Nov 2026).
All priced results are the **selection period** (games through 22 Nov 2026, seen before saves was chosen for
tracking). They are in-sample and do **not** count toward the ~100-side bar. Only forward shadow sides from
23 Nov 2026 on count (`grade_shadow.py` → `shadow/forward_picks.csv`).

Train 2021–2025, 2026 held out. Units only at real captured DraftKings prices.
Price band enforced only at the −150 end (−155 or worse is outside). All three
models stay in shadow (`models_extra/shadow/`), off the real SOG card, until
~100 graded in-band sides (and a review). No prices were invented or backfilled.

## Player points O/U

Uses skater game logs from the NHL stats API (goals/assists/points, TOI) merged
with PP TOI / attempts from existing `data/s20xx.pkl`. LightGBM Poisson + NB
with as-of rolling points/goals/assists/shots/TOI/PP, career means, rest, B2B,
home, defense flag, opponent points allowed and team points for (prior 20).
Leakage test passed. The rerun reproduces these numbers exactly: walk-forward is computed in the run, not
hard-coded.

Walk-forward (outcome only, no DK prices): MAE 0.52–0.53, mean predicted
matches mean actual (~0.45–0.47).

2026 OOS: 13,166 skater-games, MAE 0.533, mean μ 0.462 vs actual 0.479.

**Corrected late 22 Nov.** The join had a ±1-day fallback. It attached a player's back-to-back game prediction
to 19 picks on 22 Nov lines whose own game was past the data cutoff, so it was removed. Same model file
(md5 8f97e98f…), same pick rule:

- All: 140-185 (43.1%), −52.96u, ROI −16.3%, vs 52.0% BE, n=325
- In band (price ≥ −150): 103-137 (42.9%), −23.58u, ROI −9.8%, vs 46.9% BE, n=240
- Outside band: 37-48, −29.37u, n=85

The forward grader reproduces these picks exactly (325/325, same side and price) with the same `points.txt`.
PP TOI comes from `data/s20xx.pkl`. Without those files it used to be zero-filled silently, and the same model
then averages 0.375 instead of 0.462 (Tester1's cross-check). Training now refuses rows with no PP TOI,
and `grade_shadow.py` holds points picks that depend on missing PP TOI.

Earlier (superseded) numbers, for the record:

- All: 141-189 (42.7%), −56.38u, ROI −17.1%, vs 52.0% break-even, n=330
- In band (price ≥ −150): 103-140 (42.4%), −26.58u, ROI −10.9%, vs 47.0% BE, n=243
- Outside band: 38-49, −29.80u, ROI −34.3%, n=87

The model shrinks toward the league mean and systematically fades market
favorites (stars on 0.5). Early priced results are clearly negative. Leave in
shadow only; do not promote. Already past 100 in-band sides.

## Goalie saves O/U

Uses NHL goalie game logs (saves, shots against, TOI, prior starter rate) plus
opponent shots-for / team shots-against from team games. LightGBM Poisson + NB.
Same-game `gamesStarted` is not a feature (that would leak). Leakage test passed.

Walk-forward: MAE 5.4–5.8 saves, mean μ tracks actual (~24–26).

2026 OOS: 753 goalie-games, MAE 5.41, mean μ 22.27 vs actual 23.48.

Priced backtest (DK D prices, 108 of 115 unique O/U lines joined):

- In band (all 64 priced picks were in band): 39-25 (60.9%), +8.22u, ROI +12.8%, vs 53.7% BE

**Superseded.** The 64-side run above used team data that had only one team row per 2026 game (the
de-duplication bug). About half the goalies had no opponent shot features, so predictions ran 1.2 saves low, and
59 of 64 picks were unders.

Rerun with complete team data:

- 2026 OOS mean μ 23.17 vs actual 23.48 (bias +0.31 saves, was +1.21)
- In band (all priced picks in band): 34-21 (61.8%), +8.05u, ROI +14.6%, vs 53.5% BE, n=55
- Sides: 48 unders (29-19, +6.00u), 7 overs (5-2, +2.06u)
- By model edge: 0–3% 12-4 +5.95u; 3–6% 14-9 +3.24u; 6–10% 5-6 −1.60u; 10%+ 3-2 +0.47u (bigger edges did not earn more)
- Hit rate vs break-even: z ≈ 1.2 (not statistically meaningful)

Bias-corrected variant `saves_bc` (separate shadow row; μ + mean(actual − μ) over 2026 goalie-games strictly
before the game date, min 50): 29-21 (58.0%), +4.20u, ROI +8.4%, n=50 (39 unders, 11 overs).

In-sample selection-period only. Track both rows in shadow; the bar counts forward sides from 23 Nov on.

## Game puckline

Uses team GF/GA and shot rates from the NHL stats API, all seasons fetched by `fetch_extra_stats.py` (two team rows per game, checked). Two
Poisson LightGBM models (home GF, away GF) → P(cover −1.5) under independent
Poissons. Leakage test passed. Train 6,469 games; 2026 OOS 372 games (reproduced from the fixed fetch: 744 team rows, 2 per game; identical to the earlier data).

No DraftKings puckline prices existed before the 22 Nov 2026 capture went live
(first live snapshot: CHI @ VAN, C window, 4:32 PM PT). Units/ROI are therefore
not available yet. Outcome-only:

- Train cover rates (2021–2025): home −1.5 32.8%, home +1.5 72.7%, away −1.5 27.3%
- Walk-forward predicted P(home −1.5) 0.30–0.31 vs actual 0.30–0.35; margin MAE ~2.11
- 2026 OOS: actual home −1.5 30.1% vs predicted 29.0%; margin MAE 2.10

A raw cover-rate rule without prices is not a betting result — +1.5 covers ~70%
of the time but is heavily juiced (tonight VAN +1.5 was −265). Track in shadow
as D/close prices accrue from tonight forward; judge on units once a priced
sample exists.

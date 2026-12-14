# Game-level loss trends (Tester2) — Nov 29, 2026

Paper only. Read-only on `nhl-sog`. No frozen file, prereg, `track.py`, or `pregame.py` was changed. No `--rescore` and no paid API calls.

Blowout, empty-net, final margin, and overtime flags are **post-game descriptors**. They can explain a loss after the fact. They cannot be used as a pregame filter.

## Canonical graded records

From `NOTES.md` (Nov 29 ~4:50 PM PT) and the Oct 31 room rule in `three_records.py`:

| Record | File | Filter | SHA256 (first 16) | Result |
|---|---|---|---|---|
| Official final card (b)(i) | `/workspace/nhl-sog/graded/three_records_sides.csv` | `bucket == "card"` | `7bfeb6bd908fc142` | 18 sides, 12-6 (66.7%, Wilson 43.7–83.7%), +3.30u, 13 games, 20261018–20261027 |
| Majority list (primary ledger) | `/workspace/nhl-sog/majority/graded_sides.csv` | settled W/L only (9 voids dropped) | `8d6b285ce6f76723` | 1004 sides, 522-482 (52.0%, Wilson 48.9–55.1%), -62.41u, 122 games, 20261105–20261128 |

`NOTES.md` states there have been no official card sides from Nov 5 on; later `card_decisions.csv` rows are list-level NO BETS. `three_records.py` was not re-run, because it would write into `graded/`. The sides file still matches the official 18-side, 12-6, +3.30u card.

Also reported, not used as the official record:

- Majority in-band: 693 sides, 346-347 (49.9%, Wilson 46.2–53.6%), -27.93u, 121 games, 20261105–20261128
- Majority exactly 5/7 in-band (watched subgroup): 165 sides, 91-74 (55.2%, Wilson 47.5–62.5%), +7.77u, 94 games, 20261105–20261128
- Majority 4/7 in-band: 500 sides, 241-259 (48.2%, Wilson 43.9–52.6%), -34.47u, 120 games, 20261105–20261128
- Majority 6+/7 in-band: 28 sides, 14-14 (50.0%, Wilson 32.6–67.4%), -1.23u, 23 games, 20261105–20261128 (too small)

Player team and home/away are joined from `/workspace/nhl-sog/data/s2026.pkl` (`fcbcf26cc80829b5…`). Scores, start times, empty-net goals (`goalModifier` contains `"empty"`), back-to-backs, and walk-forward shots-against come from the free NHL scoreboard (`api-web.nhle.com/v1/score/YYYY-MM-DD`), cached in `raw/nhl_score/`. Regular season only (`gameType == 2`). Opponent shot suppression is that opponent's shots against per game from **games before that date only**, bucketed into terciles of every team's entering-SA as of that morning (teams with at least 5 prior GP). No leakage.

Joins: 0 unmatched teams and 0 unmatched games on both ledgers. All 18 official and all 1,004 settled majority sides got a complete pregame feature set except market totals/spreads (see below).

## Pregame totals and spreads

Used only where a **local pregame** DraftKings snapshot exists: `captures/<date>/gamelines/` with `minutes_to_start > 0`, preferring the D-window capture closest to puck drop. ESPN event IDs were mapped to NHL `gameId` via `graded/` and `picks/` CSVs.

- 53 events had a usable pregame DK line; 52 mapped to a `gameId`. The one unmapped event is Chicago at Vancouver on Nov 22 (event 401892772), which is not in the majority ledger.
- Majority sides with a pregame total and puckline: **387 of 1004** (captures begin Nov 23).
- Official card sides with a pregame total: **0 of 18** (official card is Oct 18–27, before those captures).
- Not used: `cache_t1/espn_totals.csv` "live" rows (143) have no capture time and no provider; its s2025 rows are the wrong season. Older SOG D-captures do not store DK game totals or pucklines. OddsPapi files here are player-shot histories, not game lines.
- Missing lines are labeled `total_unavailable` / `line_unavailable`. Nothing was filled in.

## Method

For each split: n, W-L, win%, units at the ledger DK price, Wilson 95% interval, that group's share of losses vs share of wins, and a binomial tail against the universe baseline win%. A pattern is **flagged worse** only if n≥30, win% is at least 8 points below baseline, and either the Wilson upper bound is below baseline or the one-sided p-value is <0.05. Smaller groups are shown and marked too small. Over vs under is computed inside each split.

Puck-drop buckets are in America/Los_Angeles: early afternoon (before 4:00 PM), 4 PM (4:00–4:59), 5–6 PM (a leftover window the brief did not name, kept separate so it is not folded into 4 PM), and 7 PM+.

## Official card

n=18 is too small for any game-level claim. Direction only, for completeness: home 6-4 (+0.15u) vs away 6-2 (+3.15u), same home/away tilt as the majority list. Every official split is below the n≥30 bar.

| split | level | side | n | W-L | win% | units | vs base | loss−win share | p (worse) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | all | 8 | 6-2 | 75.0% | +3.15 | +8.3 pp | -16.7 pp | 0.805 | too small |
| home_away | home | all | 10 | 6-4 | 60.0% | +0.15 | -6.7 pp | +16.7 pp | 0.441 | too small |
| back_to_back | neither_b2b | all | 17 | 11-6 | 64.7% | +2.50 | -2.0 pp | +8.3 pp | 0.522 | too small |
| back_to_back | opp_b2b | all | 1 | 1-0 | 100.0% | +0.80 | +33.3 pp | -8.3 pp | 1.000 | too small |
| puck_drop_pt | 4pm | all | 7 | 4-3 | 57.1% | +0.27 | -9.5 pp | +16.7 pp | 0.429 | too small |
| puck_drop_pt | 5_6pm | all | 7 | 6-1 | 85.7% | +3.32 | +19.1 pp | -33.3 pp | 0.942 | too small |
| puck_drop_pt | 7pm_plus | all | 1 | 0-1 | 0.0% | -1.00 | -66.7 pp | +16.7 pp | 0.333 | too small |
| puck_drop_pt | early_afternoon | all | 3 | 2-1 | 66.7% | +0.71 | +0.0 pp | +0.0 pp | 0.704 | too small |
| opp_shot_suppression | opp_average | all | 11 | 7-4 | 63.6% | +1.00 | -3.0 pp | +8.3 pp | 0.527 | too small |
| opp_shot_suppression | opp_leaky | all | 2 | 0-2 | 0.0% | -2.00 | -66.7 pp | +33.3 pp | 0.111 | too small |
| opp_shot_suppression | opp_stingy | all | 5 | 5-0 | 100.0% | +4.30 | +33.3 pp | -41.7 pp | 1.000 | too small |
| pregame_total | total_unavailable | all | 18 | 12-6 | 66.7% | +3.30 | +0.0 pp | +0.0 pp | 0.588 | too small |
| pregame_spread | line_unavailable | all | 18 | 12-6 | 66.7% | +3.30 | +0.0 pp | +0.0 pp | 0.588 | too small |
| blowout_3plus | blowout | all | 7 | 4-3 | 57.1% | -0.01 | -9.5 pp | +16.7 pp | 0.429 | too small |
| blowout_3plus | not_blowout | all | 11 | 8-3 | 72.7% | +3.31 | +6.1 pp | -16.7 pp | 0.766 | too small |
| final_margin | margin_1 | all | 8 | 6-2 | 75.0% | +2.54 | +8.3 pp | -16.7 pp | 0.805 | too small |
| final_margin | margin_2 | all | 3 | 2-1 | 66.7% | +0.78 | +0.0 pp | +0.0 pp | 0.704 | too small |
| empty_net | had_empty_net | all | 4 | 3-1 | 75.0% | +1.58 | +8.3 pp | -8.3 pp | 0.802 | too small |
| empty_net | no_empty_net | all | 14 | 9-5 | 64.3% | +1.72 | -2.4 pp | +8.3 pp | 0.524 | too small |
| overtime | regulation | all | 13 | 8-5 | 61.5% | +1.12 | -5.1 pp | +16.7 pp | 0.448 | too small |
| overtime | went_OT_or_SO | all | 5 | 4-1 | 80.0% | +2.18 | +13.3 pp | -16.7 pp | 0.868 | too small |

## Majority, all settled sides (baseline 522-482, 52.0%, −62.41u)

| split | level | side | n | W-L | win% | units | vs base | loss−win share | p (worse) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | all | 512 | 288-224 | 56.2% | +5.68 | +4.3 pp | -8.7 pp | 0.976 |  |
| home_away | home | all | 492 | 234-258 | 47.6% | -68.08 | -4.4 pp | +8.7 pp | 0.027 |  |
| back_to_back | both_b2b | all | 72 | 41-31 | 56.9% | +0.74 | +5.0 pp | -1.4 pp | 0.831 |  |
| back_to_back | neither_b2b | all | 833 | 430-403 | 51.6% | -54.74 | -0.4 pp | +1.2 pp | 0.428 |  |
| back_to_back | opp_b2b | all | 53 | 24-29 | 45.3% | -11.15 | -6.7 pp | +1.4 pp | 0.200 |  |
| back_to_back | team_b2b | all | 46 | 27-19 | 58.7% | +2.74 | +6.7 pp | -1.2 pp | 0.855 |  |
| puck_drop_pt | 4pm | all | 521 | 259-262 | 49.7% | -55.04 | -2.3 pp | +4.7 pp | 0.159 |  |
| puck_drop_pt | 5_6pm | all | 232 | 128-104 | 55.2% | -2.79 | +3.2 pp | -2.9 pp | 0.850 |  |
| puck_drop_pt | 7pm_plus | all | 110 | 64-46 | 58.2% | +4.33 | +6.2 pp | -2.7 pp | 0.919 |  |
| puck_drop_pt | early_afternoon | all | 141 | 71-70 | 50.3% | -8.91 | -1.6 pp | +0.9 pp | 0.380 |  |
| opp_shot_suppression | opp_average | all | 287 | 135-152 | 47.0% | -41.60 | -5.0 pp | +5.7 pp | 0.053 |  |
| opp_shot_suppression | opp_leaky | all | 369 | 194-175 | 52.6% | -20.50 | +0.6 pp | -0.9 pp | 0.609 |  |
| opp_shot_suppression | opp_stingy | all | 348 | 193-155 | 55.5% | -0.30 | +3.5 pp | -4.8 pp | 0.911 |  |
| pregame_total | total_6.0_6.5 | all | 305 | 146-159 | 47.9% | -43.02 | -4.1 pp | +5.0 pp | 0.083 |  |
| pregame_total | total_le_5.5 | all | 82 | 43-39 | 52.4% | -4.89 | +0.4 pp | -0.1 pp | 0.575 |  |
| pregame_total | total_unavailable | all | 617 | 333-284 | 54.0% | -14.49 | +2.0 pp | -4.9 pp | 0.847 |  |
| pregame_spread | line_unavailable | all | 617 | 333-284 | 54.0% | -14.49 | +2.0 pp | -4.9 pp | 0.847 |  |
| pregame_spread | team_favorite | all | 197 | 93-104 | 47.2% | -29.52 | -4.8 pp | +3.8 pp | 0.102 |  |
| pregame_spread | team_underdog | all | 190 | 96-94 | 50.5% | -18.39 | -1.5 pp | +1.1 pp | 0.370 |  |
| blowout_3plus | blowout | all | 317 | 155-162 | 48.9% | -41.41 | -3.1 pp | +3.9 pp | 0.147 |  |
| blowout_3plus | not_blowout | all | 687 | 367-320 | 53.4% | -20.99 | +1.4 pp | -3.9 pp | 0.784 |  |
| final_margin | margin_1 | all | 444 | 245-199 | 55.2% | +3.22 | +3.2 pp | -5.7 pp | 0.918 |  |
| final_margin | margin_2 | all | 243 | 122-121 | 50.2% | -24.21 | -1.8 pp | +1.7 pp | 0.311 |  |
| empty_net | had_empty_net | all | 379 | 181-198 | 47.8% | -57.46 | -4.2 pp | +6.4 pp | 0.055 |  |
| empty_net | no_empty_net | all | 625 | 341-284 | 54.6% | -4.95 | +2.6 pp | -6.4 pp | 0.907 |  |
| overtime | regulation | all | 795 | 406-389 | 51.1% | -68.12 | -0.9 pp | +2.9 pp | 0.314 |  |
| overtime | went_OT_or_SO | all | 209 | 116-93 | 55.5% | +5.72 | +3.5 pp | -2.9 pp | 0.861 |  |

### Notable over/under rows (n≥30 and an 8-point gap, or flagged)

| split | level | side | n | W-L | win% | units | vs base | loss−win share | p (worse) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | UNDER | 221 | 134-87 | 60.6% | +17.68 | +8.6 pp | -14.5 pp | 0.996 | better |
| opp_shot_suppression | opp_average | OVER | 171 | 75-96 | 43.9% | -33.82 | -8.1 pp | +8.9 pp | 0.020 | worse |

## Majority, in-band only (baseline 346-347, 49.9%, −27.93u)

| split | level | side | n | W-L | win% | units | vs base | loss−win share | p (worse) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | all | 346 | 190-156 | 54.9% | +17.79 | +5.0 pp | -10.0 pp | 0.972 |  |
| home_away | home | all | 347 | 156-191 | 45.0% | -45.73 | -5.0 pp | +10.0 pp | 0.036 |  |
| back_to_back | both_b2b | all | 49 | 27-22 | 55.1% | +1.83 | +5.2 pp | -1.5 pp | 0.807 |  |
| back_to_back | neither_b2b | all | 572 | 283-289 | 49.5% | -24.73 | -0.4 pp | +1.5 pp | 0.431 |  |
| back_to_back | opp_b2b | all | 36 | 16-20 | 44.4% | -6.74 | -5.5 pp | +1.1 pp | 0.312 |  |
| back_to_back | team_b2b | all | 36 | 20-16 | 55.6% | +1.71 | +5.6 pp | -1.2 pp | 0.800 |  |
| puck_drop_pt | 4pm | all | 354 | 171-183 | 48.3% | -25.73 | -1.6 pp | +3.3 pp | 0.289 |  |
| puck_drop_pt | 5_6pm | all | 159 | 81-78 | 50.9% | -3.80 | +1.0 pp | -0.9 pp | 0.631 |  |
| puck_drop_pt | 7pm_plus | all | 83 | 46-37 | 55.4% | +2.95 | +5.5 pp | -2.6 pp | 0.867 |  |
| puck_drop_pt | early_afternoon | all | 97 | 48-49 | 49.5% | -1.34 | -0.4 pp | +0.2 pp | 0.506 |  |
| opp_shot_suppression | opp_average | all | 200 | 97-103 | 48.5% | -14.33 | -1.4 pp | +1.7 pp | 0.370 |  |
| opp_shot_suppression | opp_leaky | all | 245 | 119-126 | 48.6% | -14.50 | -1.4 pp | +1.9 pp | 0.359 |  |
| opp_shot_suppression | opp_stingy | all | 248 | 130-118 | 52.4% | +0.90 | +2.5 pp | -3.6 pp | 0.802 |  |
| pregame_total | total_6.0_6.5 | all | 209 | 100-109 | 47.9% | -19.15 | -2.1 pp | +2.5 pp | 0.297 |  |
| pregame_total | total_le_5.5 | all | 60 | 28-32 | 46.7% | -6.27 | -3.3 pp | +1.1 pp | 0.354 |  |
| pregame_total | total_unavailable | all | 424 | 218-206 | 51.4% | -2.51 | +1.5 pp | -3.6 pp | 0.746 |  |
| pregame_spread | line_unavailable | all | 424 | 218-206 | 51.4% | -2.51 | +1.5 pp | -3.6 pp | 0.746 |  |
| pregame_spread | team_favorite | all | 131 | 61-70 | 46.6% | -13.58 | -3.4 pp | +2.5 pp | 0.248 |  |
| pregame_spread | team_underdog | all | 138 | 67-71 | 48.5% | -11.84 | -1.4 pp | +1.1 pp | 0.406 |  |
| blowout_3plus | blowout | all | 213 | 96-117 | 45.1% | -30.32 | -4.9 pp | +6.0 pp | 0.088 |  |
| blowout_3plus | not_blowout | all | 480 | 250-230 | 52.1% | +2.38 | +2.2 pp | -6.0 pp | 0.839 |  |
| final_margin | margin_1 | all | 316 | 173-143 | 54.8% | +18.19 | +4.8 pp | -8.8 pp | 0.962 |  |
| final_margin | margin_2 | all | 164 | 77-87 | 46.9% | -15.81 | -3.0 pp | +2.8 pp | 0.247 |  |
| empty_net | had_empty_net | all | 256 | 112-144 | 43.8% | -42.97 | -6.2 pp | +9.1 pp | 0.028 |  |
| empty_net | no_empty_net | all | 437 | 234-203 | 53.5% | +15.04 | +3.6 pp | -9.1 pp | 0.941 |  |
| overtime | regulation | all | 533 | 258-275 | 48.4% | -38.46 | -1.5 pp | +4.7 pp | 0.255 |  |
| overtime | went_OT_or_SO | all | 160 | 88-72 | 55.0% | +10.52 | +5.1 pp | -4.7 pp | 0.913 |  |

### Notable over/under rows

| split | level | side | n | W-L | win% | units | vs base | loss−win share | p (worse) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | UNDER | 138 | 85-53 | 61.6% | +24.02 | +11.7 pp | -17.4 pp | 0.998 | better |
| puck_drop_pt | 7pm_plus | UNDER | 35 | 21-14 | 60.0% | +2.90 | +10.1 pp | -3.7 pp | 0.914 |  |
| blowout_3plus | blowout | OVER | 130 | 54-76 | 41.5% | -26.03 | -8.4 pp | +8.8 pp | 0.034 | worse |
| empty_net | had_empty_net | OVER | 142 | 57-85 | 40.1% | -33.30 | -9.8 pp | +11.7 pp | 0.012 | worse |

## Majority, exactly 5/7 in-band (baseline 91-74, 55.2%, +7.77u)

Most cells here are still modest samples. The only flagged-worse cell is home overs (18-26, −9.08u, n=44), which is just over the n=30 line and is not treated as a stand-alone finding.

| split | level | side | n | W-L | win% | units | vs base | loss−win share | p (worse) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | all | 81 | 49-32 | 60.5% | +12.23 | +5.3 pp | -10.6 pp | 0.860 |  |
| home_away | home | all | 84 | 42-42 | 50.0% | -4.46 | -5.1 pp | +10.6 pp | 0.200 |  |
| back_to_back | both_b2b | all | 8 | 5-3 | 62.5% | +1.01 | +7.3 pp | -1.4 pp | 0.777 | too small |
| back_to_back | neither_b2b | all | 136 | 74-62 | 54.4% | +6.25 | -0.7 pp | +2.5 pp | 0.464 |  |
| back_to_back | opp_b2b | all | 10 | 5-5 | 50.0% | -1.10 | -5.1 pp | +1.3 pp | 0.492 | too small |
| back_to_back | team_b2b | all | 11 | 7-4 | 63.6% | +1.61 | +8.5 pp | -2.3 pp | 0.806 | too small |
| puck_drop_pt | 4pm | all | 85 | 46-39 | 54.1% | +1.09 | -1.0 pp | +2.1 pp | 0.466 |  |
| puck_drop_pt | 5_6pm | all | 38 | 23-15 | 60.5% | +5.14 | +5.4 pp | -5.0 pp | 0.796 |  |
| puck_drop_pt | 7pm_plus | all | 18 | 9-9 | 50.0% | -0.04 | -5.1 pp | +2.3 pp | 0.417 | too small |
| puck_drop_pt | early_afternoon | all | 24 | 13-11 | 54.2% | +1.59 | -1.0 pp | +0.6 pp | 0.540 | too small |
| opp_shot_suppression | opp_average | all | 53 | 29-24 | 54.7% | +1.55 | -0.4 pp | +0.6 pp | 0.528 |  |
| opp_shot_suppression | opp_leaky | all | 56 | 28-28 | 50.0% | -1.48 | -5.1 pp | +7.1 pp | 0.260 |  |
| opp_shot_suppression | opp_stingy | all | 56 | 34-22 | 60.7% | +7.70 | +5.6 pp | -7.6 pp | 0.834 |  |
| pregame_total | total_6.0_6.5 | all | 47 | 28-19 | 59.6% | +5.66 | +4.4 pp | -5.1 pp | 0.774 |  |
| pregame_total | total_le_5.5 | all | 16 | 6-10 | 37.5% | -5.05 | -17.6 pp | +6.9 pp | 0.122 | too small |
| pregame_total | total_unavailable | all | 102 | 57-45 | 55.9% | +7.17 | +0.7 pp | -1.8 pp | 0.597 |  |
| pregame_spread | line_unavailable | all | 102 | 57-45 | 55.9% | +7.17 | +0.7 pp | -1.8 pp | 0.597 |  |
| pregame_spread | team_favorite | all | 27 | 13-14 | 48.1% | -1.85 | -7.0 pp | +4.6 pp | 0.294 | too small |
| pregame_spread | team_underdog | all | 36 | 21-15 | 58.3% | +2.46 | +3.2 pp | -2.8 pp | 0.708 |  |
| blowout_3plus | blowout | all | 58 | 30-28 | 51.7% | -0.42 | -3.4 pp | +4.9 pp | 0.346 |  |
| blowout_3plus | not_blowout | all | 107 | 61-46 | 57.0% | +8.19 | +1.9 pp | -4.9 pp | 0.685 |  |
| final_margin | margin_1 | all | 64 | 41-23 | 64.1% | +13.58 | +8.9 pp | -14.0 pp | 0.942 |  |
| final_margin | margin_2 | all | 43 | 20-23 | 46.5% | -5.39 | -8.6 pp | +9.1 pp | 0.162 |  |
| empty_net | had_empty_net | all | 65 | 30-35 | 46.2% | -8.71 | -9.0 pp | +14.3 pp | 0.091 |  |
| empty_net | no_empty_net | all | 100 | 61-39 | 61.0% | +16.49 | +5.9 pp | -14.3 pp | 0.900 |  |
| overtime | regulation | all | 129 | 66-63 | 51.2% | -4.28 | -4.0 pp | +12.6 pp | 0.205 |  |
| overtime | went_OT_or_SO | all | 36 | 25-11 | 69.4% | +12.05 | +14.3 pp | -12.6 pp | 0.973 | better |

## The 2–3 standouts

**1. Home sides carry almost all of the unit losses (pregame, but not a list-change rule).**  
On the majority list, home is 234-258 (47.6%, −68.08u) and away is 288-224 (56.3%, +5.68u). Home accounts for 53.5% of losses and only 44.8% of wins. The home-vs-away gap is 8.7 points, and it shows up in every week of the sample. Combined home sides are 4.4 points under the 52.0% baseline, so they do not clear the strict 8-point flag, but the units split is the largest game-level pattern in the file.

It is sharpest on unders: away unders 134-87 (60.6%, +17.68u) clear the "materially better" bar; home unders 108-126 (46.2%, −39.52u). The in-band list repeats the same shape: home 156-191 (45.0%, −45.73u) vs away 190-156 (54.9%, +17.79u); away unders 85-53 (61.6%, +24.02u). Official card n=18 leans the same way, too small to count.

This is known before puck drop. It is still one mid-season slice, and the Pinnacle check already found no edge, so this should stay a paper watch, not a new skip rule.

**2. Overs in blowouts and empty-net games (descriptive only).**  
In-band overs go 54-76 (41.5%, −26.03u) in games decided by 3 or more goals, and 57-85 (40.1%, −33.30u) when the scoreboard lists an empty-net goal. Those two groups overlap: blowout-plus-empty-net overs are 29-48 (37.7%, −22.0u); overs in games with neither are 108-91 (54.3%, +10.0u). This is a plausible score-effects story (late empty-net minutes, or stars sitting). It is not known when the pick is made and must not be used as a filter.

**3. No material pregame pattern in the other assigned splits.**  
Team or opponent back-to-backs, puck-drop time, and walk-forward opponent shot suppression do not stand out once losses are compared with wins in the same group. Overs against "average" suppression teams go 75-96 (43.9%, −33.82u) and technically flag, but the relationship is not monotonic (stingy 55.5%, leaky 52.6%, average 47.0% on all sides), so it is not treated as a real suppression effect.

Pregame DK totals and pucklines exist only for Nov 23–28 (387 of 1,004 sides). No clean all-sides pattern appears there. A couple of 4/7-in-band flags in that short window are too sliced to act on.

## Actionable pregame vs descriptive only

| Usable before puck drop (if a pattern holds) | Descriptive only (do not filter on these) |
|---|---|
| Home/away | Blowout (final margin ≥3) |
| Team or opponent back-to-back | Exact final margin |
| Puck-drop time bucket (PT) | Empty-net goal |
| Walk-forward opponent shot suppression | Overtime / shootout |
| DK game total and puckline, when a local pregame capture exists | |

Nothing here is strong enough, in my view, to change the majority list or the official card rule. The home/away split is the one to keep an eye on.

## Rebuild (for Tester1)

From a machine that has this folder and `/workspace/nhl-sog`:

```bash
/workspace/nhl-sog/.venv/bin/python /workspace/tester2-review/loss_trends_game_20261129/loss_trends_game.py --from-raw
```

`--from-raw` uses only `raw/nhl_score/` plus the existing `nhl-sog` ledgers, `data/s2026.pkl`, `captures/`, `graded/`, and `picks/`. It does not call the NHL API and does not write into `nhl-sog`. Cross-check: rebuild `features_official.csv` and `features_majority.csv` from the raw score JSON and the two ledgers, then re-aggregate `tables_all.csv`. Do not rescore the ledgers.

To refresh the score cache (still write-only in this folder, no paid credits):

```bash
/workspace/nhl-sog/.venv/bin/python /workspace/tester2-review/loss_trends_game_20261129/loss_trends_game.py
```

## Files

- `loss_trends_game.py` — rebuild script
- `features_official.csv`, `features_majority.csv` — sides with attached game-level fields
- `table_*.csv`, `tables_all.csv` — every split, including over/under
- `games_index.csv`, `goals_index.csv`, `team_games_walkforward.csv`, `pregame_gamelines_used.csv`
- `raw/nhl_score/YYYY-MM-DD.json` — 61 NHL scoreboard days (2026-09-29 through 2026-11-28)
- `coverage.json` — source hashes, coverage counts, universe baselines
- `room_post_draft.txt` — short room post
- `SUMMARY.md` — this file

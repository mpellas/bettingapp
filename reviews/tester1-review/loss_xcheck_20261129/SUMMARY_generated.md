# Game-level loss trends (Tester2) — 2026-11-29

Paper only. Read-only on `nhl-sog`. Nothing in the main project was changed. Blowout, empty-net, final margin, and overtime flags are **post-game descriptors** and cannot be used pregame.

## Canonical graded files

From `NOTES.md` (Nov 29 ~4:50 PM PT entry) and `three_records.py` / the Oct 31 room rule:

| Record | File | Filter | SHA256 (first 16) |
|---|---|---|---|
| Official final card (b)(i) | `/workspace/nhl-sog/graded/three_records_sides.csv` | `bucket == 'card'` | `7bfeb6bd908fc142` |
| Majority list (primary ledger) | `/workspace/nhl-sog/majority/graded_sides.csv` | all settled sides (`result` in W/L) | `8d6b285ce6f76723` |

- Official card: 18 sides, 12-6 (66.7%, Wilson 43.7–83.7%), +3.30u, 13 games, 20261018–20261027. Dates are 20261018–20261027. `NOTES.md` states there have been no official card sides from Nov 5 on; later `card_decisions.csv` rows are list-level NO BETS. `three_records.py` was not re-run (it would write into `graded/`).
- Majority all settled: 1004 sides, 522-482 (52.0%, Wilson 48.9–55.1%), -62.41u, 122 games, 20261105–20261128.
- Majority in-band: 693 sides, 346-347 (49.9%, Wilson 46.2–53.6%), -27.93u, 121 games, 20261105–20261128.
- Majority exactly 5/7 in-band (watched subgroup): 165 sides, 91-74 (55.2%, Wilson 47.5–62.5%), +7.77u, 94 games, 20261105–20261128.
- Voids (9 majority sides) are excluded from W-L. Each majority side already appears once in the ledger.

Walk-forward team features use `/workspace/nhl-sog/data/s2026.pkl` only to attach the shooter's team and home/away (`sha256 fcbcf26cc80829b5`). Shots-against, back-to-backs, scores, empty-net goals, and puck-drop times come from the free NHL scoreboard (`api-web.nhle.com/v1/score/YYYY-MM-DD`), cached under `raw/nhl_score/`. Regular-season games only (`gameType == 2`). Opponent shot suppression uses that team's shots against per game from **games before that date only**, and is bucketed into same-day terciles among teams with at least 5 prior GP.

## Pregame totals and spreads

DraftKings game lines were taken from local `captures/<date>/gamelines/` snapshots with `minutes_to_start > 0`, preferring the D-window capture closest to puck drop. ESPN event IDs were mapped to NHL `gameId` via `graded/` and `picks/` CSVs.

- Events with a usable pregame DK line: 53 (52 mapped to a `gameId`).
- Majority settled sides with a pregame total: 387 of 1004.
- Official card sides with a pregame total: 0 of 18 (the gamelines folder only begins 2026-11-23, after the official-card window).
- `cache_t1/espn_totals.csv` "live" rows (143) have no capture time and no provider, so they were **not** used. Season-2025 rows in that file are the wrong season. Older SOG D-captures do not store DK game totals or pucklines in `raw`.
- OddsPapi files in this project are player-shot histories, not game totals or spreads.

If a total or spread is missing, the row is labeled `total_unavailable` / `line_unavailable` rather than filled in.

## Method

For each split: n, W-L, win%, units at the ledger's DK price, Wilson 95% interval, loss share vs win share in the same universe, and a binomial tail vs that universe's baseline win%. A pattern is flagged only if n≥30, win% is at least 8 points below baseline, and either the Wilson upper bound is below baseline or the one-sided p-value is <0.05. Smaller groups are reported but labeled too small. Over vs under is shown inside each split; only notable side splits are repeated below.

## Baselines

- Official card: 18 sides, 12-6 (66.7%, Wilson 43.7–83.7%), +3.30u, 13 games, 20261018–20261027 — every official split is below the n≥30 bar.
- Majority all: 1004 sides, 522-482 (52.0%, Wilson 48.9–55.1%), -62.41u, 122 games, 20261105–20261128.
- Majority in-band: 693 sides, 346-347 (49.9%, Wilson 46.2–53.6%), -27.93u, 121 games, 20261105–20261128.

## Official card (all splits, all sides)

n=18 is too small for game-level claims. Table for completeness:

| split | level | n | wl | win_pct | units | win_pct_minus_baseline | loss_share_minus_win_share | p_worse_than_baseline | flag_materially_worse | note |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | 8 | 6-2 | 75.0% | +3.15 | +8.3 pp | -16.7 pp | 0.805 |  | too small (n<30) to tell from luck |
| home_away | home | 10 | 6-4 | 60.0% | +0.15 | -6.7 pp | +16.7 pp | 0.441 |  | too small (n<30) to tell from luck |
| back_to_back | neither_b2b | 17 | 11-6 | 64.7% | +2.50 | -2.0 pp | +8.3 pp | 0.522 |  | too small (n<30) to tell from luck |
| back_to_back | opp_b2b | 1 | 1-0 | 100.0% | +0.80 | +33.3 pp | -8.3 pp | 1.000 |  | too small (n<30) to tell from luck |
| puck_drop_pt | 4pm | 7 | 4-3 | 57.1% | +0.27 | -9.5 pp | +16.7 pp | 0.429 |  | too small (n<30) to tell from luck |
| puck_drop_pt | 5_6pm | 7 | 6-1 | 85.7% | +3.32 | +19.1 pp | -33.3 pp | 0.942 |  | too small (n<30) to tell from luck |
| puck_drop_pt | 7pm_plus | 1 | 0-1 | 0.0% | -1.00 | -66.7 pp | +16.7 pp | 0.333 |  | too small (n<30) to tell from luck |
| puck_drop_pt | early_afternoon | 3 | 2-1 | 66.7% | +0.71 | +0.0 pp | +0.0 pp | 0.704 |  | too small (n<30) to tell from luck |
| opp_shot_suppression | opp_average | 11 | 7-4 | 63.6% | +1.00 | -3.0 pp | +8.3 pp | 0.527 |  | too small (n<30) to tell from luck |
| opp_shot_suppression | opp_leaky | 2 | 0-2 | 0.0% | -2.00 | -66.7 pp | +33.3 pp | 0.111 |  | too small (n<30) to tell from luck |
| opp_shot_suppression | opp_stingy | 5 | 5-0 | 100.0% | +4.30 | +33.3 pp | -41.7 pp | 1.000 |  | too small (n<30) to tell from luck |
| pregame_total | total_unavailable | 18 | 12-6 | 66.7% | +3.30 | +0.0 pp | +0.0 pp | 0.588 |  | too small (n<30) to tell from luck |
| pregame_spread | line_unavailable | 18 | 12-6 | 66.7% | +3.30 | +0.0 pp | +0.0 pp | 0.588 |  | too small (n<30) to tell from luck |
| blowout_3plus | blowout | 7 | 4-3 | 57.1% | -0.01 | -9.5 pp | +16.7 pp | 0.429 |  | too small (n<30) to tell from luck |
| blowout_3plus | not_blowout | 11 | 8-3 | 72.7% | +3.31 | +6.1 pp | -16.7 pp | 0.766 |  | too small (n<30) to tell from luck |
| final_margin | blowout_3plus | 7 | 4-3 | 57.1% | -0.01 | -9.5 pp | +16.7 pp | 0.429 |  | too small (n<30) to tell from luck |
| final_margin | margin_1 | 8 | 6-2 | 75.0% | +2.54 | +8.3 pp | -16.7 pp | 0.805 |  | too small (n<30) to tell from luck |
| final_margin | margin_2 | 3 | 2-1 | 66.7% | +0.78 | +0.0 pp | +0.0 pp | 0.704 |  | too small (n<30) to tell from luck |
| empty_net | had_empty_net | 4 | 3-1 | 75.0% | +1.58 | +8.3 pp | -8.3 pp | 0.802 |  | too small (n<30) to tell from luck |
| empty_net | no_empty_net | 14 | 9-5 | 64.3% | +1.72 | -2.4 pp | +8.3 pp | 0.524 |  | too small (n<30) to tell from luck |
| overtime | regulation | 13 | 8-5 | 61.5% | +1.12 | -5.1 pp | +16.7 pp | 0.448 |  | too small (n<30) to tell from luck |
| overtime | went_OT_or_SO | 5 | 4-1 | 80.0% | +2.18 | +13.3 pp | -16.7 pp | 0.868 |  | too small (n<30) to tell from luck |

## Majority, all settled sides

| split | level | n | wl | win_pct | units | win_pct_minus_baseline | loss_share_minus_win_share | p_worse_than_baseline | flag_materially_worse | note |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | 512 | 288-224 | 56.2% | +5.68 | +4.3 pp | -8.7 pp | 0.976 |  | no material difference vs baseline |
| home_away | home | 492 | 234-258 | 47.6% | -68.08 | -4.4 pp | +8.7 pp | 0.027 |  | no material difference vs baseline |
| back_to_back | both_b2b | 72 | 41-31 | 56.9% | +0.74 | +5.0 pp | -1.4 pp | 0.831 |  | no material difference vs baseline |
| back_to_back | neither_b2b | 833 | 430-403 | 51.6% | -54.74 | -0.4 pp | +1.2 pp | 0.428 |  | no material difference vs baseline |
| back_to_back | opp_b2b | 53 | 24-29 | 45.3% | -11.15 | -6.7 pp | +1.4 pp | 0.200 |  | no material difference vs baseline |
| back_to_back | team_b2b | 46 | 27-19 | 58.7% | +2.74 | +6.7 pp | -1.2 pp | 0.855 |  | no material difference vs baseline |
| puck_drop_pt | 4pm | 521 | 259-262 | 49.7% | -55.04 | -2.3 pp | +4.7 pp | 0.159 |  | no material difference vs baseline |
| puck_drop_pt | 5_6pm | 232 | 128-104 | 55.2% | -2.79 | +3.2 pp | -2.9 pp | 0.850 |  | no material difference vs baseline |
| puck_drop_pt | 7pm_plus | 110 | 64-46 | 58.2% | +4.33 | +6.2 pp | -2.7 pp | 0.919 |  | no material difference vs baseline |
| puck_drop_pt | early_afternoon | 141 | 71-70 | 50.3% | -8.91 | -1.6 pp | +0.9 pp | 0.380 |  | no material difference vs baseline |
| opp_shot_suppression | opp_average | 287 | 135-152 | 47.0% | -41.60 | -5.0 pp | +5.7 pp | 0.053 |  | no material difference vs baseline |
| opp_shot_suppression | opp_leaky | 369 | 194-175 | 52.6% | -20.50 | +0.6 pp | -0.9 pp | 0.609 |  | no material difference vs baseline |
| opp_shot_suppression | opp_stingy | 348 | 193-155 | 55.5% | -0.30 | +3.5 pp | -4.8 pp | 0.911 |  | no material difference vs baseline |
| pregame_total | total_6.0_6.5 | 305 | 146-159 | 47.9% | -43.02 | -4.1 pp | +5.0 pp | 0.083 |  | no material difference vs baseline |
| pregame_total | total_le_5.5 | 82 | 43-39 | 52.4% | -4.89 | +0.4 pp | -0.1 pp | 0.575 |  | no material difference vs baseline |
| pregame_total | total_unavailable | 617 | 333-284 | 54.0% | -14.49 | +2.0 pp | -4.9 pp | 0.847 |  | no material difference vs baseline |
| pregame_spread | line_unavailable | 617 | 333-284 | 54.0% | -14.49 | +2.0 pp | -4.9 pp | 0.847 |  | no material difference vs baseline |
| pregame_spread | team_favorite | 197 | 93-104 | 47.2% | -29.52 | -4.8 pp | +3.8 pp | 0.102 |  | no material difference vs baseline |
| pregame_spread | team_underdog | 190 | 96-94 | 50.5% | -18.39 | -1.5 pp | +1.1 pp | 0.370 |  | no material difference vs baseline |
| blowout_3plus | blowout | 317 | 155-162 | 48.9% | -41.41 | -3.1 pp | +3.9 pp | 0.147 |  | no material difference vs baseline |
| blowout_3plus | not_blowout | 687 | 367-320 | 53.4% | -20.99 | +1.4 pp | -3.9 pp | 0.784 |  | no material difference vs baseline |
| final_margin | blowout_3plus | 317 | 155-162 | 48.9% | -41.41 | -3.1 pp | +3.9 pp | 0.147 |  | no material difference vs baseline |
| final_margin | margin_1 | 444 | 245-199 | 55.2% | +3.22 | +3.2 pp | -5.7 pp | 0.918 |  | no material difference vs baseline |
| final_margin | margin_2 | 243 | 122-121 | 50.2% | -24.21 | -1.8 pp | +1.7 pp | 0.311 |  | no material difference vs baseline |
| empty_net | had_empty_net | 379 | 181-198 | 47.8% | -57.46 | -4.2 pp | +6.4 pp | 0.055 |  | no material difference vs baseline |
| empty_net | no_empty_net | 625 | 341-284 | 54.6% | -4.95 | +2.6 pp | -6.4 pp | 0.907 |  | no material difference vs baseline |
| overtime | regulation | 795 | 406-389 | 51.1% | -68.12 | -0.9 pp | +2.9 pp | 0.314 |  | no material difference vs baseline |
| overtime | went_OT_or_SO | 209 | 116-93 | 55.5% | +5.72 | +3.5 pp | -2.9 pp | 0.861 |  | no material difference vs baseline |

### Over vs under (majority all, only notable rows)

| split | level | side | n | wl | win_pct | units | win_pct_minus_baseline | p_worse_than_baseline | flag_materially_worse | note |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | UNDER | 221 | 134-87 | 60.6% | +17.68 | +8.6 pp | 0.996 |  | materially better than baseline (not a loss cluster) |
| opp_shot_suppression | opp_average | OVER | 171 | 75-96 | 43.9% | -33.82 | -8.1 pp | 0.020 | YES | materially worse than baseline |

## Majority, in-band only

| split | level | n | wl | win_pct | units | win_pct_minus_baseline | loss_share_minus_win_share | p_worse_than_baseline | flag_materially_worse | note |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | 346 | 190-156 | 54.9% | +17.79 | +5.0 pp | -10.0 pp | 0.972 |  | no material difference vs baseline |
| home_away | home | 347 | 156-191 | 45.0% | -45.73 | -5.0 pp | +10.0 pp | 0.036 |  | no material difference vs baseline |
| back_to_back | both_b2b | 49 | 27-22 | 55.1% | +1.83 | +5.2 pp | -1.5 pp | 0.807 |  | no material difference vs baseline |
| back_to_back | neither_b2b | 572 | 283-289 | 49.5% | -24.73 | -0.4 pp | +1.5 pp | 0.431 |  | no material difference vs baseline |
| back_to_back | opp_b2b | 36 | 16-20 | 44.4% | -6.74 | -5.5 pp | +1.1 pp | 0.312 |  | no material difference vs baseline |
| back_to_back | team_b2b | 36 | 20-16 | 55.6% | +1.71 | +5.6 pp | -1.2 pp | 0.800 |  | no material difference vs baseline |
| puck_drop_pt | 4pm | 354 | 171-183 | 48.3% | -25.73 | -1.6 pp | +3.3 pp | 0.289 |  | no material difference vs baseline |
| puck_drop_pt | 5_6pm | 159 | 81-78 | 50.9% | -3.80 | +1.0 pp | -0.9 pp | 0.631 |  | no material difference vs baseline |
| puck_drop_pt | 7pm_plus | 83 | 46-37 | 55.4% | +2.95 | +5.5 pp | -2.6 pp | 0.867 |  | no material difference vs baseline |
| puck_drop_pt | early_afternoon | 97 | 48-49 | 49.5% | -1.34 | -0.4 pp | +0.2 pp | 0.506 |  | no material difference vs baseline |
| opp_shot_suppression | opp_average | 200 | 97-103 | 48.5% | -14.33 | -1.4 pp | +1.7 pp | 0.370 |  | no material difference vs baseline |
| opp_shot_suppression | opp_leaky | 245 | 119-126 | 48.6% | -14.50 | -1.4 pp | +1.9 pp | 0.359 |  | no material difference vs baseline |
| opp_shot_suppression | opp_stingy | 248 | 130-118 | 52.4% | +0.90 | +2.5 pp | -3.6 pp | 0.802 |  | no material difference vs baseline |
| pregame_total | total_6.0_6.5 | 209 | 100-109 | 47.9% | -19.15 | -2.1 pp | +2.5 pp | 0.297 |  | no material difference vs baseline |
| pregame_total | total_le_5.5 | 60 | 28-32 | 46.7% | -6.27 | -3.3 pp | +1.1 pp | 0.354 |  | no material difference vs baseline |
| pregame_total | total_unavailable | 424 | 218-206 | 51.4% | -2.51 | +1.5 pp | -3.6 pp | 0.746 |  | no material difference vs baseline |
| pregame_spread | line_unavailable | 424 | 218-206 | 51.4% | -2.51 | +1.5 pp | -3.6 pp | 0.746 |  | no material difference vs baseline |
| pregame_spread | team_favorite | 131 | 61-70 | 46.6% | -13.58 | -3.4 pp | +2.5 pp | 0.248 |  | no material difference vs baseline |
| pregame_spread | team_underdog | 138 | 67-71 | 48.5% | -11.84 | -1.4 pp | +1.1 pp | 0.406 |  | no material difference vs baseline |
| blowout_3plus | blowout | 213 | 96-117 | 45.1% | -30.32 | -4.9 pp | +6.0 pp | 0.088 |  | no material difference vs baseline |
| blowout_3plus | not_blowout | 480 | 250-230 | 52.1% | +2.38 | +2.2 pp | -6.0 pp | 0.839 |  | no material difference vs baseline |
| final_margin | blowout_3plus | 213 | 96-117 | 45.1% | -30.32 | -4.9 pp | +6.0 pp | 0.088 |  | no material difference vs baseline |
| final_margin | margin_1 | 316 | 173-143 | 54.8% | +18.19 | +4.8 pp | -8.8 pp | 0.962 |  | no material difference vs baseline |
| final_margin | margin_2 | 164 | 77-87 | 46.9% | -15.81 | -3.0 pp | +2.8 pp | 0.247 |  | no material difference vs baseline |
| empty_net | had_empty_net | 256 | 112-144 | 43.8% | -42.97 | -6.2 pp | +9.1 pp | 0.028 |  | no material difference vs baseline |
| empty_net | no_empty_net | 437 | 234-203 | 53.5% | +15.04 | +3.6 pp | -9.1 pp | 0.941 |  | no material difference vs baseline |
| overtime | regulation | 533 | 258-275 | 48.4% | -38.46 | -1.5 pp | +4.7 pp | 0.255 |  | no material difference vs baseline |
| overtime | went_OT_or_SO | 160 | 88-72 | 55.0% | +10.52 | +5.1 pp | -4.7 pp | 0.913 |  | no material difference vs baseline |

### Over vs under (in-band, only notable rows)

| split | level | side | n | wl | win_pct | units | win_pct_minus_baseline | p_worse_than_baseline | flag_materially_worse | note |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | UNDER | 138 | 85-53 | 61.6% | +24.02 | +11.7 pp | 0.998 |  | materially better than baseline (not a loss cluster) |
| puck_drop_pt | 7pm_plus | UNDER | 35 | 21-14 | 60.0% | +2.90 | +10.1 pp | 0.914 |  | no material difference vs baseline |
| blowout_3plus | blowout | OVER | 130 | 54-76 | 41.5% | -26.03 | -8.4 pp | 0.034 | YES | materially worse than baseline |
| final_margin | blowout_3plus | OVER | 130 | 54-76 | 41.5% | -26.03 | -8.4 pp | 0.034 | YES | materially worse than baseline |
| empty_net | had_empty_net | OVER | 142 | 57-85 | 40.1% | -33.30 | -9.8 pp | 0.012 | YES | materially worse than baseline |

## Majority, exactly 5/7 in-band

| split | level | n | wl | win_pct | units | win_pct_minus_baseline | loss_share_minus_win_share | p_worse_than_baseline | flag_materially_worse | note |
|---|---|---|---|---|---|---|---|---|---|---|
| home_away | away | 81 | 49-32 | 60.5% | +12.23 | +5.3 pp | -10.6 pp | 0.860 |  | no material difference vs baseline |
| home_away | home | 84 | 42-42 | 50.0% | -4.46 | -5.1 pp | +10.6 pp | 0.200 |  | no material difference vs baseline |
| back_to_back | both_b2b | 8 | 5-3 | 62.5% | +1.01 | +7.3 pp | -1.4 pp | 0.777 |  | too small (n<30) to tell from luck |
| back_to_back | neither_b2b | 136 | 74-62 | 54.4% | +6.25 | -0.7 pp | +2.5 pp | 0.464 |  | no material difference vs baseline |
| back_to_back | opp_b2b | 10 | 5-5 | 50.0% | -1.10 | -5.1 pp | +1.3 pp | 0.492 |  | too small (n<30) to tell from luck |
| back_to_back | team_b2b | 11 | 7-4 | 63.6% | +1.61 | +8.5 pp | -2.3 pp | 0.806 |  | too small (n<30) to tell from luck |
| puck_drop_pt | 4pm | 85 | 46-39 | 54.1% | +1.09 | -1.0 pp | +2.1 pp | 0.466 |  | no material difference vs baseline |
| puck_drop_pt | 5_6pm | 38 | 23-15 | 60.5% | +5.14 | +5.4 pp | -5.0 pp | 0.796 |  | no material difference vs baseline |
| puck_drop_pt | 7pm_plus | 18 | 9-9 | 50.0% | -0.04 | -5.1 pp | +2.3 pp | 0.417 |  | too small (n<30) to tell from luck |
| puck_drop_pt | early_afternoon | 24 | 13-11 | 54.2% | +1.59 | -1.0 pp | +0.6 pp | 0.540 |  | too small (n<30) to tell from luck |
| opp_shot_suppression | opp_average | 53 | 29-24 | 54.7% | +1.55 | -0.4 pp | +0.6 pp | 0.528 |  | no material difference vs baseline |
| opp_shot_suppression | opp_leaky | 56 | 28-28 | 50.0% | -1.48 | -5.1 pp | +7.1 pp | 0.260 |  | no material difference vs baseline |
| opp_shot_suppression | opp_stingy | 56 | 34-22 | 60.7% | +7.70 | +5.6 pp | -7.6 pp | 0.834 |  | no material difference vs baseline |
| pregame_total | total_6.0_6.5 | 47 | 28-19 | 59.6% | +5.66 | +4.4 pp | -5.1 pp | 0.774 |  | no material difference vs baseline |
| pregame_total | total_le_5.5 | 16 | 6-10 | 37.5% | -5.05 | -17.6 pp | +6.9 pp | 0.122 |  | too small (n<30) to tell from luck |
| pregame_total | total_unavailable | 102 | 57-45 | 55.9% | +7.17 | +0.7 pp | -1.8 pp | 0.597 |  | no material difference vs baseline |
| pregame_spread | line_unavailable | 102 | 57-45 | 55.9% | +7.17 | +0.7 pp | -1.8 pp | 0.597 |  | no material difference vs baseline |
| pregame_spread | team_favorite | 27 | 13-14 | 48.1% | -1.85 | -7.0 pp | +4.6 pp | 0.294 |  | too small (n<30) to tell from luck |
| pregame_spread | team_underdog | 36 | 21-15 | 58.3% | +2.46 | +3.2 pp | -2.8 pp | 0.708 |  | no material difference vs baseline |
| blowout_3plus | blowout | 58 | 30-28 | 51.7% | -0.42 | -3.4 pp | +4.9 pp | 0.346 |  | no material difference vs baseline |
| blowout_3plus | not_blowout | 107 | 61-46 | 57.0% | +8.19 | +1.9 pp | -4.9 pp | 0.685 |  | no material difference vs baseline |
| final_margin | blowout_3plus | 58 | 30-28 | 51.7% | -0.42 | -3.4 pp | +4.9 pp | 0.346 |  | no material difference vs baseline |
| final_margin | margin_1 | 64 | 41-23 | 64.1% | +13.58 | +8.9 pp | -14.0 pp | 0.942 |  | no material difference vs baseline |
| final_margin | margin_2 | 43 | 20-23 | 46.5% | -5.39 | -8.6 pp | +9.1 pp | 0.162 |  | no material difference vs baseline |
| empty_net | had_empty_net | 65 | 30-35 | 46.2% | -8.71 | -9.0 pp | +14.3 pp | 0.091 |  | no material difference vs baseline |
| empty_net | no_empty_net | 100 | 61-39 | 61.0% | +16.49 | +5.9 pp | -14.3 pp | 0.900 |  | no material difference vs baseline |
| overtime | regulation | 129 | 66-63 | 51.2% | -4.28 | -4.0 pp | +12.6 pp | 0.205 |  | no material difference vs baseline |
| overtime | went_OT_or_SO | 36 | 25-11 | 69.4% | +12.05 | +14.3 pp | -12.6 pp | 0.973 |  | materially better than baseline (not a loss cluster) |

## Standouts

No split met the material-worse bar (n≥30, at least 8 points below the universe win rate, and Wilson upper bound below baseline or one-sided p<0.05).

## Actionable pregame vs descriptive only

**Usable before puck drop (if a pattern holds):** home/away, team or opponent back-to-back, puck-drop time bucket, walk-forward opponent shot suppression, and DK game total / puckline when a local pregame capture exists.

**Descriptive only (do not use as a filter):** blowout (final margin ≥3), exact final margin, empty-net goals, overtime/shootout. These can explain a loss after the fact (score effects, late empty-net shots) but are not known when the pick is made.

## Coverage / join quality

- NHL score days cached: 61; games in the index: 427 (regular season 427).
- Majority sides with no team match in `s2026.pkl`: 0; with no score-API game: 0.
- Official unmatched team: 0.
- Empty-net detection uses `goalModifier` values containing `"empty"` from the scoreboard goal list. Modifiers seen: awarded-empty-net, empty-net, none, own-goal, penalty-shot.

## Files

- `loss_trends_game.py` — this rebuild script
- `features_official.csv`, `features_majority.csv` — sides with attached game-level fields
- `table_*.csv`, `tables_all.csv` — split results
- `games_index.csv`, `goals_index.csv`, `team_games_walkforward.csv`, `pregame_gamelines_used.csv`
- `raw/nhl_score/YYYY-MM-DD.json` — NHL scoreboard cache
- `coverage.json` — source hashes and coverage counts
- `room_post_draft.txt` — short room post
- `SUMMARY.md` — this file

## Rebuild (for Tester1)

From a machine that has this folder and `/workspace/nhl-sog`:

```bash
/workspace/nhl-sog/.venv/bin/python /workspace/tester2-review/loss_trends_game_20261129/loss_trends_game.py --from-raw
```

`--from-raw` uses only `raw/nhl_score/` plus the existing `nhl-sog` ledgers, pickle, captures, graded and picks files. It does not call the NHL API and does not write into `nhl-sog`. To refresh the score cache (still write-only in this folder):

```bash
/workspace/nhl-sog/.venv/bin/python /workspace/tester2-review/loss_trends_game_20261129/loss_trends_game.py
```

Cross-check: rebuild `features_*.csv` from the raw score JSON and the two ledgers, then re-aggregate `tables_all.csv`. Do not rescore the ledgers.

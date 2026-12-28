# How NHL team shot volume translates to individual shots on goal

**Research only. Paper / shadow implications only. This study does not change the frozen model, `prereg_2026_wk5-18_PUBLISHED_20261005.yaml`, or `track.py`.**

Work folder: `nhl-sog/research/team_to_player_shots/`. Generated 2026-11-11 (America/Los_Angeles).

## Short answer

A player's **share of his team's shots on goal is moderately stable**, but most of the game-to-game swing in an individual player's SOG is still his own noise, not the team's shot total. On 2021-25 data, the within-player ICC of SOG share is **0.20**, and the lag-1 game-to-game correlation of share is **0.24**. When a team shoots more than usual, that extra volume is shared **roughly in proportion to prior share**. Top prior shooters do **not** systematically swallow a larger fraction of the extra shots (their share is essentially flat from low-volume to high-volume games: 0.104 in the lowest volume-surprise quintile vs 0.105 in the highest).

After accounting for a player's last-10 SOG average, **one extra team shot is associated with about 0.0509 extra SOG for a typical rostered skater** (95% CI 0.0505-0.0513), which is almost the same as that skater's mean prior share (0.057). Team SOG in the same game explains only a **modest slice** of player-SOG variance once the player's own baseline is in the model: incremental R^2 of about **0.052** on 2021-25 (player last-10 alone: R^2 0.152; both: 0.225).

**Pregame team volume is only weakly predictable.** On 2026 games held out of the volume model, an OLS that uses the team's own shots-for rolling 20, the opponent's shots-against rolling 20, home/away, and rest has **R^2 = 0.081 and RMSE = 5.92**, against an actual SD of **6.18** team SOG. A simple 50/50 blend of own SF/20 and opponent SA/20 is about as good (R^2 0.076, RMSE 5.94). Game totals lines were **not on file**, so they were not used. Because of that weak predictability, a pregame volume-adjusted player projection (prior share x predicted team SOG) barely moves player-level RMSE on 2026 relative to last-10 SOG alone (1.351 vs 1.357). An **oracle** that is allowed to use the team's actual shot total — which you cannot bet — does better (1.311, a 3.4% RMSE cut vs last-10). The Nov 10 clustering (Washington's unders cashing when the Capitals were held to 17 SOG; Columbus unders getting wrecked when the Blue Jackets fired 38) is exactly this oracle pattern: real pass-through, visible only after the shots have already been taken.

On the **76-78** majority-list sides already graded at recorded prices (-16.82u), a pregame share x predicted-volume projection **does not cleanly separate winners from losers**. When it agreed with the listed side: 49-52 (48.5%, 95% Wilson CI 39.0%–58.1%; n=101), -17.16u. When it disagreed: 27-26 (50.9%, 95% Wilson CI 37.9%–63.9%; n=53), +0.34u. If anything, the sides the pregame volume projection disagreed with did a bit better, not worse. When volume and `model_mu` pointed opposite ways, the model was closer (17-9, +6.62u when the model agreed and volume did not, vs 4-7, -2.90u the other way), but those conflict sets are small. The frozen `model_mu` agreement split is 62-54 (53.4%, 95% Wilson CI 44.4%–62.3%; n=116), -7.64u vs 14-24 (36.8%, 95% Wilson CI 23.4%–52.7%; n=38), -9.17u. Using **actual** team SOG after the fact (oracle) is the ceiling: 55-33 (62.5%, 95% Wilson CI 52.1%–71.9%; n=88), +9.32u when share x actual team SOG agreed with the side, vs 21-45 (31.8%, 95% Wilson CI 21.8%–43.8%; n=66), -26.13u when it disagreed. That ceiling is informative, but it is not a betting rule.

Same-game outcomes are **positively correlated**, especially for majority sides on the same team and in the same direction (pairwise correlation 0.18 among those pairs; 0.14 for any two sides on the same team; 0.05 for any two sides in the same game). Five Washington unders on the same night are not five independent bets. This matters for how we read a night like Nov 10 and for any future stacking rule. It is not, by itself, a reason to change the frozen model.

**Recommendation (paper/shadow only):** do **not** add a team-volume factor to the frozen champion or to the seven-test majority vote. Do start a paper-only shadow log of a pregame volume projection and of same-game exposure, described at the end of this report. The current model already has `team_sf_r20` and `opp_sa_r20` as inputs; `team_sf_r20` is a weak contributor, `opp_sa_r20` is used more heavily, and Tester1's finding that `sig_opp` has not helped the majority list is consistent with a noisy, already-partly-used defensive signal rather than with a missing team-volume term we can simply turn on.

## 1. Data and methods

### Data

- Player-game shots on goal, TOI, PP/SH TOI, and shot attempts from the existing season pickles `data/s2021.pkl`-`data/s2026.pkl` (NHL official skater game logs, `gameTypeId=2`).
- 2026 official logs on the box ran through Nov 9 (game IDs up to 2026020285). **Nov 10's seven games were fetched for this folder only** from the same NHL stats API (`summary`, `timeonice`, `realtime`) and saved under `research/team_to_player_shots/data/s2026_nov10.*`. The production pickle was not overwritten. Nov 10 coverage: 7 games, including Washington at Ottawa and Florida at Columbus.
- Official classification: the 2026-27 regular season is `gameType` 2 starting **2026-09-29** (confirmed on the NHL score API for 2026020001). Early-season rosters show more unique skaters than later weeks, so 2026 results are also reported with the usual 10-prior-game filter.
- Sample after dropping zero-TOI rows: **6560 games / 234,856 skater-games in 2021-25** (fit) and **292 games / 10,462 skater-games in 2026 through Nov 10** (out of sample).
- Team SOG is the sum of skater SOG in that team-game (18 skaters is typical; goalies are not in the logs). This matches official team SOG on the Nov 10 games we checked (Washington 17, Ottawa 27, Columbus 38, Florida 28, Nashville 30, Los Angeles 30).
- Majority-list back-check uses `majority/graded_sides.csv` as it stood when this ran (recorded price = Fliff when offered, otherwise DraftKings; units already on the file). No prices were invented or backfilled.
- Card history (`card_decisions.csv`) is almost all skips and no-bet final calls (3 `card` rows in the file). The priced evaluation is the majority list, which is informational only.
- **Game totals lines are not stored** in captures or sheets (captures hold SOG and saves lines only). Totals were not used as a predictor. No Odds API credits and no Fliff credits were spent.

### What was fit where

- Share stability, elasticity, and the team-volume regression were **fit on 2021-25 only**.
- 2026 is held out for confirmation, including Nov 10.
- All rolling features (`shots_r10`, `share_w_r10`, `team_sf_r20`, `opp_sa_r20`, rest, and so on) are **strictly as-of the game**: they use only prior games, the same way `features.py` does.
- The frozen LightGBM (`models/model_c3ab760178`, trained_through 2026-10-10) was scored **read-only** onto 2026 games for a comparison of RMSEs. Those predictions were written only under this research folder. `predict.py --rescore` was not run, and no pick file was changed.
- Frozen-model predictions on 2026 games dated **on or before 2026-10-10** may not be fully out of sample if training included early 2026. RMSE for the frozen model is therefore also reported on **2026 games after 2026-10-10 only**.

### Definitions

- **Share** = player SOG / team SOG in that game.
- **Volume-weighted prior share** `share_w_r10` = player's last-10 average SOG / average team SOG in those same 10 games. This is the constant-share forecast ingredient.
- **Role (as-of):** same slot rule as `predict.py`. Defense, or among forwards, last-10 average TOI rank: F_top6 / F_3rd / F_4th. PP1 as-of if the player was in the top 5 PP TOI (and > 0.5 min) in at least 60% of his last 10.
- **Elasticity:** coefficient on team SOG in `player SOG ~ last-10 SOG + team SOG`, standard errors clustered by game. If share is constant, elasticity should match mean share.
- **Pregame predicted team SOG (primary):** OLS on 2021-25 team-games: `team SOG ~ team_sf_r20 + opp_sa_r20 + home + team rest + back-to-back`. A 50/50 blend of `team_sf_r20` and `opp_sa_r20` is reported as a simpler alternative (the form Tester1 used in the Nov 10 write-up).
- **Oracle** projections use that game's **actual** team SOG. They answer how much perfect volume knowledge would have helped. They are not a betting system.
- Player-level RMSE tables use skaters with **10 or more prior games** and **TOI of at least 8 minutes** in the game, so scratches and cameos do not dominate.
- Over-probability metrics use a negative binomial with dispersion k = 9.49, estimated on 2021-25 residuals of last-10 SOG, the same NB parameterization the champion uses.

The frozen champion already includes `team_sf_r20` and `opp_sa_r20`. Gain importance in the saved booster ranks `opp_sa_r20` 5th and `team_sf_r20` 16th of 26 features (`shots_r30` and `shots_car` dominate). A new volume factor has to beat, or at least add something cleaner than, those existing inputs — not just show that team shots and player shots move together after the game.

## 2. Question 1 — How stable is a player's share of team SOG?

### Stability by role

Share is a smaller, stickier number than raw SOG. A typical skater takes a little more than 6% of his team's shots. Defense, bottom-six forwards, and PP1 regulars sit in different bands, but the **ranking of players is moderately persistent**.

| split         | role    |   n_player_games |   n_players |   mean_share |   icc |   mean_within_player_sd |   lag1_corr |   first_second_half_corr |
|:--------------|:--------|-----------------:|------------:|-------------:|------:|------------------------:|------------:|-------------------------:|
| train_2021_25 | ALL     |           234856 |        1477 |        0.056 | 0.203 |                   0.041 |       0.242 |                    0.850 |
| train_2021_25 | D       |            79121 |         507 |        0.046 | 0.155 |                   0.037 |       0.191 |                    0.796 |
| train_2021_25 | C       |            75707 |         467 |        0.058 | 0.199 |                   0.042 |       0.233 |                    0.867 |
| train_2021_25 | W       |            80028 |         503 |        0.064 | 0.194 |                   0.044 |       0.241 |                    0.836 |
| train_2021_25 | D       |            79121 |         507 |        0.046 | 0.155 |                   0.037 |       0.191 |                    0.796 |
| train_2021_25 | F_top6  |            78720 |         736 |        0.079 | 0.136 |                   0.049 |       0.162 |                    0.801 |
| train_2021_25 | F_3rd   |            39360 |         855 |        0.051 | 0.074 |                   0.042 |       0.084 |                    0.655 |
| train_2021_25 | F_4th   |            37655 |         933 |        0.034 | 0.055 |                   0.036 |       0.059 |                    0.536 |
| train_2021_25 | PP1     |            63593 |         818 |        0.083 | 0.120 |                   0.050 |       0.151 |                    0.727 |
| train_2021_25 | not_PP1 |           171263 |        1472 |        0.046 | 0.112 |                   0.040 |       0.148 |                    0.774 |
| oos_2026      | ALL     |            10462 |         761 |        0.056 | 0.226 |                   0.043 |       0.224 |                    0.735 |
| oos_2026      | D       |             3539 |         263 |        0.045 | 0.171 |                   0.039 |       0.167 |                    0.664 |
| oos_2026      | C       |             3381 |         240 |        0.059 | 0.226 |                   0.045 |       0.230 |                    0.731 |
| oos_2026      | W       |             3542 |         258 |        0.063 | 0.216 |                   0.046 |       0.206 |                    0.722 |
| oos_2026      | D       |             3539 |         263 |        0.045 | 0.171 |                   0.039 |       0.167 |                    0.664 |
| oos_2026      | F_top6  |             3504 |         352 |        0.078 | 0.161 |                   0.050 |       0.155 |                    0.649 |
| oos_2026      | F_3rd   |             1752 |         346 |        0.052 | 0.077 |                   0.045 |       0.065 |                    0.212 |
| oos_2026      | F_4th   |             1667 |         332 |        0.035 | 0.100 |                   0.034 |       0.086 |                    0.277 |
| oos_2026      | PP1     |             2847 |         288 |        0.085 | 0.144 |                   0.053 |       0.123 |                    0.639 |
| oos_2026      | not_PP1 |             7615 |         718 |        0.045 | 0.120 |                   0.039 |       0.110 |                    0.509 |

On 2021-25 (TOI at least 5 min): ICC 0.203, lag-1 correlation 0.242, first-half vs second-half share correlation 0.850 (among players with enough games). Mean within-player SD of share is 0.041 against a mean share of 0.056. 2026 out of sample is similar (ICC 0.226, lag-1 0.224).

In plain language: you can know, before the game, roughly what fraction of the team's shots a regular is likely to take. You cannot know that fraction tightly. A 0.03 within-player SD on a 0.06 mean share is a lot of wobble around a real baseline.

### Does share stay constant when team volume rises?

If the defense lets you shoot and the stars take over, top shooters would take a **larger share** in high-volume games. The 2021-25 evidence does not show that.

| group                        | vol_resid_q   |     n |   mean_share |   mean_prior_share |   mean_shots |   mean_team_sog |   mean_vol_resid |
|:-----------------------------|:--------------|------:|-------------:|-------------------:|-------------:|----------------:|-----------------:|
| all skaters (toi>=8)         | Q1 low vol    | 43410 |        0.057 |              0.057 |        1.239 |          21.633 |           -8.955 |
| all skaters (toi>=8)         | Q2            | 43258 |        0.057 |              0.057 |        1.493 |          26.110 |           -3.789 |
| all skaters (toi>=8)         | Q3            | 43220 |        0.057 |              0.057 |        1.679 |          29.339 |           -0.383 |
| all skaters (toi>=8)         | Q4            | 43378 |        0.057 |              0.057 |        1.880 |          32.860 |            3.226 |
| all skaters (toi>=8)         | Q5 high vol   | 43096 |        0.057 |              0.057 |        2.238 |          39.068 |            9.427 |
| top-1 prior shooter on team  | Q1 low vol    |  2573 |        0.104 |              0.119 |        2.243 |          21.653 |           -8.958 |
| top-1 prior shooter on team  | Q2            |  2555 |        0.104 |              0.119 |        2.728 |          26.127 |           -3.790 |
| top-1 prior shooter on team  | Q3            |  2557 |        0.107 |              0.119 |        3.145 |          29.364 |           -0.383 |
| top-1 prior shooter on team  | Q4            |  2564 |        0.106 |              0.119 |        3.489 |          32.880 |            3.226 |
| top-1 prior shooter on team  | Q5 high vol   |  2548 |        0.105 |              0.119 |        4.105 |          39.097 |            9.439 |
| top-3 prior shooters on team | Q1 low vol    |  7719 |        0.091 |              0.101 |        1.981 |          21.653 |           -8.958 |
| top-3 prior shooters on team | Q2            |  7665 |        0.092 |              0.101 |        2.395 |          26.127 |           -3.790 |
| top-3 prior shooters on team | Q3            |  7671 |        0.092 |              0.102 |        2.700 |          29.364 |           -0.383 |
| top-3 prior shooters on team | Q4            |  7692 |        0.092 |              0.102 |        3.008 |          32.880 |            3.226 |
| top-3 prior shooters on team | Q5 high vol   |  7644 |        0.092 |              0.102 |        3.596 |          39.097 |            9.439 |
| D                            | Q1 low vol    | 14870 |        0.046 |              0.046 |        0.997 |          21.641 |           -8.959 |
| D                            | Q2            | 14839 |        0.046 |              0.046 |        1.197 |          26.116 |           -3.790 |
| D                            | Q3            | 14827 |        0.046 |              0.046 |        1.356 |          29.350 |           -0.381 |
| D                            | Q4            | 14825 |        0.047 |              0.047 |        1.552 |          32.867 |            3.228 |
| D                            | Q5 high vol   | 14814 |        0.047 |              0.047 |        1.840 |          39.079 |            9.435 |
| F_top6                       | Q1 low vol    | 15285 |        0.078 |              0.078 |        1.692 |          21.676 |           -8.954 |
| F_top6                       | Q2            | 15260 |        0.078 |              0.078 |        2.035 |          26.145 |           -3.790 |
| F_top6                       | Q3            | 15377 |        0.078 |              0.078 |        2.282 |          29.365 |           -0.381 |
| F_top6                       | Q4            | 15404 |        0.077 |              0.078 |        2.535 |          32.897 |            3.227 |
| F_top6                       | Q5 high vol   | 15512 |        0.077 |              0.078 |        3.018 |          39.123 |            9.448 |
| F_3rd                        | Q1 low vol    |  8493 |        0.050 |              0.049 |        1.074 |          21.510 |           -8.957 |
| F_3rd                        | Q2            |  8513 |        0.050 |              0.049 |        1.292 |          26.071 |           -3.785 |
| F_3rd                        | Q3            |  8449 |        0.049 |              0.049 |        1.438 |          29.281 |           -0.393 |
| F_3rd                        | Q4            |  8562 |        0.050 |              0.049 |        1.624 |          32.812 |            3.219 |
| F_3rd                        | Q5 high vol   |  8282 |        0.049 |              0.048 |        1.888 |          39.022 |            9.433 |
| F_4th                        | Q1 low vol    |  4762 |        0.039 |              0.035 |        0.837 |          21.689 |           -8.943 |
| F_4th                        | Q2            |  4646 |        0.040 |              0.035 |        1.032 |          26.048 |           -3.791 |
| F_4th                        | Q3            |  4567 |        0.039 |              0.035 |        1.139 |          29.327 |           -0.379 |
| F_4th                        | Q4            |  4587 |        0.037 |              0.035 |        1.223 |          32.802 |            3.224 |
| F_4th                        | Q5 high vol   |  4488 |        0.039 |              0.035 |        1.503 |          38.928 |            9.320 |

The prior top shooter on a team keeps a share of about **0.104** in the lowest volume-surprise quintile and **0.105** in the highest. The extra shots in a track-meet are spread around the roster, not concentrated on the first line. Regression of current share on prior share plus volume surprise (team SOG minus `team_sf_r20`), clustered by game, is in `tables/q1_share_vs_volume_regression.csv`. The volume-surprise coefficient is near zero for high-prior-share players as well as for the roster as a whole.

That supports a **constant-share pass-through** as the default: when a team is going to shoot 6 extra times, a 10% shooter is the one you should expect to pick up about 0.6 of those shots, not 1.0.

![Share stability](figures/q1_share_stability.png)

![Share vs volume](figures/q1_share_vs_volume.png)

## 3. Question 2 — How much of player-SOG variance is team volume vs the player's own baseline?

| split    | role         |      n |   mean_sog |   r2_player_r10 |   r2_ols_team |   r2_ols_both |   r2_inc_team_given_r10 |   elasticity_team_given_r10 |   elasticity_se |   mean_share_w_r10 |   elas_within_player |   r2_share_w_r10_x_actual_team |
|:---------|:-------------|-------:|-----------:|----------------:|--------------:|--------------:|------------------------:|----------------------------:|----------------:|-------------------:|---------------------:|-------------------------------:|
| train    | ALL          | 216414 |      1.705 |           0.152 |         0.068 |         0.225 |                   0.052 |                       0.051 |           0.000 |              0.057 |                0.055 |                          0.221 |
| train    | D            |  74192 |      1.388 |           0.108 |         0.066 |         0.183 |                   0.050 |                       0.043 |           0.001 |              0.046 |                0.047 |                          0.170 |
| train    | F_top6       |  76859 |      2.315 |           0.083 |         0.097 |         0.188 |                   0.078 |                       0.070 |           0.001 |              0.078 |                0.075 |                          0.176 |
| train    | F_3rd        |  42308 |      1.461 |           0.001 |         0.055 |         0.092 |                   0.049 |                       0.042 |           0.001 |              0.049 |                0.046 |                          0.058 |
| train    | F_4th        |  23055 |      1.143 |          -0.030 |         0.048 |         0.069 |                   0.043 |                       0.035 |           0.001 |              0.035 |                0.036 |                          0.012 |
| train    | pos_D        |  74192 |      1.388 |           0.108 |         0.066 |         0.183 |                   0.050 |                       0.043 |           0.001 |              0.046 |                0.047 |                          0.170 |
| train    | pos_C        |  69313 |      1.788 |           0.149 |         0.076 |         0.225 |                   0.056 |                       0.054 |           0.001 |              0.059 |                0.058 |                          0.221 |
| train    | pos_W        |  72909 |      1.949 |           0.132 |         0.069 |         0.213 |                   0.057 |                       0.056 |           0.001 |              0.065 |                0.062 |                          0.206 |
| train    | PP1_asof     |  58318 |      2.505 |           0.061 |         0.114 |         0.185 |                   0.093 |                       0.079 |           0.001 |              0.085 |                0.084 |                          0.168 |
| train    | not_PP1_asof | 158096 |      1.410 |           0.058 |         0.059 |         0.138 |                   0.048 |                       0.042 |           0.000 |              0.047 |                0.045 |                          0.114 |
| oos_2026 | ALL          |   9890 |      1.566 |           0.146 |         0.057 |         0.212 |                   0.047 |                       0.052 |           0.001 |              0.057 |                0.057 |                          0.203 |
| oos_2026 | D            |   3385 |      1.246 |           0.086 |         0.050 |         0.158 |                   0.042 |                       0.042 |           0.003 |              0.045 |                0.047 |                          0.138 |
| oos_2026 | F_top6       |   3529 |      2.124 |           0.093 |         0.092 |         0.191 |                   0.073 |                       0.072 |           0.004 |              0.078 |                0.077 |                          0.171 |
| oos_2026 | F_3rd        |   2035 |      1.390 |          -0.011 |         0.047 |         0.077 |                   0.047 |                       0.045 |           0.004 |              0.050 |                0.049 |                          0.039 |
| oos_2026 | F_4th        |    941 |      1.005 |          -0.030 |         0.017 |         0.036 |                   0.019 |                       0.024 |           0.007 |              0.035 |                0.029 |                         -0.009 |

On 2021-25, last-10 SOG already explains **0.152** of the variance in that night's SOG. Team SOG alone explains **0.068**. Together they reach **0.225**, so team volume adds about **0.052** of R^2 after the player baseline. The same pattern holds on 2026 (last-10 R^2 0.146; incremental team R^2 0.047). A constant-share oracle (prior share x actual team SOG) is the right structural description, but most residual variance is still player-level (hot and cold shooting nights, TOI luck, official SOG noise).

### Elasticity by role

Elasticity (extra player SOG per extra team SOG, controlling for last-10 SOG) tracks prior share:

| role         |      n |   mean_share_w_r10 |   elasticity_team_given_r10 |   elasticity_se |   elasticity_ci_lo |   elasticity_ci_hi |   elas_within_player |   elas_vol_surprise |
|:-------------|-------:|-------------------:|----------------------------:|----------------:|-------------------:|-------------------:|---------------------:|--------------------:|
| ALL          | 216414 |              0.057 |                       0.051 |           0.000 |              0.051 |              0.051 |                0.055 |               0.056 |
| D            |  74192 |              0.046 |                       0.043 |           0.001 |              0.042 |              0.045 |                0.047 |               0.047 |
| F_top6       |  76859 |              0.078 |                       0.070 |           0.001 |              0.069 |              0.071 |                0.075 |               0.075 |
| F_3rd        |  42308 |              0.049 |                       0.042 |           0.001 |              0.041 |              0.044 |                0.046 |               0.046 |
| F_4th        |  23055 |              0.035 |                       0.035 |           0.001 |              0.033 |              0.037 |                0.036 |               0.036 |
| pos_D        |  74192 |              0.046 |                       0.043 |           0.001 |              0.042 |              0.045 |                0.047 |               0.047 |
| pos_C        |  69313 |              0.059 |                       0.054 |           0.001 |              0.053 |              0.055 |                0.058 |               0.058 |
| pos_W        |  72909 |              0.065 |                       0.056 |           0.001 |              0.055 |              0.058 |                0.062 |               0.062 |
| PP1_asof     |  58318 |              0.085 |                       0.079 |           0.001 |              0.077 |              0.080 |                0.084 |               0.084 |
| not_PP1_asof | 158096 |              0.047 |                       0.042 |           0.000 |              0.041 |              0.043 |                0.045 |               0.045 |

Top-six forwards and PP1 skaters have higher elasticities because they have higher shares, not because they take over high-event games. Fourth-line forwards have small elasticities. The within-player (demeaned) estimates agree with the pooled ones, so this is not just a between-player artifact.

![Elasticity by role](figures/q2_elasticity_by_role.png)

The user's framing — offensive players shoot when the defense allows it — is half right. When a team is allowed (or happens) to shoot more, its regulars all get a piece, in proportion to role. It is **not** mainly a story of one star converting a generous opponent into a 5-SOG night while teammates stay put. And a large share of a player's night-to-night SOG still has nothing to do with the team total.

## 4. Question 3 — Can we predict team volume before the game, and does that help player projections?

### Predicting team SOG

|     n |   mae |   rmse |     r2 |   bias | split         | model           |   sd_actual |   mean_actual |
|------:|------:|-------:|-------:|-------:|:--------------|:----------------|------------:|--------------:|
| 13006 | 5.085 |  6.364 |  0.160 | -0.111 | train_2021_25 | blend_avg       |       6.946 |        29.833 |
|   584 | 4.630 |  5.937 |  0.076 |  0.192 | oos_2026      | blend_avg       |       6.182 |        27.409 |
| 13006 | 5.220 |  6.539 |  0.114 |  0.000 | train_2021_25 | own_r20         |       6.946 |        29.833 |
|   584 | 4.774 |  6.055 |  0.039 | -0.335 | oos_2026      | own_r20         |       6.182 |        27.409 |
| 13006 | 5.264 |  6.608 |  0.095 |  0.000 | train_2021_25 | opp_sa_r20      |       6.946 |        29.833 |
|   584 | 4.808 |  6.092 |  0.027 | -0.434 | oos_2026      | opp_sa_r20      |       6.182 |        27.409 |
| 13006 | 5.043 |  6.306 |  0.176 |  0.000 | train_2021_25 | ols_core        |       6.946 |        29.833 |
|   584 | 4.581 |  5.922 |  0.081 |  0.760 | oos_2026      | ols_core        |       6.182 |        27.409 |
| 13006 | 5.039 |  6.301 |  0.177 |  0.000 | train_2021_25 | ols_plus_recent |       6.946 |        29.833 |
|   584 | 4.558 |  5.902 |  0.087 |  0.751 | oos_2026      | ols_plus_recent |       6.182 |        27.409 |
| 13021 | 5.541 |  6.944 |  0.000 | -0.000 | train_2021_25 | league_mean     |       6.944 |        29.834 |
|   584 | 5.384 |  6.635 | -0.154 | -2.425 | oos_2026      | league_mean     |       6.182 |        27.409 |

Primary OLS coefficients (2021-25 team-games, standard errors clustered by team):

| term        |   coef |    se |     p |   ci_lo |   ci_hi | model    |   r2_train |   n_train |
|:------------|-------:|------:|------:|--------:|--------:|:---------|-----------:|----------:|
| const       | -6.167 | 0.766 | 0.000 |  -7.668 |  -4.666 | ols_core |      0.176 |     13006 |
| team_sf_r20 |  0.623 | 0.035 | 0.000 |   0.554 |   0.691 | ols_core |      0.176 |     13006 |
| opp_sa_r20  |  0.561 | 0.019 | 0.000 |   0.523 |   0.599 | ols_core |      0.176 |     13006 |
| home        |  1.233 | 0.157 | 0.000 |   0.925 |   1.541 | ols_core |      0.176 |     13006 |
| team_rest   |  0.032 | 0.048 | 0.498 |  -0.062 |   0.127 | ols_core |      0.176 |     13006 |
| team_b2b    | -0.782 | 0.195 | 0.000 |  -1.164 |  -0.400 | ols_core |      0.176 |     13006 |

- Own shots-for rolling 20: 0.623 (SE 0.035, 95% CI 0.554 to 0.691)
- Opponent shots-against rolling 20: 0.561 (SE 0.019, 95% CI 0.523 to 0.599)
- Home: 1.233 (SE 0.157, 95% CI 0.925 to 1.541)
- Team rest days: 0.032 (SE 0.048, 95% CI -0.062 to 0.127)
- Team back-to-back: -0.782 (SE 0.195, 95% CI -1.164 to -0.400)

On 2026 out of sample, the OLS RMSE is **5.92** team SOG (R^2 0.081). Actual SD is **6.18**. The 50/50 blend is essentially tied (RMSE 5.94, R^2 0.076). Using only the team's own rolling average is worse (RMSE 6.06, R^2 0.039), so the opponent's shots-allowed rate does add a little pregame information — just not a lot. Adding a shorter 5-game window does not really change the picture (`ols_plus_recent` in the table).

This is the binding constraint. A game in which Columbus shoots 38 against a mid-20s pregame average, or Washington shoots 17 against a high-20s average, is mostly a residual, not something the pregame rates predicted.

![Team volume OOS](figures/q3_team_volume_oos.png)

### Pass-through to player SOG

| split                      | model                        |    n |   mae |   rmse |    r2 |   brier_1.5 |   brier_2.5 |
|:---------------------------|:-----------------------------|-----:|------:|-------:|------:|------------:|------------:|
| oos_2026                   | shots_r10                    | 9890 | 1.049 |  1.357 | 0.146 |       0.221 |       0.154 |
| oos_2026                   | shots_r30                    | 9890 | 1.030 |  1.327 | 0.183 |       0.216 |       0.151 |
| oos_2026                   | shots_car                    | 9890 | 1.059 |  1.350 | 0.155 |       0.219 |       0.154 |
| oos_2026                   | share_x_own_sf_r20           | 9890 | 1.049 |  1.357 | 0.146 |       0.221 |       0.154 |
| oos_2026                   | share_x_pred_blend           | 9890 | 1.046 |  1.354 | 0.150 |       0.221 |       0.154 |
| oos_2026                   | share_x_pred_ols             | 9890 | 1.042 |  1.351 | 0.154 |       0.221 |       0.153 |
| oos_2026                   | share_x_actual_team (oracle) | 9890 | 1.016 |  1.311 | 0.203 |       0.213 |       0.148 |
| oos_2026                   | r10_plus_elastic_pregame     | 9890 | 1.044 |  1.354 | 0.150 |       0.221 |       0.154 |
| oos_2026                   | r10_plus_elastic_oracle      | 9890 | 1.019 |  1.314 | 0.199 |       0.213 |       0.148 |
| oos_2026                   | ols_current_inputs           | 9890 | 1.015 |  1.314 | 0.200 |       0.213 |       0.149 |
| oos_2026                   | ols_current_plus_predvol     | 9890 | 1.015 |  1.313 | 0.200 |       0.213 |       0.149 |
| oos_2026                   | frozen_lgbm_mu               | 9890 | 1.007 |  1.307 | 0.208 |       0.212 |       0.148 |
| oos_2026_after_model_train | shots_r10                    | 7094 | 1.048 |  1.362 | 0.141 |       0.221 |       0.155 |
| oos_2026_after_model_train | shots_r30                    | 7094 | 1.028 |  1.331 | 0.180 |       0.216 |       0.152 |
| oos_2026_after_model_train | shots_car                    | 7094 | 1.061 |  1.354 | 0.152 |       0.220 |       0.155 |
| oos_2026_after_model_train | share_x_own_sf_r20           | 7094 | 1.046 |  1.360 | 0.144 |       0.221 |       0.155 |
| oos_2026_after_model_train | share_x_pred_blend           | 7094 | 1.043 |  1.357 | 0.148 |       0.220 |       0.155 |
| oos_2026_after_model_train | share_x_pred_ols             | 7094 | 1.038 |  1.354 | 0.151 |       0.220 |       0.155 |
| oos_2026_after_model_train | share_x_actual_team (oracle) | 7094 | 1.013 |  1.310 | 0.206 |       0.212 |       0.149 |
| oos_2026_after_model_train | r10_plus_elastic_pregame     | 7094 | 1.043 |  1.359 | 0.145 |       0.221 |       0.155 |
| oos_2026_after_model_train | r10_plus_elastic_oracle      | 7094 | 1.018 |  1.316 | 0.199 |       0.213 |       0.149 |
| oos_2026_after_model_train | ols_current_inputs           | 7094 | 1.015 |  1.318 | 0.196 |       0.214 |       0.150 |
| oos_2026_after_model_train | ols_current_plus_predvol     | 7094 | 1.015 |  1.318 | 0.196 |       0.214 |       0.150 |
| oos_2026_after_model_train | frozen_lgbm_mu               | 7094 | 1.009 |  1.315 | 0.200 |       0.213 |       0.150 |

On 2026 (10+ prior games, TOI at least 8 min): last-10 SOG RMSE = **1.357**. Prior share x pregame predicted team SOG: **1.351**. Last-10 plus role elasticity x predicted volume surprise: **1.354**. A linear model using the same classes of inputs the frozen model already has: **1.314**; adding predicted team SOG on top of those inputs: **1.313**. Frozen LightGBM mu, restricted to 2026 games after the model training date: **1.315** (last-10 on that same slice: 1.362). Oracle share x actual team SOG: **1.311**.

Pregame volume, used explicitly, does not beat the current input set. The oracle shows there is information in the game's team total, but we do not have that number when the card is made. Brier scores at the 1.5 and 2.5 lines in the table above tell the same story: small or no pregame gain, a clearer (still limited) oracle gain.

![Player RMSE](figures/q3_player_rmse_oos.png)

## 5. Question 4 — Back-check on graded majority sides

The list is **76-78**, -16.82u at recorded prices. It is still a **modest, game-clustered sample**. Majority sides are informational only. Every result below uses the price already stored on `graded_sides.csv`.

For each projector, 'agrees' means the projected SOG is on the same side of the listed line as the majority side (over if proj > line, under if proj < line). 'Disagrees' is the opposite. Units are 1u risk at the recorded American price.

| projector                    |   w |   l |   n |   hit |   hit_lo |   hit_hi |   units |   mean_edge |   small | bucket    | line   | in_band   | agree_def   |
|:-----------------------------|----:|----:|----:|------:|---------:|---------:|--------:|------------:|--------:|:----------|:-------|:----------|:------------|
| model_mu                     |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.241 |       0 | all       | all    | all       | raw         |
| model_mu                     |  62 |  54 | 116 | 0.534 |    0.444 |    0.623 |  -7.641 |       0.379 |       0 | agrees    | all    | all       | raw         |
| model_mu                     |  14 |  24 |  38 | 0.368 |    0.234 |    0.527 |  -9.175 |      -0.180 |       0 | disagrees | all    | all       | raw         |
| shots_r10                    |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.179 |       0 | all       | all    | all       | raw         |
| shots_r10                    |  48 |  45 |  93 | 0.516 |    0.416 |    0.615 | -10.518 |       0.489 |       0 | agrees    | all    | all       | raw         |
| shots_r10                    |  23 |  28 |  51 | 0.451 |    0.323 |    0.586 |  -5.646 |      -0.351 |       0 | disagrees | all    | all       | raw         |
| shots_r10                    |   5 |   5 |  10 | 0.500 |    0.237 |    0.763 |  -0.652 |       0.000 |       1 | neutral   | all    | all       | raw         |
| share_x_pred_ols             |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.168 |       0 | all       | all    | all       | raw         |
| share_x_pred_ols             |  49 |  52 | 101 | 0.485 |    0.390 |    0.581 | -17.155 |       0.429 |       0 | agrees    | all    | all       | raw         |
| share_x_pred_ols             |  27 |  26 |  53 | 0.509 |    0.379 |    0.639 |   0.340 |      -0.328 |       0 | disagrees | all    | all       | raw         |
| share_x_pred_blend           |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.179 |       0 | all       | all    | all       | raw         |
| share_x_pred_blend           |  50 |  48 |  98 | 0.510 |    0.413 |    0.607 | -12.322 |       0.466 |       0 | agrees    | all    | all       | raw         |
| share_x_pred_blend           |  26 |  30 |  56 | 0.464 |    0.340 |    0.593 |  -4.494 |      -0.323 |       0 | disagrees | all    | all       | raw         |
| elastic_pregame              |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.177 |       0 | all       | all    | all       | raw         |
| elastic_pregame              |  51 |  51 | 102 | 0.500 |    0.405 |    0.595 | -14.469 |       0.436 |       0 | agrees    | all    | all       | raw         |
| elastic_pregame              |  25 |  27 |  52 | 0.481 |    0.351 |    0.613 |  -2.346 |      -0.333 |       0 | disagrees | all    | all       | raw         |
| ols_current_inputs           |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.208 |       0 | all       | all    | all       | raw         |
| ols_current_inputs           |  56 |  53 | 109 | 0.514 |    0.421 |    0.606 | -12.974 |       0.364 |       0 | agrees    | all    | all       | raw         |
| ols_current_inputs           |  20 |  25 |  45 | 0.444 |    0.309 |    0.588 |  -3.842 |      -0.170 |       0 | disagrees | all    | all       | raw         |
| frozen_mu                    |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.241 |       0 | all       | all    | all       | raw         |
| frozen_mu                    |  62 |  54 | 116 | 0.534 |    0.444 |    0.623 |  -7.641 |       0.379 |       0 | agrees    | all    | all       | raw         |
| frozen_mu                    |  14 |  24 |  38 | 0.368 |    0.234 |    0.527 |  -9.175 |      -0.180 |       0 | disagrees | all    | all       | raw         |
| mu_scaled_predvol            |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.234 |       0 | all       | all    | all       | raw         |
| mu_scaled_predvol            |  58 |  54 | 112 | 0.518 |    0.426 |    0.608 | -12.588 |       0.385 |       0 | agrees    | all    | all       | raw         |
| mu_scaled_predvol            |  18 |  24 |  42 | 0.429 |    0.291 |    0.578 |  -4.227 |      -0.170 |       0 | disagrees | all    | all       | raw         |
| share_x_actual_team (oracle) |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.128 |       0 | all       | all    | all       | raw         |
| share_x_actual_team (oracle) |  55 |  33 |  88 | 0.625 |    0.521 |    0.719 |   9.316 |       0.572 |       0 | agrees    | all    | all       | raw         |
| share_x_actual_team (oracle) |  21 |  45 |  66 | 0.318 |    0.218 |    0.438 | -26.132 |      -0.463 |       0 | disagrees | all    | all       | raw         |
| elastic_oracle               |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.136 |       0 | all       | all    | all       | raw         |
| elastic_oracle               |  55 |  35 |  90 | 0.611 |    0.508 |    0.705 |   7.197 |       0.548 |       0 | agrees    | all    | all       | raw         |
| elastic_oracle               |  21 |  43 |  64 | 0.328 |    0.226 |    0.450 | -24.013 |      -0.444 |       0 | disagrees | all    | all       | raw         |
| mu_scaled_oracle             |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |       0.190 |       0 | all       | all    | all       | raw         |
| mu_scaled_oracle             |  56 |  39 |  95 | 0.589 |    0.489 |    0.683 |   4.437 |       0.517 |       0 | agrees    | all    | all       | raw         |
| mu_scaled_oracle             |  20 |  39 |  59 | 0.339 |    0.231 |    0.466 | -21.253 |      -0.335 |       0 | disagrees | all    | all       | raw         |
| actual_team_resid_oracle     |  76 |  78 | 154 | 0.494 |    0.416 |    0.572 | -16.815 |      -0.820 |       0 | all       | all    | all       | raw         |
| actual_team_resid_oracle     |  41 |  25 |  66 | 0.621 |    0.501 |    0.729 |   8.956 |       5.288 |       0 | agrees    | all    | all       | raw         |
| actual_team_resid_oracle     |  35 |  53 |  88 | 0.398 |    0.302 |    0.502 | -25.772 |      -5.401 |       0 | disagrees | all    | all       | raw         |

### Headline splits (all lines, raw agreement, recorded prices)

- Pregame share x predicted team SOG, **agrees** with the side: 49-52 (48.5%, 95% Wilson CI 39.0%–58.1%; n=101), -17.16u
- Same projector, **disagrees**: 27-26 (50.9%, 95% Wilson CI 37.9%–63.9%; n=53), +0.34u
- Frozen `model_mu`, agrees: 62-54 (53.4%, 95% Wilson CI 44.4%–62.3%; n=116), -7.64u
- Frozen `model_mu`, disagrees: 14-24 (36.8%, 95% Wilson CI 23.4%–52.7%; n=38), -9.17u
- Oracle (share x **actual** team SOG), agrees: 55-33 (62.5%, 95% Wilson CI 52.1%–71.9%; n=88), +9.32u
- Oracle, disagrees: 21-45 (31.8%, 95% Wilson CI 21.8%–43.8%; n=66), -26.13u
- Oracle signed volume surprise (overs 'want' a high team total, unders a low one), agrees: 41-25 (62.1%, 95% Wilson CI 50.1%–72.9%; n=66), +8.96u
- Oracle signed volume surprise, disagrees: 35-53 (39.8%, 95% Wilson CI 30.2%–50.2%; n=88), -25.77u

By line and by price band, including a tighter '|projected SOG - line| >= 0.15' agreement rule, see `tables/q4_backcheck_by_projector.csv`. Several of those buckets have n < 30 and are flagged.

### When volume and the frozen model disagree

| set                            |   w |   l |   n |   hit |   hit_lo |   hit_hi |   units |   small |
|:-------------------------------|----:|----:|----:|------:|---------:|---------:|--------:|--------:|
| both agree with side           |  45 |  45 |  90 | 0.500 |    0.399 |    0.601 | -14.260 |       0 |
| both disagree with side        |  10 |  17 |  27 | 0.370 |    0.215 |    0.558 |  -6.279 |       1 |
| volume agrees, model disagrees |   4 |   7 |  11 | 0.364 |    0.152 |    0.646 |  -2.895 |       1 |
| model agrees, volume disagrees |  17 |   9 |  26 | 0.654 |    0.462 |    0.806 |   6.619 |       1 |

The disagreement sets are small. They are the only place a shadow volume factor could have changed a read relative to `model_mu`. They are not large enough, or clean enough, to justify a gate.

Card history does not add a parallel priced sample: of 91 rows in `card_decisions.csv`, 3 are marked `card` (Maxim Shabanov UNDER, Jesper Bratt OVER, Alex Laferriere UNDER, on earlier October slates). Almost all other rows are skips or no-bet final calls. This study does not invent results or prices for those card rows.

![Units vs volume surprise](figures/q4_units_vs_volume_surprise.png)

## 6. Question 5 — Same-game correlation and stacking

### Residuals in the full skater-game panel

| split         | residual                           |   icc_same_team_game |   icc_same_game_both_teams |   n_player_games |   n_team_games |   corr_team_mean_resid_vs_opponent |   n_games_for_opp_corr |   var_resid |   hit_rate |
|:--------------|:-----------------------------------|---------------------:|---------------------------:|-----------------:|---------------:|-----------------------------------:|-----------------------:|------------:|-----------:|
| train_2021_25 | after shots_r10                    |                0.018 |                      0.005 |           216414 |          12800 |                             -0.090 |               6391.000 |       2.027 |    nan     |
| train_2021_25 | after share x actual team (oracle) |               -0.056 |                     -0.027 |           216414 |          12800 |                              0.019 |               6391.000 |       1.863 |    nan     |
| train_2021_25 | I(SOG > 1.5) raw                   |                0.007 |                      0.000 |           216414 |          12800 |                            nan     |                nan     |       0.249 |      0.470 |
| train_2021_25 | I(SOG > 2.5) raw                   |                0.009 |                      0.002 |           216414 |          12800 |                            nan     |                nan     |       0.189 |      0.252 |
| train_2021_25 | I(SOG > 3.5) raw                   |                0.008 |                      0.002 |           216414 |          12800 |                            nan     |                nan     |       0.108 |      0.123 |
| oos_2026      | after shots_r10                    |                0.011 |                      0.002 |             9890 |            584 |                             -0.095 |                292.000 |       1.842 |    nan     |
| oos_2026      | after share x actual team (oracle) |               -0.056 |                     -0.027 |             9890 |            584 |                             -0.011 |                292.000 |       1.718 |    nan     |
| oos_2026      | I(SOG > 1.5) raw                   |               -0.003 |                     -0.004 |             9890 |            584 |                            nan     |                nan     |       0.245 |      0.430 |
| oos_2026      | I(SOG > 2.5) raw                   |                0.001 |                     -0.002 |             9890 |            584 |                            nan     |                nan     |       0.173 |      0.223 |
| oos_2026      | I(SOG > 3.5) raw                   |               -0.001 |                     -0.008 |             9890 |            584 |                            nan     |                nan     |       0.091 |      0.101 |

After subtracting last-10 SOG, residuals from teammates in the same game are only weakly clustered (ICC 0.018 on 2021-25). That number is small: most of a skater's leftover variance is still his own, not a hidden team factor. After subtracting prior share x actual team SOG, the ICC goes slightly negative (-0.056). That is largely mechanical — once you remove each player's share of the team total, leftover shots on a roster add up to about zero, which induces a small negative correlation among teammates. Binary over/under indicators for a typical skater are also only weakly clustered (ICC about 0.01 or less at the 1.5, 2.5, and 3.5 lines). The higher correlations on the majority list (below) come from a selected set of sides, often several on the same team and in the same direction, not from a large ICC in the league-wide player pool. The mean residual of one team in a game is correlated with the opponent's mean residual at -0.090 — not a hard zero-sum. Track meets and grinders exist: both teams can shoot a lot, or both can shoot a little.

Binary over/under indicators (SOG > 1.5 / 2.5 / 3.5) also cluster inside a team-game, which is what a stack of unders or overs is actually betting.

### Majority-list pairwise correlation

| label                                                 |   n_pairs |   n_groups |   corr |   agree_rate |   both_win |   p_win |
|:------------------------------------------------------|----------:|-----------:|-------:|-------------:|-----------:|--------:|
| any two majority sides, same game                     |       624 |         18 |  0.050 |        0.522 |      0.263 |   0.502 |
| any two majority sides, same team-game                |       316 |         36 |  0.136 |        0.566 |      0.285 |   0.502 |
| same team, same direction (both overs or both unders) |       192 |         61 |  0.177 |        0.589 |      0.281 |   0.487 |
| majority sides on opposite teams, same game           |       308 |         18 | -0.034 |        0.477 |      0.240 |   0.502 |

On the graded list, two sides in the same game have pairwise outcome correlation **0.05**. Two sides on the **same team**: **0.14**. Two sides on the same team **in the same direction**: **0.18**. Sides on opposite teams in the same game: **-0.03**.

If n sides on one team, same direction, each with success probability p and pairwise correlation rho, the variance of the combined 0/1 record is `n p (1-p) [1 + (n-1) rho]`, not `n p (1-p)`. The effective sample size is `n / (1+(n-1)rho)`. For rho = 0.18 and n = 5, five same-direction teammates count as about **2.9** independent bets. That is why Washington's unders can go 5-0 or 5-1 together, and why a night of 'the majority list went 6-1 in one game and 0-4 in another' can happen without a new defensive metric being missing from the model.

Implication for stacking: a parlay or a five-leg same-team under card is much more of a single bet on that team's shot total than it looks. If we ever had a real pregame volume edge, stacking would **amplify** it. Without that edge, stacking mainly amplifies variance. A shadow rule should **count exposure**, not treat every extra same-game side as a new independent unit.

![Same-game ICC](figures/q5_same_game_icc.png)

## 7. Nov 10, 2026 — the games that prompted the question

Official team SOG (skater-log sums): Washington 17 at Ottawa 27; Florida 28 at Columbus 38; Minnesota 24 at Montreal 28; Colorado 28 at Toronto 31; New Jersey 21 at Winnipeg 25; Detroit 32 at St. Louis 33; Nashville 30 at Los Angeles 30. Washington-Ottawa and Minnesota-Montreal went to overtime; the others were regulation.

### Washington Capitals at Ottawa Senators — Capitals held to 17 SOG

This is the low-volume game. Unders on Washington players cashed together. That is pass-through, not five independent reads on five players.

Washington sides:

- Aliaksei Protas (WSH, away vs OTT in Washington Capitals at Ottawa Senators), UNDER 1.5: actual 1 SOG, W, +0.74u at -135 (dk); team SOG 17 vs pregame SF/20 26.9
- Dylan Strome (WSH, away vs OTT in Washington Capitals at Ottawa Senators), UNDER 1.5: actual 0 SOG, W, +1.10u at 110 (dk); team SOG 17 vs pregame SF/20 26.9
- Jakob Chychrun (WSH, away vs OTT in Washington Capitals at Ottawa Senators), UNDER 2.5: actual 2 SOG, W, +0.83u at -120 (dk); team SOG 17 vs pregame SF/20 26.9
- Jordan Kyrou (WSH, away vs OTT in Washington Capitals at Ottawa Senators), UNDER 1.5: actual 0 SOG, W, +1.40u at 140 (dk); team SOG 17 vs pregame SF/20 26.9
- Tom Wilson (WSH, away vs OTT in Washington Capitals at Ottawa Senators), UNDER 1.5: actual 0 SOG, W, +1.00u at 100 (dk); team SOG 17 vs pregame SF/20 26.9

Ottawa sides:

- Tim Stutzle (OTT, home vs WSH in Washington Capitals at Ottawa Senators), OVER 2.5: actual 1 SOG, L, -1.00u at 135 (dk); team SOG 27 vs pregame SF/20 26.5
- Drake Batherson (OTT, home vs WSH in Washington Capitals at Ottawa Senators), UNDER 2.5: actual 1 SOG, W, +0.56u at -180 (dk); team SOG 27 vs pregame SF/20 26.5
- Ridly Greig (OTT, home vs WSH in Washington Capitals at Ottawa Senators), UNDER 1.5: actual 2 SOG, L, -1.00u at -125 (dk); team SOG 27 vs pregame SF/20 26.5

### Florida Panthers at Columbus Blue Jackets — Columbus 38 SOG vs a mid-20s pregame average

Columbus unders on the majority list ran into a high-volume home game. Again, the sides moved together with the team total. Pregame `team_sf_r20` did not advertise 38 shots.

Columbus sides:

- Kent Johnson (CBJ, home vs FLA in Florida Panthers at Columbus Blue Jackets), OVER 1.5: actual 0 SOG, L, -1.00u at -165 (dk); team SOG 38 vs pregame SF/20 27.8
- Valeri Nichushkin (CBJ, home vs FLA in Florida Panthers at Columbus Blue Jackets), OVER 1.5: actual 4 SOG, W, +0.95u at -105 (dk); team SOG 38 vs pregame SF/20 27.8
- Charlie Coyle (CBJ, home vs FLA in Florida Panthers at Columbus Blue Jackets), UNDER 1.5: actual 2 SOG, L, -1.00u at 100 (dk); team SOG 38 vs pregame SF/20 27.8
- Mathieu Olivier (CBJ, home vs FLA in Florida Panthers at Columbus Blue Jackets), UNDER 1.5: actual 2 SOG, L, -1.00u at -120 (dk); team SOG 38 vs pregame SF/20 27.8
- Matthew Knies (CBJ, home vs FLA in Florida Panthers at Columbus Blue Jackets), UNDER 1.5: actual 2 SOG, L, -1.00u at -120 (dk); team SOG 38 vs pregame SF/20 27.8
- Sean Monahan (CBJ, home vs FLA in Florida Panthers at Columbus Blue Jackets), UNDER 1.5: actual 3 SOG, L, -1.00u at -175 (dk); team SOG 38 vs pregame SF/20 27.8

Florida sides:

- Aaron Ekblad (FLA, away vs CBJ in Florida Panthers at Columbus Blue Jackets), OVER 1.5: actual 0 SOG, L, -1.00u at 135 (dk); team SOG 28 vs pregame SF/20 28.7
- Carter Verhaeghe (FLA, away vs CBJ in Florida Panthers at Columbus Blue Jackets), OVER 2.5: actual 4 SOG, W, +1.10u at 110 (dk); team SOG 28 vs pregame SF/20 28.7
- Gustav Forsling (FLA, away vs CBJ in Florida Panthers at Columbus Blue Jackets), OVER 1.5: actual 2 SOG, W, +1.20u at 120 (dk); team SOG 28 vs pregame SF/20 28.7
- Seth Jones (FLA, away vs CBJ in Florida Panthers at Columbus Blue Jackets), OVER 1.5: actual 0 SOG, L, -1.00u at -155 (dk); team SOG 28 vs pregame SF/20 28.7

### Nashville Predators at Los Angeles Kings (final after the earlier Tester1 write-up)

Nashville sides:

- Adam Wilsby (NSH, away vs LAK in Nashville Predators at Los Angeles Kings), UNDER 1.5: actual 1 SOG, W, +0.56u at -180 (dk); team SOG 30 vs pregame SF/20 25.6
- Mavrik Bourque (NSH, away vs LAK in Nashville Predators at Los Angeles Kings), UNDER 2.5: actual 5 SOG, L, -1.00u at -155 (dk); team SOG 30 vs pregame SF/20 25.6

Los Angeles sides:

- Alex Laferriere (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), OVER 2.5: actual 5 SOG, W, +0.61u at -165 (dk); team SOG 30 vs pregame SF/20 27.9
- Artemi Panarin (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), OVER 2.5: actual 3 SOG, W, +0.57u at -175 (dk); team SOG 30 vs pregame SF/20 27.9
- Corey Perry (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), OVER 1.5: actual 1 SOG, L, -1.00u at -130 (dk); team SOG 30 vs pregame SF/20 27.9
- Quinton Byfield (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), OVER 2.5: actual 4 SOG, W, +0.95u at -105 (dk); team SOG 30 vs pregame SF/20 27.9
- Scott Laughton (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), OVER 1.5: actual 1 SOG, L, -1.00u at 145 (dk); team SOG 30 vs pregame SF/20 27.9
- Trevor Moore (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), OVER 1.5: actual 1 SOG, L, -1.00u at -155 (dk); team SOG 30 vs pregame SF/20 27.9
- Adrian Kempe (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), UNDER 3.5: actual 3 SOG, W, +0.59u at -170 (dk); team SOG 30 vs pregame SF/20 27.9
- Brandt Clarke (LAK, home vs NSH in Nashville Predators at Los Angeles Kings), UNDER 1.5: actual 3 SOG, L, -1.00u at 110 (dk); team SOG 30 vs pregame SF/20 27.9

Team-game majority records versus volume surprise for every graded game are in `tables/q5_majority_by_team_game.csv`.

## 8. Caveats

- Official SOG includes overtime. A few extra shots in OT can push a 1.5 or 2.5. We did not build a regulation-only SOG series.
- 2026 is still a short season. Early-season roster churn is real even though the league labels those games as regular season.
- The majority-list back-check is a few dozen to 154 sides in 18 games. Nested correlation means the effective N is smaller than the raw side count. Wilson intervals are on the sides as if they were independent and are therefore a bit tight.
- No pregame game-totals lines were available. A totals line could, in principle, be a better volume predictor than rolling SF/SA; that remains untested here.
- Lineup changes, goalie starts, and score effects (leading teams shooting less late) are not modeled. Stale lineups (for example the Nov 10 Columbus TOI misses Tester1 flagged) can move a player's share independently of team volume.
- `share_w_r10` is not renormalized for tonight's scratches. If a top shooter is out, teammates' expected shares should rise. That is a lineup problem, already partly covered by the lineup test, not a volume problem.
- Frozen-model RMSE on early 2026 may be slightly in-sample. The post-2026-10-10 slice is the fairer one.
- This study does not re-grade `sig_opp`. Tester1's 25-41 when `sig_opp` agreed with the side stands as a majority-list observation; it is consistent with a weak, noisy slot-SA test on a small correlated sample, not a proof that opponent shot-sharing does not exist.

## 9. Recommendation (paper / shadow only)

**Do not** change the frozen champion, the prereg file, `track.py`, or the seven-test majority vote. Team volume is a real common factor in player SOG, but the part we can know **before** the game is already weakly present in `team_sf_r20` and `opp_sa_r20`, and an explicit pregame share x predicted-volume rule does not reliably separate winners from losers on the sides we have already graded.

**Do** add a paper-only shadow log, starting with the next D-window slate, with no effect on gates or cards:

1. **Pregame team volume.** For each team: `pred_team_sog = 0.5 * team_sf_r20 + 0.5 * opp_sa_r20` (the blend is as good as the fitted OLS, simpler, and locked now). Also store the OLS prediction if we want a later comparison, but the logged rule should be the blend so it cannot be refit after seeing results.
2. **Player pass-through.** `proj_vol = share_w_r10 * pred_team_sog` for every listed skater (10+ prior games). Log `proj_vol`, the listed line, whether it agrees with the majority side, and the gap vs `model_mu`.
3. **Grade later, at recorded prices only**, the split 'volume agrees vs disagrees with the majority side,' overall and inside the -150 band, and the disagreement set vs `model_mu`. Pre-register that we will not act on this until at least 100 additional decided sides, and that we will report Wilson intervals and same-game clustering.
4. **Same-game exposure.** For each game, log how many majority sides are on the same team and in the same direction. When reviewing a night, report results as team-game clusters (as in section 7), not only as a flat W-L. Optionally, compute a correlated-units or effective-N figure using rho approximately 0.18 as a starting value from this study, to be updated only on a pre-declared schedule.
5. **Do not** restack or fade a side solely because teammates are also on the list. The shadow log is there so we can see whether a volume disagreement or a heavy same-team stack would have been useful, without spending that look on the live card.

If, after the pre-registered sample, pregame volume agreement still does not beat disagreement by a margin that survives clustering, drop the factor. If it does, the next step would be a **challenger / shadow model** that uses an explicit share x predicted-volume term, still leaving the frozen champion untouched.

## Files

- `analyze.py` — this study (read-only on production data).
- `data/s2026_nov10.csv` — official Nov 10 skater logs fetched for this folder.
- `tables/` — CSV copies of every table.
- `figures/` — plots referenced above.


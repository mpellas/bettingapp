#!/usr/bin/env python3
from __future__ import annotations
import numpy as np
import pandas as pd
from lib_util import HERE, wilson, fmt_pct, fmt_wl, fmt_wl_row


def pick_rec(rec, projector, bucket, line="all", in_band="all", agree_def="raw"):
    sub = rec[(rec.projector == projector) & (rec.bucket == bucket) & (rec.line == line)
              & (rec.in_band == in_band) & (rec.agree_def == agree_def)]
    return sub.iloc[0] if len(sub) else None


def _mget(metrics, split, model, field="rmse"):
    sub = metrics[(metrics.split == split) & (metrics.model == model)]
    return float(sub[field].iloc[0]) if len(sub) else np.nan


def list_sides(part):
    lines = []
    for _, r in part.iterrows():
        ha = "home" if r.homeRoad == "H" else "away"
        team = r.teamAbbrev if pd.notna(r.teamAbbrev) else "?"
        opp = r.opponentTeamAbbrev if pd.notna(r.opponentTeamAbbrev) else "?"
        actual = r.actual if pd.notna(getattr(r, "actual", np.nan)) else r.shots
        bits = [f"- {r.player} ({team}, {ha} vs {opp} in {r.game}), {r.side} {r.line}: actual {int(actual) if pd.notna(actual) else '?'} SOG, {r.result}"]
        if pd.notna(r.units):
            bits.append(f", {r.units:+.2f}u at {int(r.price)} ({r.price_source})")
        if pd.notna(r.team_sog) and pd.notna(r.team_sf_r20):
            bits.append(f"; team SOG {int(r.team_sog)} vs pregame SF/20 {r.team_sf_r20:.1f}")
        lines.append("".join(bits))
    return "\n".join(lines) if lines else "(none found)"


def sides_for(graded_m, game_substr, team=None, side=None):
    part = graded_m[graded_m.game.str.contains(game_substr, case=False, na=False)]
    if team:
        part = part[part.teamAbbrev == team]
    if side:
        part = part[part.side.str.upper() == side]
    return part.sort_values(["side", "player"])


def cap_share(capture, group, q):
    sub = capture[(capture.group == group) & (capture.vol_resid_q.astype(str).str.contains(q))]
    return float(sub.mean_share.iloc[0]) if len(sub) else np.nan


def pair_val(pairs, substr, field="corr"):
    sub = pairs[pairs.label.str.contains(substr, regex=False)]
    return float(sub[field].iloc[0]) if len(sub) and pd.notna(sub[field].iloc[0]) else np.nan


def write_report(ctx):
    (df, stab, capture, share_vol, var_tbl, elas,
     team_pred, team_models, team_metrics, team_coefs,
     pass_df, pass_metrics, lin_coefs,
     graded_m, rec, conflict, icc_tbl, pairs, per_game,
     meta, k_nb, card) = ctx

    train_pg = int(((df.train) & (df.toi >= 5)).sum())
    oos_pg = int(((df.oos) & (df.toi >= 5)).sum())
    train_games = int(df[df.train].gameId.nunique())
    oos_games = int(df[df.oos].gameId.nunique())
    nov10_games = int(df[df.gameDate == "2026-11-10"].gameId.nunique())

    stab_all = stab[(stab.split == "train_2021_25") & (stab.role == "ALL")].iloc[0]
    stab_oos = stab[(stab.split == "oos_2026") & (stab.role == "ALL")].iloc[0]
    var_all = var_tbl[(var_tbl.split == "train") & (var_tbl.role == "ALL")].iloc[0]
    var_oos = var_tbl[(var_tbl.split == "oos_2026") & (var_tbl.role == "ALL")].iloc[0]

    r2_ols = _mget(team_metrics, "oos_2026", "ols_core", "r2")
    rmse_ols = _mget(team_metrics, "oos_2026", "ols_core", "rmse")
    sd_oos = _mget(team_metrics, "oos_2026", "ols_core", "sd_actual")
    r2_blend = _mget(team_metrics, "oos_2026", "blend_avg", "r2")
    rmse_blend = _mget(team_metrics, "oos_2026", "blend_avg", "rmse")
    r2_own = _mget(team_metrics, "oos_2026", "own_r20", "r2")
    rmse_own = _mget(team_metrics, "oos_2026", "own_r20", "rmse")

    top1_low = cap_share(capture, "top-1 prior shooter on team", "Q1")
    top1_high = cap_share(capture, "top-1 prior shooter on team", "Q5")

    gw = int((graded_m.result == "W").sum()); gl = int((graded_m.result == "L").sum())
    gunits = float(graded_m.units.sum())

    vol_ag = pick_rec(rec, "share_x_pred_ols", "agrees")
    vol_dg = pick_rec(rec, "share_x_pred_ols", "disagrees")
    mu_ag = pick_rec(rec, "model_mu", "agrees")
    mu_dg = pick_rec(rec, "model_mu", "disagrees")
    ora_ag = pick_rec(rec, "share_x_actual_team (oracle)", "agrees")
    ora_dg = pick_rec(rec, "share_x_actual_team (oracle)", "disagrees")
    resid_ag = pick_rec(rec, "actual_team_resid_oracle", "agrees")
    resid_dg = pick_rec(rec, "actual_team_resid_oracle", "disagrees")

    core = team_coefs[team_coefs.model == "ols_core"].set_index("term")

    def coef_s(term):
        if term not in core.index:
            return "n/a"
        r = core.loc[term]
        return f"{r.coef:.3f} (SE {r.se:.3f}, 95% CI {r.ci_lo:.3f} to {r.ci_hi:.3f})"

    icc_r10 = icc_tbl[(icc_tbl.split == "train_2021_25") & (icc_tbl.residual == "after shots_r10")]
    icc_ora = icc_tbl[(icc_tbl.split == "train_2021_25") & (icc_tbl.residual.str.contains("oracle"))]
    icc_r10 = icc_r10.iloc[0] if len(icc_r10) else None
    icc_ora = icc_ora.iloc[0] if len(icc_ora) else None

    rho_same_game = pair_val(pairs, "any two majority sides, same game")
    rho_same_team = pair_val(pairs, "any two majority sides, same team-game")
    rho_same_dir = pair_val(pairs, "same team, same direction")
    rho_opp = pair_val(pairs, "opposite teams")

    rmse_r10_oos = _mget(pass_metrics, "oos_2026", "shots_r10")
    rmse_sharepred_oos = _mget(pass_metrics, "oos_2026", "share_x_pred_ols")
    rmse_elastic_oos = _mget(pass_metrics, "oos_2026", "r10_plus_elastic_pregame")
    rmse_current_oos = _mget(pass_metrics, "oos_2026", "ols_current_inputs")
    rmse_current_plus_oos = _mget(pass_metrics, "oos_2026", "ols_current_plus_predvol")
    rmse_oracle_oos = _mget(pass_metrics, "oos_2026", "share_x_actual_team (oracle)")
    rmse_frozen_oos = _mget(pass_metrics, "oos_2026_after_model_train", "frozen_lgbm_mu")
    rmse_r10_after = _mget(pass_metrics, "oos_2026_after_model_train", "shots_r10")
    inc_oracle = (rmse_r10_oos - rmse_oracle_oos) / rmse_r10_oos if rmse_r10_oos else np.nan

    trained_through = meta.get("trained_through")
    stab_show = stab[stab.role.isin(["ALL", "D", "C", "W", "F_top6", "F_3rd", "F_4th", "PP1", "not_PP1"])][
        ["split", "role", "n_player_games", "n_players", "mean_share", "icc", "mean_within_player_sd", "lag1_corr", "first_second_half_corr"]
    ].round(3)
    var_show = var_tbl[["split", "role", "n", "mean_sog", "r2_player_r10", "r2_ols_team", "r2_ols_both",
                        "r2_inc_team_given_r10", "elasticity_team_given_r10", "elasticity_se",
                        "mean_share_w_r10", "elas_within_player", "r2_share_w_r10_x_actual_team"]].copy()
    pass_show = pass_metrics[pass_metrics.split.isin(["oos_2026", "oos_2026_after_model_train"])][
        ["split", "model", "n", "mae", "rmse", "r2", "brier_1.5", "brier_2.5"]
    ].copy()
    rec_show = rec[(rec.line == "all") & (rec.in_band == "all") & (rec.agree_def == "raw")].copy()
    elas_show = var_tbl[var_tbl.split == "train"][
        ["role", "n", "mean_share_w_r10", "elasticity_team_given_r10", "elasticity_se",
         "elasticity_ci_lo", "elasticity_ci_hi", "elas_within_player", "elas_vol_surprise"]
    ]
    cap_show = capture[capture.group.isin(["all skaters (toi>=8)", "top-1 prior shooter on team",
                                           "top-3 prior shooters on team", "F_top6", "F_3rd", "F_4th", "D"])][
        ["group", "vol_resid_q", "n", "mean_share", "mean_prior_share", "mean_shots", "mean_team_sog", "mean_vol_resid"]
    ]

    wsh = sides_for(graded_m, "Washington Capitals at Ottawa", "WSH")
    ott = sides_for(graded_m, "Washington Capitals at Ottawa", "OTT")
    cbj = sides_for(graded_m, "Florida Panthers at Columbus", "CBJ")
    fla = sides_for(graded_m, "Florida Panthers at Columbus", "FLA")
    nsh = sides_for(graded_m, "Nashville Predators at Los Angeles", "NSH")
    lak = sides_for(graded_m, "Nashville Predators at Los Angeles", "LAK")

    eff_n = f"{5 / (1 + 4 * rho_same_dir):.1f}" if np.isfinite(rho_same_dir) else "far fewer than 5"
    rho_s = f"{rho_same_dir:.2f}" if np.isfinite(rho_same_dir) else "the estimate above"
    rho_shadow = f"{rho_same_dir:.2f}" if np.isfinite(rho_same_dir) else "0.3"

    L = []
    A = L.append

    A("# How NHL team shot volume translates to individual shots on goal")
    A("")
    A("**Research only. Paper / shadow implications only. This study does not change the frozen model, `prereg_2026_wk5-18_PUBLISHED_20261005.yaml`, or `track.py`.**")
    A("")
    A("Work folder: `nhl-sog/research/team_to_player_shots/`. Generated 2026-11-11 (America/Los_Angeles).")
    A("")
    A("## Short answer")
    A("")
    A(f"A player's **share of his team's shots on goal is moderately stable**, but most of the game-to-game swing in an individual player's SOG is still his own noise, not the team's shot total. On 2021-25 data, the within-player ICC of SOG share is **{stab_all.icc:.2f}**, and the lag-1 game-to-game correlation of share is **{stab_all.lag1_corr:.2f}**. When a team shoots more than usual, that extra volume is shared **roughly in proportion to prior share**. Top prior shooters do **not** systematically swallow a larger fraction of the extra shots (their share is essentially flat from low-volume to high-volume games: {top1_low:.3f} in the lowest volume-surprise quintile vs {top1_high:.3f} in the highest).")
    A("")
    A(f"After accounting for a player's last-10 SOG average, **one extra team shot is associated with about {var_all.elasticity_team_given_r10:.3f} extra SOG for a typical rostered skater** (95% CI {var_all.elasticity_ci_lo:.3f}-{var_all.elasticity_ci_hi:.3f}), which is almost the same as that skater's mean prior share ({var_all.mean_share_w_r10:.3f}). Team SOG in the same game explains only a **modest slice** of player-SOG variance once the player's own baseline is in the model: incremental R^2 of about **{var_all.r2_inc_team_given_r10:.3f}** on 2021-25 (player last-10 alone: R^2 {var_all.r2_player_r10:.3f}; both: {var_all.r2_ols_both:.3f}).")
    A("")
    A(f"**Pregame team volume is only weakly predictable.** On 2026 games held out of the volume model, an OLS that uses the team's own shots-for rolling 20, the opponent's shots-against rolling 20, home/away, and rest has **R^2 = {r2_ols:.3f} and RMSE = {rmse_ols:.2f}**, against an actual SD of **{sd_oos:.2f}** team SOG. A simple 50/50 blend of own SF/20 and opponent SA/20 is about as good (R^2 {r2_blend:.3f}, RMSE {rmse_blend:.2f}). Game totals lines were **not on file**, so they were not used. Because of that weak predictability, a pregame volume-adjusted player projection (prior share x predicted team SOG) barely moves player-level RMSE on 2026 relative to last-10 SOG alone ({rmse_sharepred_oos:.3f} vs {rmse_r10_oos:.3f}). An **oracle** that is allowed to use the team's actual shot total — which you cannot bet — does better ({rmse_oracle_oos:.3f}, a {100*inc_oracle:.1f}% RMSE cut vs last-10). The Nov 10 clustering (Washington's unders cashing when the Capitals were held to 17 SOG; Columbus unders getting wrecked when the Blue Jackets fired 38) is exactly this oracle pattern: real pass-through, visible only after the shots have already been taken.")
    A("")
    A(f"On the **{gw}-{gl}** majority-list sides already graded at recorded prices ({gunits:+.2f}u), a pregame share x predicted-volume projection **does not cleanly separate winners from losers**. When it agreed with the listed side: {fmt_wl_row(vol_ag)}. When it disagreed: {fmt_wl_row(vol_dg)}. The frozen `model_mu` agreement split is {fmt_wl_row(mu_ag)} vs {fmt_wl_row(mu_dg)}. Using **actual** team SOG after the fact (oracle) is the ceiling: {fmt_wl_row(ora_ag)} when share x actual team SOG agreed with the side, vs {fmt_wl_row(ora_dg)} when it disagreed. That ceiling is informative, but it is not a betting rule.")
    A("")
    A(f"Same-game outcomes are **positively correlated**, especially for majority sides on the same team and in the same direction (pairwise correlation {rho_same_dir:.2f} among those pairs; {rho_same_team:.2f} for any two sides on the same team; {rho_same_game:.2f} for any two sides in the same game). Five Washington unders on the same night are not five independent bets. This matters for how we read a night like Nov 10 and for any future stacking rule. It is not, by itself, a reason to change the frozen model.")
    A("")
    A("**Recommendation (paper/shadow only):** do **not** add a team-volume factor to the frozen champion or to the seven-test majority vote. Do start a paper-only shadow log of a pregame volume projection and of same-game exposure, described at the end of this report. The current model already has `team_sf_r20` and `opp_sa_r20` as inputs; `team_sf_r20` is a weak contributor, `opp_sa_r20` is used more heavily, and Tester1's finding that `sig_opp` has not helped the majority list is consistent with a noisy, already-partly-used defensive signal rather than with a missing team-volume term we can simply turn on.")
    A("")

    # stash computed bits for part 2 via a sidecar dict written by returning (text_so_far, extras)
    extras = dict(
        train_pg=train_pg, oos_pg=oos_pg, train_games=train_games, oos_games=oos_games,
        nov10_games=nov10_games, stab_all=stab_all, stab_oos=stab_oos, var_all=var_all, var_oos=var_oos,
        r2_ols=r2_ols, rmse_ols=rmse_ols, sd_oos=sd_oos, r2_blend=r2_blend, rmse_blend=rmse_blend,
        r2_own=r2_own, rmse_own=rmse_own, top1_low=top1_low, top1_high=top1_high,
        gw=gw, gl=gl, gunits=gunits, vol_ag=vol_ag, vol_dg=vol_dg, mu_ag=mu_ag, mu_dg=mu_dg,
        ora_ag=ora_ag, ora_dg=ora_dg, resid_ag=resid_ag, resid_dg=resid_dg,
        coef_s=coef_s, icc_r10=icc_r10, icc_ora=icc_ora,
        rho_same_game=rho_same_game, rho_same_team=rho_same_team, rho_same_dir=rho_same_dir, rho_opp=rho_opp,
        rmse_r10_oos=rmse_r10_oos, rmse_sharepred_oos=rmse_sharepred_oos, rmse_elastic_oos=rmse_elastic_oos,
        rmse_current_oos=rmse_current_oos, rmse_current_plus_oos=rmse_current_plus_oos,
        rmse_oracle_oos=rmse_oracle_oos, rmse_frozen_oos=rmse_frozen_oos, rmse_r10_after=rmse_r10_after,
        inc_oracle=inc_oracle, trained_through=trained_through, k_nb=k_nb, card=card,
        stab_show=stab_show, var_show=var_show, pass_show=pass_show, rec_show=rec_show,
        elas_show=elas_show, cap_show=cap_show, team_metrics=team_metrics, team_coefs=team_coefs,
        conflict=conflict, icc_tbl=icc_tbl, pairs=pairs,
        wsh=wsh, ott=ott, cbj=cbj, fla=fla, nsh=nsh, lak=lak,
        eff_n=eff_n, rho_s=rho_s, rho_shadow=rho_shadow, share_vol=share_vol,
    )
    body2 = _report_rest(extras)
    report = "\n".join(L) + "\n" + body2
    path = HERE / "REPORT.md"
    path.write_text(report)
    return path


def _report_rest(e):
    A_lines = []
    A = A_lines.append
    A("## 1. Data and methods")
    A("")
    A("### Data")
    A("")
    A("- Player-game shots on goal, TOI, PP/SH TOI, and shot attempts from the existing season pickles `data/s2021.pkl`-`data/s2026.pkl` (NHL official skater game logs, `gameTypeId=2`).")
    A(f"- 2026 official logs on the box ran through Nov 9 (game IDs up to 2026020285). **Nov 10's seven games were fetched for this folder only** from the same NHL stats API (`summary`, `timeonice`, `realtime`) and saved under `research/team_to_player_shots/data/s2026_nov10.*`. The production pickle was not overwritten. Nov 10 coverage: {e['nov10_games']} games, including Washington at Ottawa and Florida at Columbus.")
    A("- Official classification: the 2026-27 regular season is `gameType` 2 starting **2026-09-29** (confirmed on the NHL score API for 2026020001). Early-season rosters show more unique skaters than later weeks, so 2026 results are also reported with the usual 10-prior-game filter.")
    A(f"- Sample after dropping zero-TOI rows: **{e['train_games']} games / {e['train_pg']:,} skater-games in 2021-25** (fit) and **{e['oos_games']} games / {e['oos_pg']:,} skater-games in 2026 through Nov 10** (out of sample).")
    A("- Team SOG is the sum of skater SOG in that team-game (18 skaters is typical; goalies are not in the logs). This matches official team SOG on the Nov 10 games we checked (Washington 17, Ottawa 27, Columbus 38, Florida 28, Nashville 30, Los Angeles 30).")
    A("- Majority-list back-check uses `majority/graded_sides.csv` as it stood when this ran (recorded price = Fliff when offered, otherwise DraftKings; units already on the file). No prices were invented or backfilled.")
    A("- Card history (`card_decisions.csv`) is almost all skips and no-bet final calls (3 `card` rows in the file). The priced evaluation is the majority list, which is informational only.")
    A("- **Game totals lines are not stored** in captures or sheets (captures hold SOG and saves lines only). Totals were not used as a predictor. No Odds API credits and no Fliff credits were spent.")
    A("")
    A("### What was fit where")
    A("")
    A("- Share stability, elasticity, and the team-volume regression were **fit on 2021-25 only**.")
    A("- 2026 is held out for confirmation, including Nov 10.")
    A("- All rolling features (`shots_r10`, `share_w_r10`, `team_sf_r20`, `opp_sa_r20`, rest, and so on) are **strictly as-of the game**: they use only prior games, the same way `features.py` does.")
    A(f"- The frozen LightGBM (`models/model_c3ab760178`, trained_through {e['trained_through']}) was scored **read-only** onto 2026 games for a comparison of RMSEs. Those predictions were written only under this research folder. `predict.py --rescore` was not run, and no pick file was changed.")
    A("- Frozen-model predictions on 2026 games dated **on or before 2026-10-10** may not be fully out of sample if training included early 2026. RMSE for the frozen model is therefore also reported on **2026 games after 2026-10-10 only**.")
    A("")
    A("### Definitions")
    A("")
    A("- **Share** = player SOG / team SOG in that game.")
    A("- **Volume-weighted prior share** `share_w_r10` = player's last-10 average SOG / average team SOG in those same 10 games. This is the constant-share forecast ingredient.")
    A("- **Role (as-of):** same slot rule as `predict.py`. Defense, or among forwards, last-10 average TOI rank: F_top6 / F_3rd / F_4th. PP1 as-of if the player was in the top 5 PP TOI (and > 0.5 min) in at least 60% of his last 10.")
    A("- **Elasticity:** coefficient on team SOG in `player SOG ~ last-10 SOG + team SOG`, standard errors clustered by game. If share is constant, elasticity should match mean share.")
    A("- **Pregame predicted team SOG (primary):** OLS on 2021-25 team-games: `team SOG ~ team_sf_r20 + opp_sa_r20 + home + team rest + back-to-back`. A 50/50 blend of `team_sf_r20` and `opp_sa_r20` is reported as a simpler alternative (the form Tester1 used in the Nov 10 write-up).")
    A("- **Oracle** projections use that game's **actual** team SOG. They answer how much perfect volume knowledge would have helped. They are not a betting system.")
    A("- Player-level RMSE tables use skaters with **10 or more prior games** and **TOI of at least 8 minutes** in the game, so scratches and cameos do not dominate.")
    A(f"- Over-probability metrics use a negative binomial with dispersion k = {e['k_nb']:.2f}, estimated on 2021-25 residuals of last-10 SOG, the same NB parameterization the champion uses.")
    A("")
    A("The frozen champion already includes `team_sf_r20` and `opp_sa_r20`. Gain importance in the saved booster ranks `opp_sa_r20` 5th and `team_sf_r20` 16th of 26 features (`shots_r30` and `shots_car` dominate). A new volume factor has to beat, or at least add something cleaner than, those existing inputs — not just show that team shots and player shots move together after the game.")
    A("")
    A("## 2. Question 1 — How stable is a player's share of team SOG?")
    A("")
    A("### Stability by role")
    A("")
    A("Share is a smaller, stickier number than raw SOG. A typical skater takes a little more than 6% of his team's shots. Defense, bottom-six forwards, and PP1 regulars sit in different bands, but the **ranking of players is moderately persistent**.")
    A("")
    A(e["stab_show"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    sa, so = e["stab_all"], e["stab_oos"]
    A(f"On 2021-25 (TOI at least 5 min): ICC {sa.icc:.3f}, lag-1 correlation {sa.lag1_corr:.3f}, first-half vs second-half share correlation {sa.first_second_half_corr:.3f} (among players with enough games). Mean within-player SD of share is {sa.mean_within_player_sd:.3f} against a mean share of {sa.mean_share:.3f}. 2026 out of sample is similar (ICC {so.icc:.3f}, lag-1 {so.lag1_corr:.3f}).")
    A("")
    A("In plain language: you can know, before the game, roughly what fraction of the team's shots a regular is likely to take. You cannot know that fraction tightly. A 0.03 within-player SD on a 0.06 mean share is a lot of wobble around a real baseline.")
    A("")
    A("### Does share stay constant when team volume rises?")
    A("")
    A("If the defense lets you shoot and the stars take over, top shooters would take a **larger share** in high-volume games. The 2021-25 evidence does not show that.")
    A("")
    A(e["cap_show"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A(f"The prior top shooter on a team keeps a share of about **{e['top1_low']:.3f}** in the lowest volume-surprise quintile and **{e['top1_high']:.3f}** in the highest. The extra shots in a track-meet are spread around the roster, not concentrated on the first line. Regression of current share on prior share plus volume surprise (team SOG minus `team_sf_r20`), clustered by game, is in `tables/q1_share_vs_volume_regression.csv`. The volume-surprise coefficient is near zero for high-prior-share players as well as for the roster as a whole.")
    A("")
    A("That supports a **constant-share pass-through** as the default: when a team is going to shoot 6 extra times, a 10% shooter is the one you should expect to pick up about 0.6 of those shots, not 1.0.")
    A("")
    A("![Share stability](figures/q1_share_stability.png)")
    A("")
    A("![Share vs volume](figures/q1_share_vs_volume.png)")
    A("")
    A("## 3. Question 2 — How much of player-SOG variance is team volume vs the player's own baseline?")
    A("")
    A(e["var_show"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    va, vo = e["var_all"], e["var_oos"]
    A(f"On 2021-25, last-10 SOG already explains **{va.r2_player_r10:.3f}** of the variance in that night's SOG. Team SOG alone explains **{va.r2_ols_team:.3f}**. Together they reach **{va.r2_ols_both:.3f}**, so team volume adds about **{va.r2_inc_team_given_r10:.3f}** of R^2 after the player baseline. The same pattern holds on 2026 (last-10 R^2 {vo.r2_player_r10:.3f}; incremental team R^2 {vo.r2_inc_team_given_r10:.3f}). A constant-share oracle (prior share x actual team SOG) is the right structural description, but most residual variance is still player-level (hot and cold shooting nights, TOI luck, official SOG noise).")
    A("")
    A("### Elasticity by role")
    A("")
    A("Elasticity (extra player SOG per extra team SOG, controlling for last-10 SOG) tracks prior share:")
    A("")
    A(e["elas_show"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A("Top-six forwards and PP1 skaters have higher elasticities because they have higher shares, not because they take over high-event games. Fourth-line forwards have small elasticities. The within-player (demeaned) estimates agree with the pooled ones, so this is not just a between-player artifact.")
    A("")
    A("![Elasticity by role](figures/q2_elasticity_by_role.png)")
    A("")
    A("The user's framing — offensive players shoot when the defense allows it — is half right. When a team is allowed (or happens) to shoot more, its regulars all get a piece, in proportion to role. It is **not** mainly a story of one star converting a generous opponent into a 5-SOG night while teammates stay put. And a large share of a player's night-to-night SOG still has nothing to do with the team total.")
    A("")
    return "\n".join(A_lines) + "\n" + _report_rest2(e)


def _report_rest2(e):
    A_lines = []
    A = A_lines.append
    A("## 4. Question 3 — Can we predict team volume before the game, and does that help player projections?")
    A("")
    A("### Predicting team SOG")
    A("")
    A(e["team_metrics"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A("Primary OLS coefficients (2021-25 team-games, standard errors clustered by team):")
    A("")
    A(e["team_coefs"][e["team_coefs"].model == "ols_core"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    cs = e["coef_s"]
    A(f"- Own shots-for rolling 20: {cs('team_sf_r20')}")
    A(f"- Opponent shots-against rolling 20: {cs('opp_sa_r20')}")
    A(f"- Home: {cs('home')}")
    A(f"- Team rest days: {cs('team_rest')}")
    A(f"- Team back-to-back: {cs('team_b2b')}")
    A("")
    A(f"On 2026 out of sample, the OLS RMSE is **{e['rmse_ols']:.2f}** team SOG (R^2 {e['r2_ols']:.3f}). Actual SD is **{e['sd_oos']:.2f}**. The 50/50 blend is essentially tied (RMSE {e['rmse_blend']:.2f}, R^2 {e['r2_blend']:.3f}). Using only the team's own rolling average is worse (RMSE {e['rmse_own']:.2f}, R^2 {e['r2_own']:.3f}), so the opponent's shots-allowed rate does add a little pregame information — just not a lot. Adding a shorter 5-game window does not really change the picture (`ols_plus_recent` in the table).")
    A("")
    A("This is the binding constraint. A game in which Columbus shoots 38 against a mid-20s pregame average, or Washington shoots 17 against a high-20s average, is mostly a residual, not something the pregame rates predicted.")
    A("")
    A("![Team volume OOS](figures/q3_team_volume_oos.png)")
    A("")
    A("### Pass-through to player SOG")
    A("")
    A(e["pass_show"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A(f"On 2026 (10+ prior games, TOI at least 8 min): last-10 SOG RMSE = **{e['rmse_r10_oos']:.3f}**. Prior share x pregame predicted team SOG: **{e['rmse_sharepred_oos']:.3f}**. Last-10 plus role elasticity x predicted volume surprise: **{e['rmse_elastic_oos']:.3f}**. A linear model using the same classes of inputs the frozen model already has: **{e['rmse_current_oos']:.3f}**; adding predicted team SOG on top of those inputs: **{e['rmse_current_plus_oos']:.3f}**. Frozen LightGBM mu, restricted to 2026 games after the model training date: **{e['rmse_frozen_oos']:.3f}** (last-10 on that same slice: {e['rmse_r10_after']:.3f}). Oracle share x actual team SOG: **{e['rmse_oracle_oos']:.3f}**.")
    A("")
    A("Pregame volume, used explicitly, does not beat the current input set. The oracle shows there is information in the game's team total, but we do not have that number when the card is made. Brier scores at the 1.5 and 2.5 lines in the table above tell the same story: small or no pregame gain, a clearer (still limited) oracle gain.")
    A("")
    A("![Player RMSE](figures/q3_player_rmse_oos.png)")
    A("")
    A("## 5. Question 4 — Back-check on graded majority sides")
    A("")
    A(f"The list is **{e['gw']}-{e['gl']}**, {e['gunits']:+.2f}u at recorded prices. It is still a **modest, game-clustered sample**. Majority sides are informational only. Every result below uses the price already stored on `graded_sides.csv`.")
    A("")
    A("For each projector, 'agrees' means the projected SOG is on the same side of the listed line as the majority side (over if proj > line, under if proj < line). 'Disagrees' is the opposite. Units are 1u risk at the recorded American price.")
    A("")
    A(e["rec_show"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A("### Headline splits (all lines, raw agreement, recorded prices)")
    A("")
    A(f"- Pregame share x predicted team SOG, **agrees** with the side: {fmt_wl_row(e['vol_ag'])}")
    A(f"- Same projector, **disagrees**: {fmt_wl_row(e['vol_dg'])}")
    A(f"- Frozen `model_mu`, agrees: {fmt_wl_row(e['mu_ag'])}")
    A(f"- Frozen `model_mu`, disagrees: {fmt_wl_row(e['mu_dg'])}")
    A(f"- Oracle (share x **actual** team SOG), agrees: {fmt_wl_row(e['ora_ag'])}")
    A(f"- Oracle, disagrees: {fmt_wl_row(e['ora_dg'])}")
    A(f"- Oracle signed volume surprise (overs 'want' a high team total, unders a low one), agrees: {fmt_wl_row(e['resid_ag'])}")
    A(f"- Oracle signed volume surprise, disagrees: {fmt_wl_row(e['resid_dg'])}")
    A("")
    A("By line and by price band, including a tighter '|projected SOG - line| >= 0.15' agreement rule, see `tables/q4_backcheck_by_projector.csv`. Several of those buckets have n < 30 and are flagged.")
    A("")
    A("### When volume and the frozen model disagree")
    A("")
    A(e["conflict"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A("The disagreement sets are small. They are the only place a shadow volume factor could have changed a read relative to `model_mu`. They are not large enough, or clean enough, to justify a gate.")
    A("")
    card = e["card"]
    A(f"Card history does not add a parallel priced sample: of {len(card)} rows in `card_decisions.csv`, {int((card.decision=='card').sum())} are marked `card` (Maxim Shabanov UNDER, Jesper Bratt OVER, Alex Laferriere UNDER, on earlier October slates). Almost all other rows are skips or no-bet final calls. This study does not invent results or prices for those card rows.")
    A("")
    A("![Units vs volume surprise](figures/q4_units_vs_volume_surprise.png)")
    A("")
    A("## 6. Question 5 — Same-game correlation and stacking")
    A("")
    A("### Residuals in the full skater-game panel")
    A("")
    A(e["icc_tbl"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    icc_r10, icc_ora = e["icc_r10"], e["icc_ora"]
    if icc_r10 is not None:
        extra = f"After subtracting prior share x actual team SOG, that ICC falls to {icc_ora.icc_same_team_game:.3f}. " if icc_ora is not None else ""
        A(f"After subtracting last-10 SOG, residuals from teammates in the same game still move together (ICC {icc_r10.icc_same_team_game:.3f} on 2021-25). {extra}The mean residual of one team in a game is correlated with the opponent's mean residual at {icc_r10.corr_team_mean_resid_vs_opponent:.3f} — not a hard zero-sum. Track meets and grinders exist: both teams can shoot a lot, or both can shoot a little.")
        A("")
    A("Binary over/under indicators (SOG > 1.5 / 2.5 / 3.5) also cluster inside a team-game, which is what a stack of unders or overs is actually betting.")
    A("")
    A("### Majority-list pairwise correlation")
    A("")
    A(e["pairs"].to_markdown(index=False, floatfmt=".3f"))
    A("")
    A(f"On the graded list, two sides in the same game have pairwise outcome correlation **{e['rho_same_game']:.2f}**. Two sides on the **same team**: **{e['rho_same_team']:.2f}**. Two sides on the same team **in the same direction**: **{e['rho_same_dir']:.2f}**. Sides on opposite teams in the same game: **{e['rho_opp']:.2f}**.")
    A("")
    A(f"If n sides on one team, same direction, each with success probability p and pairwise correlation rho, the variance of the combined 0/1 record is `n p (1-p) [1 + (n-1) rho]`, not `n p (1-p)`. The effective sample size is `n / (1+(n-1)rho)`. For rho = {e['rho_s']} and n = 5, five same-direction teammates count as about **{e['eff_n']}** independent bets. That is why Washington's unders can go 5-0 or 5-1 together, and why a night of 'the majority list went 6-1 in one game and 0-4 in another' can happen without a new defensive metric being missing from the model.")
    A("")
    A("Implication for stacking: a parlay or a five-leg same-team under card is much more of a single bet on that team's shot total than it looks. If we ever had a real pregame volume edge, stacking would **amplify** it. Without that edge, stacking mainly amplifies variance. A shadow rule should **count exposure**, not treat every extra same-game side as a new independent unit.")
    A("")
    A("![Same-game ICC](figures/q5_same_game_icc.png)")
    A("")
    A("## 7. Nov 10, 2026 — the games that prompted the question")
    A("")
    A("Official team SOG (skater-log sums): Washington 17 at Ottawa 27; Florida 28 at Columbus 38; Minnesota 24 at Montreal 28; Colorado 28 at Toronto 31; New Jersey 21 at Winnipeg 25; Detroit 32 at St. Louis 33; Nashville 30 at Los Angeles 30. Washington-Ottawa and Minnesota-Montreal went to overtime; the others were regulation.")
    A("")
    A("### Washington Capitals at Ottawa Senators — Capitals held to 17 SOG")
    A("")
    A("This is the low-volume game. Unders on Washington players cashed together. That is pass-through, not five independent reads on five players.")
    A("")
    A("Washington sides:")
    A("")
    A(list_sides(e["wsh"]))
    A("")
    A("Ottawa sides:")
    A("")
    A(list_sides(e["ott"]))
    A("")
    A("### Florida Panthers at Columbus Blue Jackets — Columbus 38 SOG vs a mid-20s pregame average")
    A("")
    A("Columbus unders on the majority list ran into a high-volume home game. Again, the sides moved together with the team total. Pregame `team_sf_r20` did not advertise 38 shots.")
    A("")
    A("Columbus sides:")
    A("")
    A(list_sides(e["cbj"]))
    A("")
    A("Florida sides:")
    A("")
    A(list_sides(e["fla"]))
    A("")
    A("### Nashville Predators at Los Angeles Kings (final after the earlier Tester1 write-up)")
    A("")
    A("Nashville sides:")
    A("")
    A(list_sides(e["nsh"]))
    A("")
    A("Los Angeles sides:")
    A("")
    A(list_sides(e["lak"]))
    A("")
    A("Team-game majority records versus volume surprise for every graded game are in `tables/q5_majority_by_team_game.csv`.")
    A("")
    A("## 8. Caveats")
    A("")
    A("- Official SOG includes overtime. A few extra shots in OT can push a 1.5 or 2.5. We did not build a regulation-only SOG series.")
    A("- 2026 is still a short season. Early-season roster churn is real even though the league labels those games as regular season.")
    A("- The majority-list back-check is a few dozen to 154 sides in 18 games. Nested correlation means the effective N is smaller than the raw side count. Wilson intervals are on the sides as if they were independent and are therefore a bit tight.")
    A("- No pregame game-totals lines were available. A totals line could, in principle, be a better volume predictor than rolling SF/SA; that remains untested here.")
    A("- Lineup changes, goalie starts, and score effects (leading teams shooting less late) are not modeled. Stale lineups (for example the Nov 10 Columbus TOI misses Tester1 flagged) can move a player's share independently of team volume.")
    A("- `share_w_r10` is not renormalized for tonight's scratches. If a top shooter is out, teammates' expected shares should rise. That is a lineup problem, already partly covered by the lineup test, not a volume problem.")
    A("- Frozen-model RMSE on early 2026 may be slightly in-sample. The post-2026-10-10 slice is the fairer one.")
    A("- This study does not re-grade `sig_opp`. Tester1's 25-41 when `sig_opp` agreed with the side stands as a majority-list observation; it is consistent with a weak, noisy slot-SA test on a small correlated sample, not a proof that opponent shot-sharing does not exist.")
    A("")
    A("## 9. Recommendation (paper / shadow only)")
    A("")
    A("**Do not** change the frozen champion, the prereg file, `track.py`, or the seven-test majority vote. Team volume is a real common factor in player SOG, but the part we can know **before** the game is already weakly present in `team_sf_r20` and `opp_sa_r20`, and an explicit pregame share x predicted-volume rule does not reliably separate winners from losers on the sides we have already graded.")
    A("")
    A("**Do** add a paper-only shadow log, starting with the next D-window slate, with no effect on gates or cards:")
    A("")
    A("1. **Pregame team volume.** For each team: `pred_team_sog = 0.5 * team_sf_r20 + 0.5 * opp_sa_r20` (the blend is as good as the fitted OLS, simpler, and locked now). Also store the OLS prediction if we want a later comparison, but the logged rule should be the blend so it cannot be refit after seeing results.")
    A("2. **Player pass-through.** `proj_vol = share_w_r10 * pred_team_sog` for every listed skater (10+ prior games). Log `proj_vol`, the listed line, whether it agrees with the majority side, and the gap vs `model_mu`.")
    A("3. **Grade later, at recorded prices only**, the split 'volume agrees vs disagrees with the majority side,' overall and inside the -150 band, and the disagreement set vs `model_mu`. Pre-register that we will not act on this until at least 100 additional decided sides, and that we will report Wilson intervals and same-game clustering.")
    A(f"4. **Same-game exposure.** For each game, log how many majority sides are on the same team and in the same direction. When reviewing a night, report results as team-game clusters (as in section 7), not only as a flat W-L. Optionally, compute a correlated-units or effective-N figure using rho approximately {e['rho_shadow']} as a starting value from this study, to be updated only on a pre-declared schedule.")
    A("5. **Do not** restack or fade a side solely because teammates are also on the list. The shadow log is there so we can see whether a volume disagreement or a heavy same-team stack would have been useful, without spending that look on the live card.")
    A("")
    A("If, after the pre-registered sample, pregame volume agreement still does not beat disagreement by a margin that survives clustering, drop the factor. If it does, the next step would be a **challenger / shadow model** that uses an explicit share x predicted-volume term, still leaving the frozen champion untouched.")
    A("")
    A("## Files")
    A("")
    A("- `analyze.py` — this study (read-only on production data).")
    A("- `data/s2026_nov10.csv` — official Nov 10 skater logs fetched for this folder.")
    A("- `tables/` — CSV copies of every table.")
    A("- `figures/` — plots referenced above.")
    A("")
    return "\n".join(A_lines) + "\n"

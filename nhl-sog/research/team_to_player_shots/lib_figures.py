#!/usr/bin/env python3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from lib_util import FIGS, r2_mse


def make_figures(df, stab, capture, var_tbl, team_pred, team_metrics, pass_metrics, graded_m, icc_tbl, per_game):
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.grid": True, "grid.alpha": 0.3, "font.size": 10,
        "axes.titlesize": 12, "figure.dpi": 140,
    })

    s = stab[(stab.split == "train_2021_25") & (stab.role.isin(["ALL", "D", "C", "W", "F_top6", "F_3rd", "F_4th", "PP1"]))]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(s))
    ax.bar(x - 0.2, s.icc, 0.4, label="ICC of share (player)")
    ax.bar(x + 0.2, s.lag1_corr, 0.4, label="Game-to-game lag-1 correlation")
    ax.set_xticks(x); ax.set_xticklabels(s.role); ax.set_ylim(0, 1)
    ax.set_ylabel("Correlation")
    ax.set_title("How stable is a player's share of team SOG? (2021-25)")
    ax.legend(); fig.tight_layout(); fig.savefig(FIGS / "q1_share_stability.png"); plt.close()

    fig, ax = plt.subplots(figsize=(8, 4.8))
    cap = capture[capture.group.isin(["all skaters (toi>=8)", "top-1 prior shooter on team", "top-3 prior shooters on team", "F_top6"])]
    for grp, part in cap.groupby("group"):
        ax.plot(part.vol_resid_q.astype(str), part.mean_share, marker="o", label=grp)
    ax.set_ylabel("Mean share of team SOG")
    ax.set_xlabel("Team SOG minus team's own rolling 20-game average")
    ax.set_title("Do top shooters capture more of extra team volume? (2021-25)")
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(FIGS / "q1_share_vs_volume.png"); plt.close()

    v = var_tbl[var_tbl.split == "train"]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    roles = [r for r in ["ALL", "F_top6", "F_3rd", "F_4th", "D", "PP1_asof"] if r in set(v.role)]
    vv = v.set_index("role").loc[roles]
    x = np.arange(len(vv))
    ax.bar(x - 0.2, vv.mean_share_w_r10, 0.4, label="Mean prior share (constant-share benchmark)")
    ax.bar(x + 0.2, vv.elasticity_team_given_r10, 0.4, label="Elasticity: extra player SOG per extra team SOG")
    ax.errorbar(x + 0.2, vv.elasticity_team_given_r10, yerr=1.96 * vv.elasticity_se, fmt="none", color="black", capsize=3)
    ax.set_xticks(x); ax.set_xticklabels(roles)
    ax.set_ylabel("Shots per team shot")
    ax.set_title("Player SOG elasticity to team SOG vs a constant-share rule (2021-25)")
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(FIGS / "q2_elasticity_by_role.png"); plt.close()

    o = team_pred[team_pred.oos & team_pred.pred_team_sog.notna()]
    fig, ax = plt.subplots(figsize=(6.5, 6.5))
    ax.scatter(o.pred_team_sog, o.team_sog, s=12, alpha=0.35)
    lo, hi = 10, 50
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    met = r2_mse(o.team_sog, o.pred_team_sog)
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_xlabel("Pregame predicted team SOG (OLS: own SF + opp SA + home/rest)")
    ax.set_ylabel("Actual team SOG")
    ax.set_title(f"2026 out of sample: team volume is hard to predict\nR^2={met['r2']:.3f}, RMSE={met['rmse']:.2f} (SD of actual={o.team_sog.std():.2f})")
    fig.tight_layout(); fig.savefig(FIGS / "q3_team_volume_oos.png"); plt.close()

    pm = pass_metrics[pass_metrics.split == "oos_2026"].copy()
    keep = [
        "shots_r10", "shots_r30", "share_x_own_sf_r20", "share_x_pred_ols",
        "r10_plus_elastic_pregame", "ols_current_inputs", "ols_current_plus_predvol",
        "frozen_lgbm_mu", "share_x_actual_team (oracle)", "r10_plus_elastic_oracle",
    ]
    pm = pm[pm.model.isin(keep)].drop_duplicates("model")
    order = [k for k in keep if k in set(pm.model)]
    pm = pm.set_index("model").loc[order]
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = ["#4C78A8" if "oracle" not in i else "#F58518" for i in pm.index]
    ax.barh(range(len(pm)), pm.rmse, color=colors)
    ax.set_yticks(range(len(pm))); ax.set_yticklabels(pm.index)
    ax.set_xlabel("RMSE of player SOG (2026, 10+ prior games, TOI >= 8 min)")
    ax.set_title("Does predicted team volume improve player-SOG forecasts?")
    fig.tight_layout(); fig.savefig(FIGS / "q3_player_rmse_oos.png"); plt.close()

    ii = icc_tbl[icc_tbl.split == "train_2021_25"]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.barh(range(len(ii)), ii.icc_same_team_game)
    ax.set_yticks(range(len(ii))); ax.set_yticklabels(ii.residual)
    ax.set_xlabel("ICC within a team-game")
    ax.set_title("Same-game clustering of player shots (2021-25)")
    fig.tight_layout(); fig.savefig(FIGS / "q5_same_game_icc.png"); plt.close()

    if len(per_game):
        fig, ax = plt.subplots(figsize=(7, 5))
        u = per_game.dropna(subset=["vol_resid"]).copy()
        ax.scatter(u.vol_resid, u.units, s=20 + 8 * u.n_sides, alpha=0.7)
        ax.axvline(0, color="k", lw=0.8); ax.axhline(0, color="k", lw=0.8)
        ax.set_xlabel("Actual team SOG minus pregame team SF rolling 20 (volume surprise)")
        ax.set_ylabel("Majority-list units on that team")
        ax.set_title("Majority sides, by team-game: units vs volume surprise")
        fig.tight_layout(); fig.savefig(FIGS / "q4_units_vs_volume_surprise.png"); plt.close()

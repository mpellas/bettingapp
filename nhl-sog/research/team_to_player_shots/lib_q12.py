#!/usr/bin/env python3
"""Q1 share stability and Q2 elasticity / variance decomposition."""
from __future__ import annotations
import numpy as np
import pandas as pd
from lib_util import icc_oneway, ols_cluster, r2_mse


def share_stability(df):
    rows = []
    base = df[df.share.notna() & (df.toi >= 5)].copy()
    role_specs = [("all", "ALL")]
    role_specs += [("pos_group", p) for p in ("D", "C", "W")]
    role_specs += [("slot", s) for s in ("D", "F_top6", "F_3rd", "F_4th")]
    role_specs += [("pp1", 1), ("pp1", 0)]
    for split, mask in (("train_2021_25", base.train), ("oos_2026", base.oos)):
        sub = base[mask]
        for role_col, role in role_specs:
            if role_col == "all":
                part = sub
                role_name = "ALL"
            elif role_col == "pp1":
                part = sub[sub.pp1 == role]
                role_name = "PP1" if role == 1 else "not_PP1"
            else:
                part = sub[sub[role_col] == role]
                role_name = str(role)
            icc = icc_oneway(part.share, part.playerId)
            min_gp = 10 if split.startswith("train") else 6
            stats_p = part.groupby("playerId").share.agg(["mean", "std", "count"])
            stats_p = stats_p[stats_p["count"] >= min_gp]
            part2 = part.sort_values(["playerId", "date", "gameId"]).copy()
            part2["share_lag"] = part2.groupby("playerId").share.shift(1)
            lag = part2.dropna(subset=["share_lag"])
            r_lag = float(np.corrcoef(lag.share, lag.share_lag)[0, 1]) if len(lag) > 50 else np.nan
            rel = []
            for pid, g in part.groupby("playerId"):
                if len(g) < 2 * min_gp:
                    continue
                g = g.sort_values(["date", "gameId"])
                mid = len(g) // 2
                rel.append((g.share.iloc[:mid].mean(), g.share.iloc[mid:].mean()))
            r_half = float(np.corrcoef(*zip(*rel))[0, 1]) if len(rel) >= 20 else np.nan
            rows.append(dict(
                split=split, role=role_name,
                n_player_games=int(len(part)), n_players=int(part.playerId.nunique()),
                mean_share=float(part.share.mean()), sd_share=float(part.share.std()),
                icc=icc["icc"], icc_n_players=icc["k"],
                mean_within_player_sd=float(stats_p["std"].mean()) if len(stats_p) else np.nan,
                median_within_player_sd=float(stats_p["std"].median()) if len(stats_p) else np.nan,
                n_players_min_gp=int(len(stats_p)), lag1_corr=r_lag,
                first_second_half_corr=r_half, n_half=int(len(rel)), min_gp=min_gp,
            ))
    stab = pd.DataFrame(rows)

    t = base[base.train & (base.n_prior >= 10) & (base.toi >= 8) & base.team_sf_r20.notna()].copy()
    t["vol_resid"] = t.team_sog - t.team_sf_r20
    t["vol_resid_q"] = pd.qcut(t.vol_resid, 5, labels=["Q1 low vol", "Q2", "Q3", "Q4", "Q5 high vol"])
    t["prior_share_q"] = pd.qcut(t.share_w_r10.rank(method="first"), 4, labels=["Q1 low prior share", "Q2", "Q3", "Q4 high prior share"])
    t["is_top3_prior"] = t.groupby(["gameId", "teamAbbrev"]).shots_r10.rank(ascending=False, method="first") <= 3
    t["is_top1_prior"] = t.groupby(["gameId", "teamAbbrev"]).shots_r10.rank(ascending=False, method="first") <= 1

    capture_rows = []
    groups = [
        ("all skaters (toi>=8)", t.index == t.index),
        ("top-1 prior shooter on team", t.is_top1_prior),
        ("top-3 prior shooters on team", t.is_top3_prior),
        ("D", t.slot_asof == "D"),
        ("F_top6", t.slot_asof == "F_top6"),
        ("F_3rd", t.slot_asof == "F_3rd"),
        ("F_4th", t.slot_asof == "F_4th"),
        ("PP1 as-of", t.pp1_asof == 1),
    ]
    for label, mask in groups:
        part = t[mask]
        g = part.groupby("vol_resid_q", observed=True).agg(
            n=("share", "size"), mean_share=("share", "mean"),
            mean_prior_share=("share_w_r10", "mean"), mean_shots=("shots", "mean"),
            mean_team_sog=("team_sog", "mean"), mean_vol_resid=("vol_resid", "mean"),
        ).reset_index()
        g["group"] = label
        capture_rows.append(g)
    capture = pd.concat(capture_rows, ignore_index=True)

    elas_share = []
    def add_sv(label, part):
        if len(part) < 200:
            return
        fit, coefs, meta = ols_cluster(part.share, part[["share_w_r10", "vol_resid"]], part.gameId)
        row = dict(prior_share_q=label, mean_share=float(part.share.mean()),
                   mean_prior=float(part.share_w_r10.mean()), **meta)
        for _, c in coefs.iterrows():
            row[f"{c.term}_coef"] = c.coef
            row[f"{c.term}_se"] = c.se
            row[f"{c.term}_p"] = c.p
        elas_share.append(row)

    for q, part in t.groupby("prior_share_q", observed=True):
        add_sv(str(q), part)
    add_sv("ALL", t)
    for s in ("D", "F_top6", "F_3rd", "F_4th"):
        add_sv(s, t[t.slot_asof == s])
    return stab, capture, pd.DataFrame(elas_share), t


def elasticity_and_variance(df):
    t = df[df.train & (df.n_prior >= 10) & (df.toi >= 8) & df.shots_r10.notna() & df.team_sog.notna()].copy()
    results, coef_rows = [], []

    def ev(part, label, split="train"):
        if len(part) < 200:
            return
        y = part.shots
        rows = dict(split=split, role=label, n=len(part), mean_sog=float(y.mean()), var_sog=float(y.var()))
        for name, pred in (
            ("player_r10", part.shots_r10),
            ("player_r30", part.shots_r30),
            ("player_car", part.shots_car),
            ("share_w_r10_x_actual_team", part.share_w_r10 * part.team_sog),
            ("share_w_r10_x_team_sf_r20", part.share_w_r10 * part.team_sf_r20),
        ):
            met = r2_mse(y, pred)
            rows[f"r2_{name}"] = met["r2"]
            rows[f"rmse_{name}"] = met["rmse"]
        fit1, c1, m1 = ols_cluster(y, part[["shots_r10"]], part.gameId)
        fit2, c2, m2 = ols_cluster(y, part[["team_sog"]], part.gameId)
        fit3, c3, m3 = ols_cluster(y, part[["shots_r10", "team_sog"]], part.gameId)
        part = part.copy()
        part["vol_resid"] = part.team_sog - part.team_sf_r20
        ok = part["team_sf_r20"].notna()
        if ok.sum() > 200:
            fit4, c4, m4 = ols_cluster(part.loc[ok, "shots"], part.loc[ok, ["shots_r10", "vol_resid"]], part.loc[ok, "gameId"])
        else:
            c4, m4 = None, {}
        c3i = c3.set_index("term")
        rows.update(
            r2_ols_r10=m1["r2"], r2_ols_team=m2["r2"], r2_ols_both=m3["r2"],
            r2_inc_team_given_r10=m3["r2"] - m1["r2"],
            r2_inc_r10_given_team=m3["r2"] - m2["r2"],
            elasticity_team_given_r10=float(c3i.loc["team_sog", "coef"]),
            elasticity_se=float(c3i.loc["team_sog", "se"]),
            elasticity_p=float(c3i.loc["team_sog", "p"]),
            elasticity_ci_lo=float(c3i.loc["team_sog", "ci_lo"]),
            elasticity_ci_hi=float(c3i.loc["team_sog", "ci_hi"]),
            mean_share=float(part.share.mean()),
            mean_share_w_r10=float(part.share_w_r10.mean()),
        )
        if c4 is not None:
            rows["elas_vol_surprise"] = float(c4.set_index("term").loc["vol_resid", "coef"])
            rows["elas_vol_surprise_se"] = float(c4.set_index("term").loc["vol_resid", "se"])
            rows["r2_r10_plus_vol_surprise"] = m4["r2"]
        part["s_dm"] = part.shots - part.groupby("playerId").shots.transform("mean")
        part["t_dm"] = part.team_sog - part.groupby("playerId").team_sog.transform("mean")
        fitw, cw, mw = ols_cluster(part.s_dm, part[["t_dm"]], part.playerId, add_const=False)
        rows["elas_within_player"] = float(cw.set_index("term").loc["t_dm", "coef"])
        rows["elas_within_player_se"] = float(cw.set_index("term").loc["t_dm", "se"])
        rows["r2_within_player"] = mw["r2"]
        results.append(rows)
        tmp = c3.copy()
        tmp["role"] = label
        tmp["split"] = split
        tmp["model"] = "shots ~ r10 + team_sog"
        coef_rows.append(tmp)

    ev(t, "ALL")
    for s in ("D", "F_top6", "F_3rd", "F_4th"):
        ev(t[t.slot_asof == s], s)
    for s in ("D", "C", "W"):
        ev(t[t.pos_group == s], f"pos_{s}")
    ev(t[t.pp1_asof == 1], "PP1_asof")
    ev(t[t.pp1_asof == 0], "not_PP1_asof")
    o = df[df.oos & (df.n_prior >= 10) & (df.toi >= 8) & df.shots_r10.notna() & df.team_sog.notna()].copy()
    ev(o, "ALL", split="oos_2026")
    for s in ("D", "F_top6", "F_3rd", "F_4th"):
        ev(o[o.slot_asof == s], s, split="oos_2026")

    var_tbl = pd.DataFrame(results)
    coef_tbl = pd.concat(coef_rows, ignore_index=True)
    elas = (
        var_tbl[var_tbl.split == "train"]
        .set_index("role")[["elasticity_team_given_r10", "elas_vol_surprise", "mean_share_w_r10"]]
        .to_dict("index")
    )
    return var_tbl, coef_tbl, elas

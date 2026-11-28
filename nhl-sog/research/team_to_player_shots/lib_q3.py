#!/usr/bin/env python3
"""Q3: pregame team-volume prediction and pass-through to player SOG."""
from __future__ import annotations
import numpy as np
import pandas as pd
from lib_util import ols_cluster, r2_mse, brier_logloss, nb_p_over


def fit_team_volume_model(team_df, train_mask):
    t = team_df.copy()
    use = t[train_mask].dropna(subset=["team_sog", "team_sf_r20", "opp_sa_r20", "home"]).copy()
    use["team_rest"] = use["team_rest"].fillna(use["team_rest"].median())
    use["team_b2b"] = use["team_b2b"].fillna(0)
    use["team_sf_r5"] = use["team_sf_r5"].fillna(use["team_sf_r20"])
    use["opp_sa_r5"] = use["opp_sa_r5"].fillna(use["opp_sa_r20"])
    y = use["team_sog"]
    specs = {
        "own_r20": ["team_sf_r20"],
        "opp_sa_r20": ["opp_sa_r20"],
        "ols_core": ["team_sf_r20", "opp_sa_r20", "home", "team_rest", "team_b2b"],
        "ols_plus_recent": ["team_sf_r20", "opp_sa_r20", "home", "team_rest", "team_b2b", "team_sf_r5", "opp_sa_r5"],
    }
    models = {"blend_avg": dict(kind="blend", w_own=0.5, w_opp=0.5)}
    for name, xs in specs.items():
        X = use[xs].astype(float)
        fit, coefs, meta = ols_cluster(y, X, use["teamAbbrev"])
        models[name] = dict(kind="ols", xs=xs, coefs=coefs, meta=meta, params=fit.params.to_dict())
    return models


def apply_team_pred(t, models, name):
    m = models[name]
    if m["kind"] == "blend":
        return m["w_own"] * t["team_sf_r20"] + m["w_opp"] * t["opp_sa_r20"]
    params = m["params"]
    pred = np.full(len(t), params.get("const", 0.0), dtype=float)
    for x in m["xs"]:
        fill = t["team_sf_r20"] if ("sf" in x or "sa" in x) else 0
        pred = pred + params[x] * t[x].astype(float).fillna(fill).values
    return pred


def team_volume_predict(df, team):
    t = (
        df.drop_duplicates(["gameId", "teamAbbrev"])[
            ["gameId", "teamAbbrev", "opponentTeamAbbrev", "date", "season", "home",
             "team_sog", "opp_sog", "team_sf_r5", "team_sf_r10", "team_sf_r20",
             "opp_sa_r5", "opp_sa_r10", "opp_sa_r20", "team_rest", "team_b2b",
             "team_game_n", "lg_sf_expanding", "lg_sf_r14d", "train", "oos"]
        ].copy()
    )
    t["lg_sf"] = t["lg_sf_expanding"]
    train_m = t.train & t.team_sf_r20.notna() & t.opp_sa_r20.notna()
    models = fit_team_volume_model(t, train_m)
    t_app = t.copy()
    t_app["team_rest"] = t["team_rest"].fillna(3)
    t_app["team_b2b"] = t["team_b2b"].fillna(0)
    t_app["team_sf_r5"] = t["team_sf_r5"].fillna(t["team_sf_r20"])
    t_app["opp_sa_r5"] = t["opp_sa_r5"].fillna(t["opp_sa_r20"])
    pred_metrics = []
    for name in models:
        pred = apply_team_pred(t_app, models, name)
        t[f"pred_{name}"] = pred
        for split, mask in (("train_2021_25", t.train), ("oos_2026", t.oos)):
            part = t[mask & t.team_sf_r20.notna() & t.opp_sa_r20.notna()]
            met = r2_mse(part.team_sog, part[f"pred_{name}"])
            met.update(split=split, model=name, sd_actual=float(part.team_sog.std()), mean_actual=float(part.team_sog.mean()))
            pred_metrics.append(met)
    for split, mask in (("train_2021_25", t.train), ("oos_2026", t.oos)):
        part = t[mask & t.team_sf_r20.notna()]
        mu = t.loc[t.train & t.team_sf_r20.notna(), "team_sog"].mean()
        met = r2_mse(part.team_sog, np.full(len(part), mu))
        met.update(split=split, model="league_mean", sd_actual=float(part.team_sog.std()), mean_actual=float(part.team_sog.mean()))
        pred_metrics.append(met)
    metrics = pd.DataFrame(pred_metrics)
    t["pred_team_sog"] = t["pred_ols_core"]
    t["pred_team_blend"] = t["pred_blend_avg"]
    coefs = []
    for name in ("ols_core", "ols_plus_recent", "own_r20", "opp_sa_r20"):
        if models[name]["kind"] == "ols":
            c = models[name]["coefs"].copy()
            c["model"] = name
            c["r2_train"] = models[name]["meta"]["r2"]
            c["n_train"] = models[name]["meta"]["n"]
            coefs.append(c)
    return t, models, metrics, pd.concat(coefs, ignore_index=True)


def pass_through(df, team_pred, elas, k_nb):
    df = df.merge(
        team_pred[["gameId", "teamAbbrev", "pred_team_sog", "pred_team_blend", "pred_ols_plus_recent"]],
        on=["gameId", "teamAbbrev"], how="left",
    )

    def beta_for(row, key="elas_vol_surprise"):
        d = elas.get(row.slot_asof) or elas.get("ALL") or {}
        v = d.get(key)
        if v is None or (isinstance(v, float) and np.isnan(v)):
            v = (elas.get("ALL") or {}).get(key, 0.06)
        return v

    df["beta_role"] = [beta_for(r) for r in df.itertuples(index=False)]
    df["pred_const_share_own"] = df.share_w_r10 * df.team_sf_r20
    df["pred_const_share_blend"] = df.share_w_r10 * df.pred_team_blend
    df["pred_const_share_ols"] = df.share_w_r10 * df.pred_team_sog
    df["pred_const_share_oracle"] = df.share_w_r10 * df.team_sog
    df["pred_elastic_pregame"] = df.shots_r10 + df.beta_role * (df.pred_team_sog - df.team_sf_r20)
    df["pred_elastic_blend"] = df.shots_r10 + df.beta_role * (df.pred_team_blend - df.team_sf_r20)
    df["pred_elastic_oracle"] = df.shots_r10 + df.beta_role * (df.team_sog - df.team_sf_r20)

    tr = df[df.train & (df.n_prior >= 10) & (df.toi >= 8)].dropna(
        subset=["shots", "shots_r10", "team_sf_r20", "opp_sa_r20", "home", "is_D", "pred_team_sog"]
    )
    Xc = tr[["shots_r10", "shots_r30", "shots_car", "team_sf_r20", "opp_sa_r20", "home", "is_D", "toi_r10", "pptoi_r5"]]
    fit_c, coef_c, meta_c = ols_cluster(tr.shots, Xc, tr.gameId)
    Xv = tr[["shots_r10", "shots_r30", "shots_car", "team_sf_r20", "opp_sa_r20", "home", "is_D", "toi_r10", "pptoi_r5", "pred_team_sog"]]
    fit_v, coef_v, meta_v = ols_cluster(tr.shots, Xv, tr.gameId)
    Xs = tr[["shots_r10", "pred_const_share_ols"]]
    fit_s, coef_s, meta_s = ols_cluster(tr.shots, Xs, tr.gameId)

    def predict_ols(part, params, cols):
        pred = np.full(len(part), params.get("const", 0.0))
        for c in cols:
            pred = pred + params[c] * part[c].astype(float).values
        return pred

    df["pred_ols_current_inputs"] = np.nan
    df["pred_ols_current_plus_predvol"] = np.nan
    cols_ok = ["shots_r10", "shots_r30", "shots_car", "team_sf_r20", "opp_sa_r20", "home", "is_D", "toi_r10", "pptoi_r5", "pred_team_sog"]
    ok = df[cols_ok].notna().all(axis=1)
    df.loc[ok, "pred_ols_current_inputs"] = predict_ols(df.loc[ok], fit_c.params.to_dict(), list(Xc.columns))
    df.loc[ok, "pred_ols_current_plus_predvol"] = predict_ols(df.loc[ok], fit_v.params.to_dict(), list(Xv.columns))

    models_pred = {
        "shots_r10": "shots_r10",
        "shots_r30": "shots_r30",
        "shots_car": "shots_car",
        "share_x_own_sf_r20": "pred_const_share_own",
        "share_x_pred_blend": "pred_const_share_blend",
        "share_x_pred_ols": "pred_const_share_ols",
        "share_x_actual_team (oracle)": "pred_const_share_oracle",
        "r10_plus_elastic_pregame": "pred_elastic_pregame",
        "r10_plus_elastic_oracle": "pred_elastic_oracle",
        "ols_current_inputs": "pred_ols_current_inputs",
        "ols_current_plus_predvol": "pred_ols_current_plus_predvol",
        "frozen_lgbm_mu": "frozen_mu",
    }
    rows = []
    for split, mask0, extra in (
        ("train_2021_25", df.train & (df.n_prior >= 10) & (df.toi >= 8), None),
        ("oos_2026", df.oos & (df.n_prior >= 10) & (df.toi >= 8), None),
        ("oos_2026_after_model_train", df.oos & (df.n_prior >= 10) & (df.toi >= 8) & (df.gameDate > "2026-10-10"), "frozen cutoff"),
    ):
        part0 = df[mask0]
        for mname, col in models_pred.items():
            part = part0[part0[col].notna()]
            if len(part) < 50:
                continue
            met = r2_mse(part.shots, part[col])
            met.update(split=split, model=mname, note=extra or "")
            for line in (1.5, 2.5, 3.5):
                p = nb_p_over(part[col].values, k_nb, line)
                y = (part.shots > line).astype(int).values
                b = brier_logloss(y, p)
                met[f"brier_{line}"] = b["brier"]
                met[f"logloss_{line}"] = b["logloss"]
                met[f"pred_rate_{line}"] = b["pred"]
                met[f"actual_rate_{line}"] = b["actual"]
            rows.append(met)
    metrics = pd.DataFrame(rows)
    lin_coefs = []
    for name, coefs, meta in (
        ("ols_current_inputs", coef_c, meta_c),
        ("ols_current_plus_predvol", coef_v, meta_v),
        ("ols_r10_plus_sharepred", coef_s, meta_s),
    ):
        c = coefs.copy()
        c["model"] = name
        c["r2_train"] = meta["r2"]
        lin_coefs.append(c)
    return df, metrics, pd.concat(lin_coefs, ignore_index=True)

#!/usr/bin/env python3
"""Load skater-game panel and strictly as-of features."""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
import lightgbm as lgb
from lib_util import NHL, DATA, SEASON_OOS


def load_panel():
    frames = [pd.read_pickle(NHL / "data" / f"s{s}.pkl") for s in range(2021, 2027)]
    frames.append(pd.read_pickle(DATA / "s2026_nov10.pkl"))
    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates(["playerId", "gameId"])
    df = df[df.timeOnIcePerGame.fillna(0) > 0].copy()
    df["toi"] = df.timeOnIcePerGame / 60.0
    df["pptoi"] = df.ppTimeOnIce.fillna(0) / 60.0
    df["shtoi"] = df.shTimeOnIce.fillna(0) / 60.0
    df["att"] = df.totalShotAttempts.fillna(0).astype(float)
    df["date"] = pd.to_datetime(df.gameDate)
    df["home"] = (df.homeRoad == "H").astype(int)
    df["is_D"] = (df.positionCode == "D").astype(int)
    df["is_F"] = (df.positionCode != "D").astype(int)
    df["wing"] = df.positionCode.isin(["L", "R"]).astype(int)
    df["center"] = (df.positionCode == "C").astype(int)
    df = df.sort_values(["date", "gameId", "playerId"]).reset_index(drop=True)
    team = (
        df.groupby(["gameId", "teamAbbrev"], as_index=False)
        .agg(
            team_sog=("shots", "sum"),
            team_att=("att", "sum"),
            team_skaters=("playerId", "nunique"),
            date=("date", "first"),
            gameDate=("gameDate", "first"),
            season=("season", "first"),
            home=("home", "first"),
            opponentTeamAbbrev=("opponentTeamAbbrev", "first"),
        )
    )
    opp = team.rename(
        columns={
            "teamAbbrev": "opponentTeamAbbrev",
            "opponentTeamAbbrev": "teamAbbrev",
            "team_sog": "opp_sog",
            "team_att": "opp_att",
            "team_skaters": "opp_skaters",
            "home": "opp_home",
        }
    )[["gameId", "teamAbbrev", "opp_sog", "opp_att"]]
    team = team.merge(opp, on=["gameId", "teamAbbrev"], how="left")
    team["combined_sog"] = team.team_sog + team.opp_sog
    df = df.merge(
        team[["gameId", "teamAbbrev", "team_sog", "opp_sog", "team_att", "opp_att", "combined_sog", "team_skaters"]],
        on=["gameId", "teamAbbrev"],
        how="left",
    )
    df["share"] = np.where(df.team_sog > 0, df.shots / df.team_sog, np.nan)
    df["att_share"] = np.where(df.team_att > 0, df.att / df.team_att, np.nan)
    frk = np.full(len(df), np.nan)
    fmask = df.is_F == 1
    frk[fmask] = df.loc[fmask].groupby(["gameId", "teamAbbrev"]).toi.rank(ascending=False, method="first")
    df["frk"] = frk
    df["pprk"] = df.groupby(["gameId", "teamAbbrev"]).pptoi.rank(ascending=False, method="first")
    df["slot"] = np.where(df.is_D == 1, "D", np.where(df.frk <= 6, "F_top6", np.where(df.frk <= 9, "F_3rd", "F_4th")))
    df["pp1"] = ((df.pprk <= 5) & (df.pptoi > 0.5)).astype(int)
    df["pos_group"] = np.where(df.positionCode == "D", "D", np.where(df.positionCode == "C", "C", "W"))
    return df, team


def add_asof_features(df, team):
    df = df.sort_values(["playerId", "date", "gameId"]).reset_index(drop=True)
    g = df.groupby("playerId", sort=False)

    def roll_mean(col, w, minp=1):
        return g[col].transform(lambda s, ww=w, mm=minp: s.shift(1).rolling(ww, min_periods=mm).mean())

    for w in (5, 10, 20, 30):
        for c in ("shots", "toi", "pptoi", "att", "share", "team_sog"):
            df[f"{c}_r{w}"] = roll_mean(c, w)
        df[f"sog60_r{w}"] = df[f"shots_r{w}"] / df[f"toi_r{w}"] * 60
    df["shots_car"] = g["shots"].transform(lambda s: s.shift(1).expanding().mean())
    df["share_car"] = g["share"].transform(lambda s: s.shift(1).expanding().mean())
    df["n_prior"] = g.cumcount()
    df["player_rest"] = (df.date - g["date"].shift(1)).dt.days.clip(upper=10)
    df["player_b2b"] = (df.player_rest == 1).astype(int)
    df["share_w_r10"] = np.where(df.team_sog_r10 > 0, df.shots_r10 / df.team_sog_r10, np.nan)
    df["share_w_r30"] = np.where(df.team_sog_r30 > 0, df.shots_r30 / df.team_sog_r30, np.nan)
    df["frk_r10"] = roll_mean("frk", 10)
    df["pp1_r10"] = roll_mean("pp1", 10)
    df["slot_asof"] = np.where(
        df.is_D == 1,
        "D",
        np.where(df.frk_r10 <= 6.5, "F_top6", np.where(df.frk_r10 <= 9.5, "F_3rd", "F_4th")),
    )
    df["pp1_asof"] = (df.pp1_r10 >= 0.6).astype(int)

    tg = team.sort_values(["teamAbbrev", "date", "gameId"]).copy()
    tg["team_game_n"] = tg.groupby("teamAbbrev").cumcount()
    prev_date = tg.groupby("teamAbbrev")["date"].shift(1)
    tg["team_rest"] = (tg.date - prev_date).dt.days.clip(upper=10)
    tg["team_b2b"] = (tg.team_rest == 1).astype(int)
    for w, minp in ((5, 2), (10, 3), (20, 3)):
        tg[f"team_sf_r{w}"] = tg.groupby("teamAbbrev")["team_sog"].transform(
            lambda s, ww=w, mm=minp: s.shift(1).rolling(ww, min_periods=mm).mean()
        )
        tg[f"team_sa_r{w}"] = tg.groupby("teamAbbrev")["opp_sog"].transform(
            lambda s, ww=w, mm=minp: s.shift(1).rolling(ww, min_periods=mm).mean()
        )
    opp_hist = tg[["gameId", "teamAbbrev", "team_sa_r5", "team_sa_r10", "team_sa_r20",
                   "team_sf_r5", "team_sf_r10", "team_sf_r20"]].copy()
    opp_sa = opp_hist.rename(
        columns={
            "teamAbbrev": "opponentTeamAbbrev",
            "team_sa_r5": "opp_sa_r5",
            "team_sa_r10": "opp_sa_r10",
            "team_sa_r20": "opp_sa_r20",
            "team_sf_r5": "opp_sf_r5",
            "team_sf_r10": "opp_sf_r10",
            "team_sf_r20": "opp_sf_r20",
        }
    )
    own = tg[["gameId", "teamAbbrev", "team_sf_r5", "team_sf_r10", "team_sf_r20",
              "team_sa_r5", "team_sa_r10", "team_sa_r20", "team_rest", "team_b2b", "team_game_n"]]
    df = df.merge(own, on=["gameId", "teamAbbrev"], how="left")
    df = df.merge(opp_sa, on=["gameId", "opponentTeamAbbrev"], how="left")

    daily = team.groupby("date", as_index=False).team_sog.mean().sort_values("date")
    daily["lg_sf_expanding"] = daily.team_sog.shift(1).expanding(min_periods=5).mean()
    daily["lg_sf_r14d"] = daily.team_sog.shift(1).rolling(14, min_periods=3).mean()
    df = df.merge(daily[["date", "lg_sf_expanding", "lg_sf_r14d"]], on="date", how="left")
    df["team_sog_resid_expost"] = df.team_sog - df.team_sf_r20
    df["oos"] = df.season == SEASON_OOS
    df["train"] = df.season < SEASON_OOS
    return df, tg


def add_frozen_mu(df):
    meta = json.loads((NHL / "models" / "model_c3ab760178.json").read_text())
    feats = meta["features"]
    colmap = {
        "home": "home",
        "D": "is_D",
        "shots_r5": "shots_r5",
        "toi_r5": "toi_r5",
        "pptoi_r5": "pptoi_r5",
        "att_r5": "att_r5",
        "sog60_r5": "sog60_r5",
        "shots_r10": "shots_r10",
        "toi_r10": "toi_r10",
        "pptoi_r10": "pptoi_r10",
        "att_r10": "att_r10",
        "sog60_r10": "sog60_r10",
        "shots_r30": "shots_r30",
        "toi_r30": "toi_r30",
        "pptoi_r30": "pptoi_r30",
        "att_r30": "att_r30",
        "sog60_r30": "sog60_r30",
        "shots_car": "shots_car",
        "n_prior": "n_prior",
        "rest": "player_rest",
        "b2b": "player_b2b",
        "opp_sa_r20": "opp_sa_r20",
        "team_sf_r20": "team_sf_r20",
    }
    Xm = pd.DataFrame(index=df.index)
    for f in feats:
        if f.startswith("att60_"):
            w = f.split("_")[-1]  # r5 / r10 / r30
            src_att = f"att_{w}"
            src_toi = f"toi_{w}"
            Xm[f] = df[src_att] / df[src_toi] * 60
        else:
            Xm[f] = df[colmap[f]]
    ok = (df.n_prior >= 5) & Xm.notna().all(axis=1)
    mu = np.full(len(df), np.nan)
    booster = lgb.Booster(model_file=str(NHL / "models" / "model_c3ab760178.txt"))
    if ok.any():
        mu[ok.values] = booster.predict(Xm.loc[ok, feats])
    df["frozen_mu"] = mu
    df["frozen_k"] = meta["k"]
    df["model_trained_through"] = meta.get("trained_through")
    return df, meta


def estimate_k(df):
    from scipy import stats
    from scipy.optimize import minimize_scalar
    tr = df[df.train & (df.n_prior >= 10) & df.shots_r10.notna()]
    y = tr.shots.values.astype(float)
    mu = tr.shots_r10.clip(lower=0.05).values.astype(float)

    def nll(k):
        k = float(k)
        if k <= 0.2:
            return 1e9
        p = k / (k + mu)
        return -stats.nbinom.logpmf(y, k, p).mean()

    res = minimize_scalar(nll, bounds=(0.5, 200), method="bounded")
    return float(res.x)

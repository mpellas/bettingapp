#!/usr/bin/env python3
"""Q4 majority-list back-check and Q5 same-game correlation."""
from __future__ import annotations
import numpy as np
import pandas as pd
from lib_util import NHL, wilson, icc_oneway


def load_graded_and_gates():
    g = pd.read_csv(NHL / "majority" / "graded_sides.csv")
    gates = []
    for f in sorted((NHL / "picks").glob("*_GATE.csv")):
        t = pd.read_csv(f)
        t["gate_file"] = f.name
        gates.append(t)
    G = pd.concat(gates, ignore_index=True)
    sheets = []
    for f in sorted((NHL / "sheets").glob("*_picks.xlsx")):
        try:
            t = pd.read_excel(f, sheet_name="Picks")
        except Exception:
            continue
        t["sheet_file"] = f.name
        sheets.append(t)
    S = pd.concat(sheets, ignore_index=True) if sheets else pd.DataFrame()
    return g, G, S


def side_edge(pred, side, line):
    side_u = pd.Series(side).astype(str).str.upper().values
    return np.where(side_u == "OVER", pred - line, line - pred)


def backcheck(graded, gates, sheets, df):
    g = graded.copy()
    g["gameId"] = g.gameId.astype(int)
    g["nhl_id"] = g.nhl_id.astype(int)
    cols = [
        "playerId", "gameId", "skaterFullName", "teamAbbrev", "opponentTeamAbbrev", "homeRoad",
        "shots", "team_sog", "opp_sog", "share", "share_w_r10", "shots_r10", "shots_r30", "shots_car",
        "team_sf_r20", "opp_sa_r20", "pred_team_sog", "pred_team_blend",
        "pred_const_share_ols", "pred_const_share_blend", "pred_const_share_own",
        "pred_const_share_oracle", "pred_elastic_pregame", "pred_elastic_oracle",
        "pred_ols_current_inputs", "frozen_mu", "slot_asof", "pos_group", "toi", "n_prior",
        "season", "gameDate",
    ]
    key = df[cols].copy()
    m = g.merge(key, left_on=["nhl_id", "gameId"], right_on=["playerId", "gameId"], how="left")
    gates = gates.copy()
    gates["gameId"] = pd.to_numeric(gates.gameId, errors="coerce")
    gates["nhl_id"] = pd.to_numeric(gates.nhl_id, errors="coerce")
    mu_rows = []
    for _, r in m.iterrows():
        sub = gates[(gates.nhl_id == r.nhl_id) & (gates.gameId == r.gameId) & np.isclose(gates.line.astype(float), float(r.line))]
        mu, opp_slot = np.nan, np.nan
        if len(sub):
            hit = sub[sub.gate_file.str.contains(str(r.list_id), regex=False)]
            use = hit if len(hit) else sub
            if "mu" in use and pd.notna(use.mu.iloc[0]):
                mu = float(use.mu.iloc[0])
            if "opp_slot_ratio" in use and pd.notna(use.opp_slot_ratio.iloc[0]):
                opp_slot = float(use.opp_slot_ratio.iloc[0])
        mu_rows.append((mu, opp_slot))
    m["model_mu"] = [a for a, b in mu_rows]
    m["opp_slot_ratio"] = [b for a, b in mu_rows]
    if len(sheets):
        S = sheets.copy()
        S["side_u"] = S.side.astype(str).str.upper()
        sigs = []
        for _, r in m.iterrows():
            sub = S[(S.player == r.player) & (S.side_u == str(r.side).upper()) & np.isclose(S.line.astype(float), float(r.line))]
            if "game" in S and pd.notna(r.game):
                sub2 = sub[sub.game == r.game] if len(sub) else sub
                sub = sub2 if len(sub2) else sub
            if len(sub):
                row = sub.iloc[0]
                sigs.append(dict(sig_opp=row.get("sig_opp"), model_mu_sheet=row.get("model_mu"), recent_mu=row.get("recent_mu")))
            else:
                sigs.append(dict(sig_opp=np.nan, model_mu_sheet=np.nan, recent_mu=np.nan))
        m = pd.concat([m.reset_index(drop=True), pd.DataFrame(sigs)], axis=1)
    else:
        m["sig_opp"] = np.nan

    m["mu_scaled_predvol"] = np.where(
        (m.team_sf_r20 > 0) & m.model_mu.notna() & m.pred_team_sog.notna(),
        m.model_mu * (m.pred_team_sog / m.team_sf_r20), np.nan,
    )
    m["mu_scaled_oracle"] = np.where(
        (m.team_sf_r20 > 0) & m.model_mu.notna(),
        m.model_mu * (m.team_sog / m.team_sf_r20), np.nan,
    )

    proj_cols = {
        "model_mu": "model_mu",
        "shots_r10": "shots_r10",
        "share_x_pred_ols": "pred_const_share_ols",
        "share_x_pred_blend": "pred_const_share_blend",
        "elastic_pregame": "pred_elastic_pregame",
        "ols_current_inputs": "pred_ols_current_inputs",
        "frozen_mu": "frozen_mu",
        "mu_scaled_predvol": "mu_scaled_predvol",
        "share_x_actual_team (oracle)": "pred_const_share_oracle",
        "elastic_oracle": "pred_elastic_oracle",
        "mu_scaled_oracle": "mu_scaled_oracle",
        "actual_team_resid_oracle": None,
    }
    recs = []
    m = m[m.game_finished & m.result.isin(["W", "L"])].copy()
    m["result_W"] = (m.result == "W").astype(int)

    def summarize(part, pname, **kw):
        w = int((part.result == "W").sum())
        l = int((part.result == "L").sum())
        p, lo, hi = wilson(w, w + l)
        recs.append(dict(
            projector=pname, w=w, l=l, n=w + l, hit=p, hit_lo=lo, hit_hi=hi,
            units=float(part.units.sum()), mean_edge=float(part.edge.mean()) if "edge" in part else np.nan,
            small=int((w + l) < 30), **kw,
        ))

    for pname, col in proj_cols.items():
        if col is None:
            edge = np.where(m.side.str.upper().values == "OVER", m.team_sog - m.team_sf_r20, m.team_sf_r20 - m.team_sog)
        else:
            edge = side_edge(m[col].astype(float).values, m.side, m.line.astype(float).values)
        tmp = m.copy()
        tmp["edge"] = edge
        tmp = tmp[np.isfinite(tmp.edge)]
        if len(tmp) == 0:
            continue
        tmp["agree"] = np.where(tmp.edge > 0, "agrees", np.where(tmp.edge < 0, "disagrees", "neutral"))
        tmp["agree_band"] = np.where(tmp.edge >= 0.15, "agrees", np.where(tmp.edge <= -0.15, "disagrees", "neutral"))
        summarize(tmp, pname, bucket="all", line="all", in_band="all", agree_def="raw")
        for agr, part in tmp.groupby("agree"):
            summarize(part, pname, bucket=agr, line="all", in_band="all", agree_def="raw")
        for agr, part in tmp.groupby("agree_band"):
            summarize(part, pname, bucket=agr, line="all", in_band="all", agree_def="|edge|>=0.15")
        for line, part in tmp.groupby("line"):
            summarize(part, pname, bucket="all", line=str(line), in_band="all", agree_def="raw")
            for agr, p2 in part.groupby("agree"):
                summarize(p2, pname, bucket=agr, line=str(line), in_band="all", agree_def="raw")
        for ib, part in tmp.groupby("in_band"):
            ibs = "inside" if ib else "outside"
            summarize(part, pname, bucket="all", line="all", in_band=ibs, agree_def="raw")
            for agr, p2 in part.groupby("agree"):
                summarize(p2, pname, bucket=agr, line="all", in_band=ibs, agree_def="raw")
        m[f"edge_{pname}"] = edge

    rec = pd.DataFrame(recs)
    both = m[m.model_mu.notna() & m.pred_const_share_ols.notna()].copy()
    both["edge_mu"] = side_edge(both.model_mu, both.side, both.line)
    both["edge_vol"] = side_edge(both.pred_const_share_ols, both.side, both.line)
    both["mu_agree"] = both.edge_mu > 0
    both["vol_agree"] = both.edge_vol > 0
    conflict_rows = []
    for label, part in (
        ("both agree with side", both[both.mu_agree & both.vol_agree]),
        ("both disagree with side", both[~both.mu_agree & ~both.vol_agree]),
        ("volume agrees, model disagrees", both[both.vol_agree & ~both.mu_agree]),
        ("model agrees, volume disagrees", both[both.mu_agree & ~both.vol_agree]),
    ):
        w = int((part.result == "W").sum())
        l = int((part.result == "L").sum())
        p, lo, hi = wilson(w, w + l) if (w + l) else (np.nan, np.nan, np.nan)
        conflict_rows.append(dict(set=label, w=w, l=l, n=w + l, hit=p, hit_lo=lo, hit_hi=hi,
                                  units=float(part.units.sum()) if len(part) else 0, small=int((w + l) < 30)))
    return m, rec, pd.DataFrame(conflict_rows)


def same_game_corr(df, graded_m):
    t = df[(df.n_prior >= 10) & (df.toi >= 8) & df.shots_r10.notna()].copy()
    t["e_r10"] = t.shots - t.shots_r10
    t["e_share_oracle"] = t.shots - t.share_w_r10 * t.team_sog
    rows = []
    for split, mask in (("train_2021_25", t.train), ("oos_2026", t.oos)):
        part = t[mask]
        for resid_name, col in (("after shots_r10", "e_r10"), ("after share x actual team (oracle)", "e_share_oracle")):
            icc_team = icc_oneway(part[col], part.gameId.astype(str) + "_" + part.teamAbbrev)
            icc_game = icc_oneway(part[col], part.gameId)
            tm = part.groupby(["gameId", "teamAbbrev", "opponentTeamAbbrev"], as_index=False)[col].mean()
            a = tm.rename(columns={col: "e_own", "teamAbbrev": "t1", "opponentTeamAbbrev": "t2"})
            b = tm.rename(columns={col: "e_opp", "teamAbbrev": "t2", "opponentTeamAbbrev": "t1"})
            j = a.merge(b[["gameId", "t1", "t2", "e_opp"]], on=["gameId", "t1", "t2"])
            j = j[j.t1 < j.t2]
            r_opp = float(np.corrcoef(j.e_own, j.e_opp)[0, 1]) if len(j) > 20 else np.nan
            rows.append(dict(
                split=split, residual=resid_name,
                icc_same_team_game=icc_team["icc"], icc_same_game_both_teams=icc_game["icc"],
                n_player_games=icc_team["N"], n_team_games=icc_team["k"],
                corr_team_mean_resid_vs_opponent=r_opp, n_games_for_opp_corr=int(len(j)),
                var_resid=float(part[col].var()),
            ))
        for line in (1.5, 2.5, 3.5):
            y = (part.shots > line).astype(float)
            icc_t = icc_oneway(y, part.gameId.astype(str) + "_" + part.teamAbbrev)
            rows.append(dict(
                split=split, residual=f"I(SOG > {line}) raw",
                icc_same_team_game=icc_t["icc"],
                icc_same_game_both_teams=icc_oneway(y, part.gameId)["icc"],
                n_player_games=icc_t["N"], n_team_games=icc_t["k"],
                corr_team_mean_resid_vs_opponent=np.nan, n_games_for_opp_corr=np.nan,
                var_resid=float(y.var()), hit_rate=float(y.mean()),
            ))
    icc_tbl = pd.DataFrame(rows)

    g = graded_m.copy()
    g["win"] = (g.result == "W").astype(float)
    pair_rows = []

    def pair_corr(frame, label):
        xs, ys = [], []
        for _, grp in frame.groupby("group"):
            w = grp.win.values
            if len(w) < 2:
                continue
            for i in range(len(w)):
                for j in range(i + 1, len(w)):
                    xs.append(w[i]); ys.append(w[j])
        if len(xs) < 10:
            return dict(label=label, n_pairs=len(xs), n_groups=frame.groupby("group").ngroups, corr=np.nan, agree_rate=np.nan)
        xs, ys = np.array(xs), np.array(ys)
        return dict(
            label=label, n_pairs=int(len(xs)), n_groups=int(frame.groupby("group").ngroups),
            corr=float(np.corrcoef(xs, ys)[0, 1]), agree_rate=float((xs == ys).mean()),
            both_win=float(((xs == 1) & (ys == 1)).mean()),
            p_win=float(np.mean(np.concatenate([xs, ys]))),
        )

    gg = g.dropna(subset=["win"]).copy()
    gg["group"] = gg.gameId.astype(str)
    pair_rows.append(pair_corr(gg, "any two majority sides, same game"))
    if "teamAbbrev" in gg:
        gg2 = gg.copy()
        gg2["group"] = gg2.gameId.astype(str) + "_" + gg2.teamAbbrev.astype(str)
        pair_rows.append(pair_corr(gg2, "any two majority sides, same team-game"))
        gg3 = gg.copy()
        gg3["group"] = gg3.gameId.astype(str) + "_" + gg3.teamAbbrev.astype(str) + "_" + gg3.side.str.upper()
        pair_rows.append(pair_corr(gg3, "same team, same direction (both overs or both unders)"))
        xs, ys = [], []
        for gid, grp in gg.groupby("gameId"):
            teams = [x for x in grp.teamAbbrev.dropna().unique()]
            if len(teams) < 2:
                continue
            a = grp[grp.teamAbbrev == teams[0]].win.values
            b = grp[grp.teamAbbrev == teams[1]].win.values
            for i in a:
                for j in b:
                    xs.append(i); ys.append(j)
        if len(xs) >= 10:
            xs, ys = np.array(xs), np.array(ys)
            pair_rows.append(dict(
                label="majority sides on opposite teams, same game",
                n_pairs=int(len(xs)), n_groups=int(gg.gameId.nunique()),
                corr=float(np.corrcoef(xs, ys)[0, 1]), agree_rate=float((xs == ys).mean()),
                both_win=float(((xs == 1) & (ys == 1)).mean()),
                p_win=float(np.mean(np.concatenate([xs, ys]))),
            ))
    pairs = pd.DataFrame(pair_rows)

    per_game = []
    if "teamAbbrev" in g.columns:
        for (gid, team), part in g.groupby(["gameId", "teamAbbrev"]):
            if part.team_sog.isna().all():
                continue
            w = int((part.result == "W").sum()); l = int((part.result == "L").sum())
            sf = part.team_sf_r20.iloc[0]
            sog = part.team_sog.iloc[0]
            per_game.append(dict(
                gameId=int(gid), game=part.game.iloc[0], team=team,
                opponent=part.opponentTeamAbbrev.iloc[0] if "opponentTeamAbbrev" in part else "",
                date=int(part.date.iloc[0]) if "date" in part else None,
                n_sides=w + l, w=w, l=l, units=float(part.units.sum()),
                team_sog=float(sog),
                team_sf_r20=float(sf) if pd.notna(sf) else np.nan,
                vol_resid=float(sog - sf) if pd.notna(sf) else np.nan,
                n_unders=int((part.side.str.upper() == "UNDER").sum()),
                n_overs=int((part.side.str.upper() == "OVER").sum()),
                u_unders=float(part.loc[part.side.str.upper() == "UNDER", "units"].sum()),
                u_overs=float(part.loc[part.side.str.upper() == "OVER", "units"].sum()),
                unders_w=int(((part.side.str.upper() == "UNDER") & (part.result == "W")).sum()),
                unders_l=int(((part.side.str.upper() == "UNDER") & (part.result == "L")).sum()),
                overs_w=int(((part.side.str.upper() == "OVER") & (part.result == "W")).sum()),
                overs_l=int(((part.side.str.upper() == "OVER") & (part.result == "L")).sum()),
            ))
    return icc_tbl, pairs, pd.DataFrame(per_game)

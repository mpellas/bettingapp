#!/usr/bin/env python3
"""Add game-log features strictly BEFORE each list date: opponent shots-against/game (last 10), team shots-for/game (last 10),
player PP TOI last5 vs prior-20, TOI last5 vs prior-20, shots/60 last 10. Writes dataset2.csv. Usage: python3 06_extra_features.py"""
import numpy as np, pandas as pd
D = pd.read_csv("/workspace/nhl-sog/analysis/week_20261207/dataset.csv", dtype={"date": str, "list_id": str})
g = pd.read_pickle("/workspace/nhl-sog/data/s2026.pkl"); g["d"] = g.gameDate.astype(str).str.replace("-", "")
tg = g.groupby(["gameId", "d", "teamAbbrev", "opponentTeamAbbrev"], as_index=False).shots.sum().rename(columns={"shots": "sf"})
rows = []
for r in D.itertuples():
    f = {}
    t = tg[(tg.d < r.date)]
    opp = t[t.opponentTeamAbbrev == r.opp].sort_values("d").tail(10)      # shots the opp allowed
    tm = t[t.teamAbbrev == r.team].sort_values("d").tail(10)
    oppf = t[t.teamAbbrev == r.opp].sort_values("d").tail(10)
    f["opp_sa10"] = opp.sf.mean() if len(opp) >= 5 else np.nan
    f["team_sf10"] = tm.sf.mean() if len(tm) >= 5 else np.nan
    f["opp_sf10"] = oppf.sf.mean() if len(oppf) >= 5 else np.nan
    p = g[(g.playerId == r.nhl_id) & (g.d < r.date)].sort_values("d")
    if len(p) >= 15:
        l5, pr = p.tail(5), p.iloc[-25:-5]
        f["pp5"] = l5.ppTimeOnIce.mean(); f["pp_prior"] = pr.ppTimeOnIce.mean(); f["toi5"] = l5.timeOnIcePerGame.mean(); f["toi_prior"] = pr.timeOnIcePerGame.mean()
        f["shots_per60_10"] = 3600 * p.tail(10).shots.sum() / max(p.tail(10).timeOnIcePerGame.sum(), 1)
        f["season_sh_pg"] = p.shots.mean()
    rows.append(f)
X = pd.concat([D, pd.DataFrame(rows, index=D.index)], axis=1)
X["pp_delta"] = X.pp5 - X.pp_prior; X["toi_delta"] = X.toi5 - X.toi_prior
X.to_csv("dataset2.csv", index=False); print(X[["opp_sa10", "team_sf10", "pp_delta", "toi_delta"]].describe().T)

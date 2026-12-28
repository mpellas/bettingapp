#!/usr/bin/env python3
"""Model residual (actual - model_mu) by home/away and F/D, one row per player-game on the 4+ list; and home/away records. Usage: python3 08a_homeaway_resid.py"""
import numpy as np, pandas as pd
from common import cell
A = pd.read_csv("dataset3.csv", dtype={"date": str, "list_id": str})
P = A.drop_duplicates(["date", "nhl_id"]).copy()
P["res"] = P.actual - P.model_mu
rows = []
for per, s0 in (("Nov5-29", P[P.date <= "20261129"]), ("Nov30-Dec6", P[P.date >= "20261130"]), ("all", P)):
    for k, s in list(s0.groupby("home_away")) + list(s0.groupby(["home_away", "pos"])):
        rows.append({"period": per, "group": str(k), "n": len(s), "mean_actual": round(s.actual.mean(), 3), "mean_model_mu": round(s.model_mu.mean(), 3), "resid": round(s.res.mean(), 3), "se": round(s.res.std() / np.sqrt(len(s)), 3)})
R = pd.DataFrame(rows); R.to_csv("t08a_residual_home_away.csv", index=False); print(R.to_string(index=False))
g = pd.read_pickle("/workspace/nhl-sog/data/s2026.pkl"); g = g[g.timeOnIcePerGame > 600]
g["pos"] = np.where(g.positionCode == "D", "D", "F"); g["m"] = g.gameDate.astype(str)
print(g.groupby(["pos", "homeRoad"]).agg(n=("shots", "size"), shots=("shots", "mean")).round(3))
rows = []
for lst, base in (("5+", A[A.agrees_n >= 5]), ("4 of 7", A[A.agrees_n == 4])):
    for lab, b in (("all", base), ("excl OVER 2.5", base[~((base.side == "OVER") & (base.line == 2.5))])):
        for ha in ("A", "H"):
            for per, s0 in (("Nov5-29", b[b.date <= "20261129"]), ("Nov30-Dec6", b[b.date >= "20261130"]), ("all", b)):
                c = cell(s0[s0.home_away == ha], f"{lst} {lab} {ha}"); c["period"] = per; rows.append(c)
H = pd.DataFrame(rows); H.to_csv("t08b_homeaway_records.csv", index=False)
print(H.pivot(index="cell", columns="period", values="W-L").to_string()); print(H.pivot(index="cell", columns="period", values="units").to_string())

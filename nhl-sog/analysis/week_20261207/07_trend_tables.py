#!/usr/bin/env python3
"""Second-pass trend tables on dataset2.csv: home/away x side/pos, side-aware pace/PP/TOI features, near-miss losses.
Discovery = Nov5-29, holdout = Nov30-Dec6. n<30 = noise. Usage: python3 07_trend_tables.py"""
import numpy as np, pandas as pd
from common import cell, be, u
D = pd.read_csv("dataset2.csv", dtype={"date": str, "list_id": str})
D["u_re"] = [u(p, r) if pd.notna(p) else np.nan for p, r in zip(D.price, D.result)]
D["g"] = D.result.isin(["W", "L"]); A = D[D.g].copy()
dr = np.where(A.side == "OVER", 1, -1)
A["opp_sa_dir"] = dr * (A.opp_sa10 - 27.6); A["team_sf_dir"] = dr * (A.team_sf10 - 27.6)
A["pp_dir"] = dr * A.pp_delta; A["toi_dir"] = dr * A.toi_delta
A["cushion"] = dr * (A.season_sh_pg - A.line)           # season avg shots vs line, in side's direction
A["gamepace_dir"] = dr * ((A.team_sf10 + A.opp_sa10 + A.opp_sf10) / 2 - 27.6)   # rough shots environment
def b3(s, lo, hi, names): return pd.cut(s, [-999, lo, hi, 999], labels=names).astype(str)
A["opp_sa_b"] = b3(A.opp_sa_dir, -1, 1, ["opp unfavorable (<-1)", "mid", "opp favorable (>+1)"])
A["team_sf_b"] = b3(A.team_sf_dir, -1, 1, ["team pace unfav", "mid", "team pace fav"])
A["pp_b"] = b3(A.pp_dir, -30, 30, ["PP time moving against side (>30s)", "flat", "PP time moving with side (>30s)"])
A["toi_b"] = b3(A.toi_dir, -45, 45, ["TOI moving against (>45s)", "flat", "TOI moving with (>45s)"])
A["cush_b"] = b3(A.cushion, -0.3, 0.3, ["season avg against side by .3+", "within .3", "season avg for side by .3+"])
A["ha_side"] = A.home_away + " " + A.side
A["ha_pos"] = A.home_away + " " + A.pos
A["ha_line"] = A.home_away + " " + A.side + " " + A.line.astype(str)
A["pace_b"] = b3(A.gamepace_dir, -0.7, 0.7, ["pace against", "mid", "pace for"])
feats = ["home_away", "ha_side", "ha_pos", "ha_line", "opp_sa_b", "team_sf_b", "pp_b", "toi_b", "cush_b", "pace_b"]
rows = []
for lst, base in (("5+", A[A.agrees_n >= 5]), ("4 of 7", A[A.agrees_n == 4]), ("4+ all", A)):
    for f in feats:
        for k in sorted(base[f].dropna().unique(), key=str):
            if k == "nan": continue
            s = base[base[f] == k]
            for per, ss in (("discovery Nov5-29", s[s.date <= "20261129"]), ("week Nov30-Dec6", s[s.date >= "20261130"]), ("all Nov5-Dec6", s)):
                c = cell(ss, f"{f}={k}"); c.update(list=lst, period=per); rows.append(c)
T = pd.DataFrame(rows)[["list", "cell", "period", "n", "W-L", "hit%", "units", "BE%", "ROI%"]]
T.to_csv("t07_trend_tables.csv", index=False)
pd.set_option("display.width", 250)
P = T.pivot_table(index=["list", "cell"], columns="period", values=["n", "units"], aggfunc="first")
for lst in ("5+", "4 of 7"):
    print("=====", lst); print(T[(T.list == lst)].pivot(index="cell", columns="period", values="W-L").join(
        T[(T.list == lst)].pivot(index="cell", columns="period", values="units"), rsuffix="_u").to_string())
A.to_csv("dataset3.csv", index=False)

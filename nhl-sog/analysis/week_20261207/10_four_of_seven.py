#!/usr/bin/env python3
"""4-of-7 SOG sides (logged only, not a lean): week Nov30-Dec6 record and cell tables; discovery Nov5-29 vs week. Usage: python3 10_four_of_seven.py"""
import numpy as np, pandas as pd
from common import cell, be, band
A = pd.read_csv("dataset3.csv", dtype={"date": str, "list_id": str})
A["price_band"] = A.price.apply(band); A["be"] = [be(p) for p in A.price]; A["win"] = (A.result == "W").astype(int)
def z(s): v = (s.be*(1-s.be)).sum(); return round((s.win.sum()-s.be.sum())/np.sqrt(v), 2) if v > 0 else np.nan
F = A[A.agrees_n == 4].copy()
F["ha_side_line"] = F.home_away + " " + F.side + " " + F.line.astype(str)
F["sideline"] = F.side + " " + F.line.astype(str); F["pos_side"] = F.pos + " " + F.side
F["ha_side"] = F.home_away + " " + F.side
F["all12"] = F.agrees_all_n.fillna(-1).astype(int).astype(str) + " of 12"
wk = F[F.date >= "20261130"]
print("WEEK 4of7 total", cell(wk)); 
for d, s in wk.groupby("date"): print(d, cell(s))
print("posted in band", cell(wk[wk.in_band.astype(str) == "True"]))
rows = []
for key in ["side", "sideline", "pos", "pos_side", "home_away", "ha_side", "ha_side_line", "price_band", "all12", "price_source"]:
    for k, s in F.groupby(key):
        for per, ss in (("Nov5-29", s[s.date <= "20261129"]), ("Nov30-Dec6", s[s.date >= "20261130"]), ("all", s)):
            c = cell(ss, str(k)); c.update(feature=key, period=per, z=z(ss) if len(ss) else np.nan); rows.append(c)
T = pd.DataFrame(rows)[["feature", "cell", "period", "n", "W-L", "hit%", "units", "BE%", "ROI%", "z"]]; T.to_csv("t10_four_of_seven_cells.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
P = T.pivot_table(index=["feature", "cell"], columns="period", values=["n", "W-L", "units", "z"], aggfunc="first")
print(P[["n", "W-L", "units", "z"]].to_string())

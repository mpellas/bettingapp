#!/usr/bin/env python3
"""Near-miss losses by line/side/pos, price buckets, F vs D, per-test hit rates (5+ list and 4 of 7), with Nov5-29 / Nov30-Dec6 split and z vs break-even. Usage: python3 09_nearmiss_price_pos_tests.py"""
import numpy as np, pandas as pd
from common import cell, be
A = pd.read_csv("dataset3.csv", dtype={"date": str, "list_id": str})
from common import band
A["price_band"] = A.price.apply(band)
A["be"] = [be(p) for p in A.price]; A["win"] = (A.result == "W").astype(int)
def z(s): v = (s.be*(1-s.be)).sum(); return round((s.win.sum()-s.be.sum())/np.sqrt(v), 2) if v > 0 else np.nan
# near miss
L = A[A.result == "L"].copy(); L["by1"] = (L.actual - L.line).abs() == 0.5
rows = []
for lst, b in (("5+", L[L.agrees_n >= 5]), ("4 of 7", L[L.agrees_n == 4])):
    for key in (["side", "line"], ["pos"], ["home_away"]):
        for k, s in b.groupby(key): rows.append({"list": lst, "by": "+".join(key), "value": str(k), "losses": len(s), "by_one_shot": int(s.by1.sum()), "pct": round(100*s.by1.mean(), 1)})
    rows.append({"list": lst, "by": "all", "value": "all", "losses": len(b), "by_one_shot": int(b.by1.sum()), "pct": round(100*b.by1.mean(), 1)})
NM = pd.DataFrame(rows); NM.to_csv("t09a_near_miss.csv", index=False); print(NM.to_string(index=False))
# generic grouped table
def grp(base, key, lst):
    out = []
    for k, s in base.groupby(key):
        for per, ss in (("Nov5-29", s[s.date <= "20261129"]), ("Nov30-Dec6", s[s.date >= "20261130"]), ("all", s)):
            c = cell(ss, str(k)); c.update({"list": lst, "feature": key, "period": per, "z": z(ss) if len(ss) else np.nan}); out.append(c)
    return out
rows = []
S7 = ['sig_champ', 'sig_chal', 'sig_shrunk', 'sig_toi', 'sig_opp', 'sig_lineup', 'sig_move']; SX = ['sig_x_hit', 'sig_x_books', 'sig_x_rest', 'sig_x_att', 'sig_x_total']
for lst, base in (("5+", A[A.agrees_n >= 5]), ("4 of 7", A[A.agrees_n == 4])):
    for key in ["price_band", "pos"] + S7 + SX: rows += grp(base, key, lst)
T = pd.DataFrame(rows)[["list", "feature", "cell", "period", "n", "W-L", "hit%", "units", "BE%", "ROI%", "z"]]
T.to_csv("t09b_price_pos_tests.csv", index=False)
pv = T.pivot_table(index=["list", "feature", "cell"], columns="period", values=["n", "W-L", "units", "z"], aggfunc="first")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400)
print(pv[["n", "W-L", "units", "z"]].loc["5+"].to_string()); 

#!/usr/bin/env python3
"""Week totals (list dates Nov 30-Dec 6) by list + flag re-read. Recomputes W-L/units from price+result rows. Usage: python3 02_week_totals_flags.py"""
from common import *
W = D[(D.date >= "20261130") & (D.date <= "20261206")]
H = D[D.date <= "20261129"]
def flagcol(df):
    df = df.copy()
    f = df["flags"].fillna("")
    df["O25"] = f.str.contains("O25"); df["HOT"] = f.str.contains("HOT"); df["MODEL_AHEAD"] = f.str.contains("MODEL_AHEAD"); df["GAME4"] = f.str.contains("GAME4")
    df["any3"] = df.O25 | df.HOT | df.MODEL_AHEAD
    return df
out = []
def block(title, df):
    df = flagcol(df); f5 = df[df.agrees_n >= 5]; f4 = df[df.agrees_n == 4]
    rows = [cell(f5, "5+ of 7 all"), cell(f5[f5.agrees_n == 5], "  exactly 5"), cell(f5[f5.agrees_n >= 6], "  6-7"),
            cell(f5[f5.O25], "5+ O25"), cell(f5[f5.HOT], "5+ HOT"), cell(f5[f5.MODEL_AHEAD], "5+ MODEL_AHEAD"), cell(f5[f5.GAME4], "5+ GAME4"),
            cell(f5[f5.any3], "5+ any of O25/HOT/MA"), cell(f5[~f5.any3], "5+ CLEAN"),
            cell(f5[(~f5.any3) & (f5.in_band.astype(str) == "True")], "5+ CLEAN and in band (-150 or better)"),
            cell(f4, "4 of 7 all"), cell(f4[f4.O25], "4of7 O25"), cell(f4[f4.HOT], "4of7 HOT"), cell(f4[f4.MODEL_AHEAD], "4of7 MODEL_AHEAD"), cell(f4[~f4.any3], "4of7 none of three"),
            cell(f5[f5.in_band.astype(str) == "True"], "5+ in band"), cell(f4[f4.in_band.astype(str) == "True"], "4of7 in band")]
    t = pd.DataFrame(rows); t.insert(0, "window", title); return t
tabs = [block("Nov30-Dec6 (week)", W), block("Dec 6 only", D[D.date == "20261206"]), block("Nov 5-Nov 29 (before week)", H), block("Nov 5-Dec 6 (all)", D)]
for d0 in sorted(W.date.unique()): tabs.append(block(d0, W[W.date == d0]))
T = pd.concat(tabs); T.to_csv("t02_week_totals_flags.csv", index=False)
print(T[T.window.isin(["Nov30-Dec6 (week)", "Dec 6 only"])].to_string(index=False))
print(T[T.window.isin(["Nov 5-Nov 29 (before week)"])].to_string(index=False))
# unit double check with independent loop
tot = 0
for r in W[(W.agrees_n >= 5)].itertuples():
    if r.result == "W": tot += r.price/100 if r.price > 0 else 100/-r.price
    elif r.result == "L": tot -= 1
print("independent 5+ week units", round(tot, 2))

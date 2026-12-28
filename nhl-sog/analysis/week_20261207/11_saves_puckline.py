#!/usr/bin/env python3
"""Saves (shadow forward + pregame forward) and puck line forward rows: recompute W-L/units from price+result. Usage: python3 11_saves_puckline.py"""
import numpy as np, pandas as pd
from common import u, be
ME = "/workspace/nhl-sog/models_extra/"
def rec(s, label):
    s = s[s.res.isin(["win", "loss"])]
    w = int((s.res == "win").sum()); l = int((s.res == "loss").sum())
    un = sum(u(p, "W" if r == "win" else "L") for p, r in zip(s.px, s.res))
    return {"cell": label, "n": w + l, "W-L": f"{w}-{l}", "units": round(un, 2), "BE%": round(100*np.mean([be(p) for p in s.px]), 1) if len(s) else np.nan}
sh = pd.read_csv(ME + "shadow/forward_picks.csv"); sh = sh[sh.model.isin(["saves", "saves_bc"])].copy()
sh["res"] = sh.pick_result.str.lower(); sh["px"] = sh.pick_price
print("pick_result values", sh.pick_result.value_counts(dropna=False).to_dict(), "written_before_start", sh.written_before_start.value_counts().to_dict())
rows = []
for m, s0 in sh.groupby("model"):
    for per, s in (("Nov23-29", s0[s0.game_date <= "2026-11-29"]), ("Nov30-Dec6", s0[s0.game_date >= "2026-11-30"]), ("all", s0)):
        for lab, ss in (("all", s), ("UNDER", s[s.pick == "under"]), ("OVER", s[s.pick == "over"]), ("price -150 or better", s[s.px >= -150]), ("price worse than -150", s[s.px < -150]),
                         ("plus money", s[s.px > 0]), ("edge >=.05", s[s.pick_edge >= .05]), ("edge <.05", s[s.pick_edge < .05]), ("line<=22.5", s[s.line <= 22.5]), ("line 23.5-26.5", s[(s.line > 22.5) & (s.line <= 26.5)]), ("line>=27.5", s[s.line >= 27.5])):
            c = rec(ss, f"{m} {lab}"); c["period"] = per; rows.append(c)
R = pd.DataFrame(rows); R.to_csv("t11a_saves_shadow.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(R.pivot_table(index="cell", columns="period", values=["n", "W-L", "units"], aggfunc="first").to_string())
sp = pd.read_csv(ME + "saves_pregame/forward_picks.csv"); sp["res"] = sp.result.str.lower().replace({"void_dnp": "void"}); sp["px"] = sp.pick_price
print("PREGAME:", sp.groupby("model").apply(lambda s: rec(s, "x")).to_dict())
print(sp[sp.model == "saves"][["game_date_et", "player", "team", "game", "line", "pick", "pick_price", "starter_status", "actual_saves", "res"]].to_string(index=False))
pl = pd.read_csv(ME + "puckline/forward_picks.csv"); print(pl[["game", "side", "team", "line", "price", "model_p", "nv_p", "edge", "result", "units"]].to_string(index=False))

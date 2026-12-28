#!/usr/bin/env python3
"""Report-only calibration check of the frozen champion's P(3+ shots) (= p_model_over at a 2.5 line), history through Dec 5 2026.
No forward OVER 2.5 sides exist yet (forward starts 2026-12-07), so this is IN-SAMPLE/HISTORY. Re-run after forward data exists
with --from 20261207. Read-only; writes challenger_v4/calibration_o25_report.md."""
import glob, os, re, sys
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
frm = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "00000000"
logs = pd.read_pickle("data/s2026.pkl")
act = logs.set_index(["playerId", "gameId"]).shots
rows = []
for f in sorted(glob.glob("picks/2026????_D_????.csv")):
    d = os.path.basename(f)[:8]
    if d < frm: continue
    p = pd.read_csv(f); p["date"] = d; p["pass"] = os.path.basename(f)[9:13]; rows.append(p)
P = pd.concat(rows, ignore_index=True)
last = P.groupby(["gameId", "nhl_id"])["pass"].transform("max")
P = P[P["pass"] == last].drop_duplicates(["gameId", "nhl_id", "line"], keep="last")
P = P[P.line == 2.5].copy()
P["shots"] = [act.get((int(n), int(g)), np.nan) for n, g in zip(P.nhl_id, P.gameId)]
P = P[P.shots.notna()]
P["y"] = (P.shots >= 3).astype(int)
P["pos"] = P.slot.astype(str).str.startswith("D").map({True: "D", False: "F"})
bins = [0, .25, .30, .35, .40, .45, .50, .60, 1.0]
def cal(df, p, label):
    df = df.copy(); df["bin"] = pd.cut(df[p], bins)
    t = df.groupby("bin", observed=True).agg(n=("y", "size"), pred=(p, "mean"), actual=("y", "mean"))
    t["gap(act-pred)"] = t.actual - t.pred
    tot = f"{label}: n={len(df)}, mean predicted {df[p].mean():.3f}, actual {df.y.mean():.3f}, gap {df.y.mean() - df[p].mean():+.3f}, Brier {((df[p]-df.y)**2).mean():.4f}"
    return tot, t.round(3)
out = ["# Calibration of the frozen model's P(3+ shots) at the 2.5 line (report only)", "",
       f"**History through Dec 5 2026 (IN-SAMPLE for any rule; the model itself is frozen/out-of-sample). Forward OVER 2.5 sides: none yet (forward starts 2026-12-07); re-run `python3 challenger_v4/calibration_o25.py --from 20261207` later.**", "",
       "Source: every stored pass picks/<date>_D_<HHMM>.csv (latest pass per player-game, line 2.5, p_model_over = champion P(shots>=3)), actual shots from data/s2026.pkl.", ""]
for lab, df in (("All 2.5-line player-games", P), ("Forwards", P[P.pos == "F"]), ("Defensemen", P[P.pos == "D"])):
    a, t = cal(df, "p_model_over", lab); out += [f"## {a}", "", t.to_markdown(), ""]
# vs market
P["nv_y"] = P.nv_over
a, t = cal(P.assign(y=P.y), "nv_over", "Market no-vig P(over) on the same rows"); out += [f"## {a}", "", t.to_markdown(), ""]
# majority list O25 sides, using Tester1's joined pickle (sheet p_model at list time)
j = "/workspace/tester1-review/majority_losses_20261206/joined.pkl"
if os.path.exists(j):
    J = pd.read_pickle(j)
    J = J[(J.side == "OVER") & (J.line == 2.5) & J.result.isin(["W", "L"]) & J.p_model.notna()].copy()
    J["y"] = (J.result == "W").astype(int)
    for lab, df in (("Majority-list OVER 2.5 sides, 5+ of 7", J[J.agrees_n >= 5]), ("Majority-list OVER 2.5 sides, 4 of 7", J[J.agrees_n == 4])):
        a, t = cal(df, "p_model", lab); out += [f"## {a}", "", t.to_markdown(), "",
            f"Market no-vig on these sides averaged {df.p_novig.mean():.3f}; their actual rate {df.y.mean():.3f}.", ""]
txt = "\n".join(out); open("challenger_v4/calibration_o25_report.md", "w").write(txt); print(txt)

#!/usr/bin/env python3
"""Discovery scan over single-feature cells. Discovery = Nov 5-Nov 29 list dates, holdout = Nov 30-Dec 6 (the week).
z = (wins - sum(break-even prob at posted price)) / sqrt(sum be*(1-be)). Multiple-comparison check: shuffle result labels
within (price band) and count how many cells reach the same |z| by luck. Usage: python3 05_scan.py"""
from common import *
S7 = ['sig_champ','sig_chal','sig_shrunk','sig_toi','sig_opp','sig_lineup','sig_move']; SX = ['sig_x_hit','sig_x_books','sig_x_rest','sig_x_att','sig_x_total']
A = D[D.g & D.price.notna()].copy()
A["be"] = [be(p) for p in A.price]; A["win"] = (A.result == "W").astype(int)
A["edge"] = A.p_blend - A.p_novig
A["edge_b"] = pd.cut(A.edge, [-1, 0.03, 0.06, 0.09, 1], labels=["<3pt", "3-6pt", "6-9pt", ">9pt"]).astype(str)
A["gap_dir"] = np.where(A.side == "OVER", A.gap_model_minus_recent, -A.gap_model_minus_recent)
A["gap_b"] = pd.cut(A.gap_dir, [-9, -0.3, 0.0, 0.3, 9], labels=["model<recent-0.3", "-0.3..0", "0..0.3", "model>recent+0.3"]).astype(str)
A["hits5_b"] = A.hits5.astype(int).astype(str)
A["sideline"] = A.side + " " + A.line.astype(str)
A["slate_games"] = A.groupby("date").game.transform("nunique")
A["slate_b"] = pd.cut(A.slate_games, [0, 5, 8, 11, 99], labels=["<=5 games", "6-8", "9-11", "12+"]).astype(str)
A["games_sides"] = A.groupby(["date", "game"]).player.transform("size")
A["gs_b"] = pd.cut(A.games_sides, [0, 2, 5, 9, 999], labels=["1-2 sides in game", "3-5", "6-9", "10+"]).astype(str)
A["pass"] = np.where(A.list_id.str[-4:] < "1000", "morning", "midday+")
A["list5"] = np.where(A.agrees_n >= 5, "5+", "4")
A["fd_side"] = A.pos + " " + A.side
A["u_pos"] = A.pos + " " + A.side + " " + A.line.astype(str)
feats = ["side", "line", "sideline", "pos", "fd_side", "home_away", "price_band", "in_band", "agrees_n", "dow", "slate_b", "gs_b", "pass", "price_source",
         "edge_b", "gap_b", "hits5_b", "status"] + S7 + SX
def zs(s): 
    v = (s.be * (1 - s.be)).sum(); return (s.win.sum() - s.be.sum()) / np.sqrt(v) if v > 0 else 0
def scan(df, tag, minn=30):
    rows = []
    for f in feats:
        for k, s in df.groupby(f, dropna=False):
            if len(s) < 8: continue
            rows.append({"list": tag, "feature": f, "value": str(k), "n": len(s), "W-L": f"{s.win.sum()}-{len(s)-s.win.sum()}", "units": round(s.u_re.sum(), 2), "ROI%": round(100*s.u_re.sum()/len(s), 1), "hit%": round(100*s.win.mean(), 1), "BE%": round(100*s.be.mean(), 1), "z": round(zs(s), 2)})
    return pd.DataFrame(rows)
out = []
for tag, base in (("4+ (all 4-7)", A), ("5+ only", A[A.agrees_n >= 5]), ("4 of 7 only", A[A.agrees_n == 4])):
    disc = base[base.date <= "20261129"]; hold = base[base.date >= "20261130"]
    d = scan(disc, tag); h = scan(hold, tag)
    m = d.merge(h, on=["list", "feature", "value"], how="left", suffixes=("", "_wk"))
    m["ncells_disc"] = len(d[d.n >= 30])
    out.append(m)
M = pd.concat(out); M.to_csv("t05_scan_all_cells.csv", index=False)
# null: how many cells with n>=30 reach |z|>=2 by chance? shuffle win labels across rows keeping prices (win prob = be) -> simulate wins ~ Bernoulli(be)
rng = np.random.default_rng(11)
for tag, base in (("4+ (all 4-7)", A), ("5+ only", A[A.agrees_n >= 5])):
    disc = base[base.date <= "20261129"].copy(); real = scan(disc, tag); real = real[real.n >= 30]
    cnt = []
    for _ in range(300):
        d2 = disc.copy(); d2["win"] = (rng.random(len(d2)) < d2.be).astype(int)
        s = scan(d2, tag); s = s[s.n >= 30]; cnt.append((s.z.abs() >= 2).sum())
    print(tag, "cells n>=30:", len(real), " |z|>=2 real:", int((real.z.abs() >= 2).sum()), " expected by luck (mean, 95th pct):", round(np.mean(cnt), 1), np.percentile(cnt, 95))
cand = M[(M.n >= 30) & (M.z.abs() >= 1.5)].sort_values(["list", "z"])
pd.set_option("display.width", 250)
print(cand[["list", "feature", "value", "n", "W-L", "units", "ROI%", "z", "n_wk", "W-L_wk", "units_wk", "z_wk"]].to_string(index=False))

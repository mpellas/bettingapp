#!/usr/bin/env python3
"""Evaluate Tester2's proposed paper shadow list in-sample Nov 5-Dec 6: drop OVER 2.5, keep top 2 sides by agreement per game.
Ambiguities handled by variants (tie-break never uses results). Usage: python3 04_shadow_rule.py"""
from common import *
F = D[D.agrees_n >= 5].copy()
F["edge"] = F.p_blend - F.p_novig          # pre-game, list-time
F["half"] = np.where(F.date < "20261120", "Nov5-19", np.where(F.date < "20261130", "Nov20-29", "Nov30-Dec6"))
def top2(df, grp, tb):
    df = df.copy()
    if tb == "edge": df = df.sort_values(["agrees_n", "edge"], ascending=[False, False])
    elif tb == "name": df = df.sort_values(["agrees_n", "player"], ascending=[False, True])
    elif tb == "price": df = df.sort_values(["agrees_n", "price"], ascending=[False, False])   # better price first
    df["rk"] = df.groupby(grp).cumcount() + 1
    return df[df.rk <= 2]
no25 = F[~((F.side == "OVER") & (F.line == 2.5))]
rows = []
def add(label, df):
    for h in ["ALL", "Nov5-19", "Nov20-29", "Nov30-Dec6"]:
        s = df if h == "ALL" else df[df.half == h]
        c = cell(s, label); c["window"] = h; rows.append(c)
add("baseline: all 5+ sides", F)
add("drop OVER 2.5 only", no25)
for grp_name, grp in (("per list_id+game (pass-level)", ["list_id", "game"]), ("per date+game (deduped ledger)", ["date", "game"])):
    for tb in ("edge", "name", "price"):
        add(f"drop O2.5 + top2/game {grp_name}, tiebreak {tb}", top2(no25, grp, tb))
    add(f"top2/game only (keep O2.5) {grp_name}, tb edge", top2(F, grp, "edge"))
# how many games have >2 sides after dropping, and tie at cutoff
g = no25.groupby(["date", "game"]).size()
print("games with 5+ (after drop):", len(g), " games with >2:", int((g > 2).sum()), " sides cut:", int(len(no25) - top2(no25, ["date", "game"], "edge").shape[0]))
A = pd.DataFrame(rows).sort_values(["window", "cell"]); A.to_csv("t04_shadow_rule.csv", index=False)
print(A[A.window == "ALL"].to_string(index=False)); print(A[A.window == "Nov30-Dec6"].to_string(index=False))
print(A[A.window.isin(["Nov5-19","Nov20-29"])][["window","cell","n","W-L","units"]].to_string(index=False))
# the cut sides (what the rule removes beyond O2.5): record
kept = top2(no25, ["date", "game"], "edge"); cut = no25.drop(kept.index)
print("cut by top2 rule (excl O2.5):", cell(cut))
print("removed O25:", cell(F[(F.side=="OVER")&(F.line==2.5)]))
# flags-based comparison: CLEAN list and O25-dropped vs
fl = F['flags'].fillna('')
print("CLEAN:", cell(F[~fl.str.contains("O25|HOT|MODEL_AHEAD")]))
# bootstrap of top-2 keep: random 2-per-game selection vs rule (no results used) -> null distribution of units
rng = np.random.default_rng(7); base = no25
sims = []
for _ in range(2000):
    r = base.sample(frac=1, random_state=int(rng.integers(1e9))).copy()
    r["rk"] = r.groupby(["date", "game"]).cumcount() + 1
    s = r[r.rk <= 2]; sims.append(s.u_re.sum())
print("random 2/game (after O2.5 drop) units mean %.2f sd %.2f; rule units %.2f -> pct %.1f" % (np.mean(sims), np.std(sims), top2(no25, ["date","game"], "edge").u_re.sum(), 100*np.mean(np.array(sims) < top2(no25, ["date","game"], "edge").u_re.sum())))

#!/usr/bin/env python3
"""One-off (Dec 15, 2026, user approved 'Apply them'): re-settle ledger rows voided as 'not in box score' using the new
void rule (void only if the game is missing from the player's ESPN gamelog). Backup: /workspace/review_backups_20261215_voidfix/.
Writes shadow_modelled_corrections_20261215.csv (old -> new). Never touches non-void rows. Paper only."""
import csv, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grade_shadow_modelled as G
A = os.path.dirname(os.path.abspath(__file__))
led = os.path.join(A, "shadow_modelled_ledger.csv")
rows = list(csv.DictReader(open(led, newline="")))
log = []
for r in rows:
    if r["result"] != "void":
        continue
    folder = os.path.dirname(r["file"])
    team = G.ABMAP.get(r["team"], r["team"])
    ev = None
    for f in glob.glob(os.path.join(A, folder, "box", "*.json")):
        s = json.load(open(f))
        abs_ = {G.ABMAP.get(c["team"]["abbreviation"], c["team"]["abbreviation"]) for c in s["header"]["competitions"][0]["competitors"]}
        if team in abs_:
            ev = (os.path.basename(f)[:-5], s)
    if ev is None:
        print("NO BOX", r["player"], folder); continue
    eid, s = ev
    box, names, meta = G.parse_box(s)
    pl, how = G.void_or_zero(meta, r["team"], r["player"], eid)
    old = (r["actual"], r["result"], r["units"])
    if pl:
        line = float(r["line"]); act = 0.0
        res = "push" if act == line else ("win" if (act > line) == (r["side"] == "Over") else "loss")
        u = {"win": G.payout(float(r["price"])), "loss": -1.0}.get(res, 0.0)
        r["actual"], r["result"], r["units"] = act, res, round(u, 4)
    log.append(dict(slate_date=r["slate_date"], game=r["game"], team=r["team"], player=r["player"], market=r["market"], line=r["line"], side=r["side"],
                    book=r["book"], price=r["price"], event=eid, check=how, played=pl, old_actual=old[0], old_result=old[1], old_units=old[2],
                    new_actual=r["actual"], new_result=r["result"], new_units=r["units"]))
with open(os.path.join(A, "shadow_modelled_corrections_20261215.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(log[0]), lineterminator="\n"); w.writeheader(); w.writerows(log)
if "--apply" in sys.argv:
    with open(led, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=G.LEDGER_COLS, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print("ledger rewritten")
for l in log: print(l["slate_date"], l["team"], l["player"], l["market"], l["line"], l["side"], l["book"], l["price"], l["check"], l["played"], "->", l["new_result"], l["new_units"])


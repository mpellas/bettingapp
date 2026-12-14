#!/usr/bin/env python3
"""One-off IN-SAMPLE reference for the display-only majority flags (Nov 5 - Dec 5 2026). NOT a test: the flags were chosen
after looking at this same history. Only forward rows (list date >= 2026-12-07) count. Writes
majority/flags_insample_20261205.md and .csv. Reads graded_sides.csv and the frozen sheets; changes nothing else."""
import os, sys
os.environ["MAJ_FLAGS_ALL"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import grade_majority as gm, flags_report as fr

dates = gm.dates_in_range(["%08d" % 0]) if False else None
days = []
d = gm.FROM_DATE
from datetime import date as _d
while d <= _d(2026, 12, 5):
    days.append(gm.ymd(d)); d = _d.fromordinal(d.toordinal() + 1)
sides, _, _ = gm.collect(days)
led = pd.read_csv(os.path.join(HERE, "graded_sides.csv"))
led["date"] = led["date"].astype(str)
key = ["date", "list_id", "player", "side", "line"]
fl = sides[key + ["pos", "flags", "clean", "game_sides_5p"]].copy(); fl["date"] = fl["date"].astype(str)
led = led.drop(columns=[c for c in ("pos", "flags", "clean", "game_sides_5p") if c in led.columns])
m = led.merge(fl, on=key, how="left")
m = m[m.date <= "20261205"]
m["flags"] = m["flags"].fillna("")
d = fr.prep(m)
d["half"] = np.where(d.date < "20261120", "Nov 5-19", "Nov 20-Dec 5")
# ledger-level GAME4 (Tester1/Tester2 style: 5+ rows per date+gameId in the deduped ledger) for comparison
n5 = d[d.agrees_n >= 5].groupby(["date", "gameId"]).player.transform("size")
d["game4_ledger"] = False; d.loc[n5.index, "game4_ledger"] = n5 >= 4
out = ["# In-sample reference: display-only majority flags, Nov 5 - Dec 5 2026", "",
       "**IN-SAMPLE. NOT A TEST.** Flags were picked after scanning this history (Tester1 scanned ~40 splits). Forward-only records "
       "(list dates from 2026-12-07) are in majority/flags_forward_report.md and are the only ones that count. "
       "Records are at the posted price (Fliff if offered, else DK); in band = price not worse than -150.", ""]
for lab, sub in (("All dates, Nov 5 - Dec 5", d), ("Half 1: Nov 5-19", d[d.half == "Nov 5-19"]), ("Half 2: Nov 20-Dec 5", d[d.half == "Nov 20-Dec 5"]),
                 ("Last week: Nov 29 - Dec 5", d[d.date >= "20261129"])):
    t5, t4 = fr.tables(sub)
    out += [f"## {lab}", "", fr.md(t5), "", fr.md(t4), ""]
g4 = d[(d.agrees_n >= 5) & d.game4_ledger]
out += ["## GAME4 two definitions (5+ list)", "", f"- by pass (used going forward): {fr.rec(d[(d.agrees_n >= 5) & d.f_GAME4])}",
        f"- by deduped ledger date+game (Yinzer/Tester1/Tester2 style): {fr.rec(g4)}", ""]
open(os.path.join(HERE, "flags_insample_20261205.md"), "w").write("\n".join(out))
d.to_csv(os.path.join(HERE, "flags_insample_20261205.csv"), index=False)
print("\n".join(out[:40]))

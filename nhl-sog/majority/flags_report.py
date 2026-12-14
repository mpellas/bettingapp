"""Record tables for the display-only majority flags (paper only). Used by grade_majority.py (forward-only report)
and flags_insample.py (one-off in-sample reference). Pure functions over a graded ledger DataFrame."""
from __future__ import annotations
import os
import numpy as np
import pandas as pd

THREE = ("O25", "HOT", "MODEL_AHEAD")


def _has(df, tag):
    return df["flags"].fillna("").astype(str).apply(lambda f: any(x.split("(")[0] == tag for x in f.split(",") if x))


def prep(df):
    d = df.copy()
    d["date"] = d["date"].astype(str)
    d["flags"] = d.get("flags", "").fillna("")
    for t in ("O25", "HOT", "MODEL_AHEAD", "GAME4"):
        d["f_" + t] = _has(d, t)
    d["f_O25_F"] = d["flags"].astype(str).str.contains(r"O25\(F\)")
    d["f_O25_D"] = d["flags"].astype(str).str.contains(r"O25\(D\)")
    d["any3"] = d.f_O25 | d.f_HOT | d.f_MODEL_AHEAD
    d["any4"] = d.any3 | d.f_GAME4
    return d


def rec(sub):
    g = sub[sub.result.isin(["W", "L"])]
    w, l = int((g.result == "W").sum()), int((g.result == "L").sum())
    pr = g[g.units.notna()]
    be = float(np.mean([1 / (1 + (p / 100 if p > 0 else 100 / -p)) for p in pr.price])) if len(pr) else np.nan
    ib = g[g.in_band.astype(str) == "True"]
    iw, il = int((ib.result == "W").sum()), int((ib.result == "L").sum())
    return {"sides": len(sub), "graded": w + l, "W-L": f"{w}-{l}", "hit%": round(100 * w / (w + l), 1) if w + l else np.nan,
            "units": round(float(pr.units.sum()), 2), "BE%": round(100 * be, 1) if be == be else np.nan,
            "inband_W-L": f"{iw}-{il}", "inband_units": round(float(ib[ib.units.notna()].units.sum()), 2),
            "pending": int((sub.result == "pending").sum())}


def tables(d):
    """d = prep()'d ledger rows already restricted to the window. Returns list of (section, DataFrame)."""
    f5, f4 = d[d.agrees_n >= 5], d[d.agrees_n == 4]
    rows = [("5+ of 7 list, all", f5),
            ("flag O25 (OVER 2.5)", f5[f5.f_O25]), ("  O25 forwards", f5[f5.f_O25_F]), ("  O25 defensemen", f5[f5.f_O25_D]),
            ("flag HOT", f5[f5.f_HOT]), ("flag MODEL_AHEAD", f5[f5.f_MODEL_AHEAD]), ("flag GAME4", f5[f5.f_GAME4]),
            ("flagged (any of O25/HOT/MODEL_AHEAD)", f5[f5.any3]), ("CLEAN list (none of the three)", f5[~f5.any3]),
            ("no flag at all (incl. GAME4)", f5[~f5.any4])]
    t5 = pd.DataFrame([{"group": k, **rec(v)} for k, v in rows])
    rows4 = [("4 of 7 list, all (logged only, not a lean)", f4), ("  4/7 with O25", f4[f4.f_O25]), ("  4/7 with HOT", f4[f4.f_HOT]),
             ("  4/7 with MODEL_AHEAD", f4[f4.f_MODEL_AHEAD]), ("  4/7 with none of the three", f4[~f4.any3])]
    t4 = pd.DataFrame([{"group": k, **rec(v)} for k, v in rows4])
    return t5, t4


def md(df):
    return df.to_markdown(index=False)


FWD_FROM = "20261207"


def forward_report(ledger, out_md, flags_log=None):
    """Forward-only (list date >= 2026-12-07) records for each display-only flag, flagged vs clean, the CLEAN-list track and
    the 4-of-7 list (logged only, not a lean). Writes out_md; returns a short text block for the nightly printout."""
    d = ledger.copy()
    d["date"] = d["date"].astype(str)
    d = d[d.date >= FWD_FROM]
    d = d[d["flags"].notna() | d["pos"].notna()] if len(d) else d
    head = ["# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)", "",
            "Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen "
            "sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, "
            "else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. "
            "In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.", ""]
    if d.empty:
        txt = "\n".join(head + ["No forward majority sides graded or pending yet (first forward slate: 2026-12-07)."])
        open(out_md, "w").write(txt)
        return "Display-only flags (forward from 2026-12-07): no forward sides yet."
    d = prep(d)
    t5, t4 = tables(d)
    t5["progress"] = t5.graded.map(lambda n: f"{n}/100")
    by_day = d[d.result.isin(["W", "L"])].groupby("date").apply(
        lambda x: pd.Series({"5+ W-L": f"{int(((x.agrees_n >= 5) & (x.result == 'W')).sum())}-{int(((x.agrees_n >= 5) & (x.result == 'L')).sum())}",
                             "CLEAN W-L": f"{int(((x.agrees_n >= 5) & ~x.any3 & (x.result == 'W')).sum())}-{int(((x.agrees_n >= 5) & ~x.any3 & (x.result == 'L')).sum())}",
                             "4/7 W-L": f"{int(((x.agrees_n == 4) & (x.result == 'W')).sum())}-{int(((x.agrees_n == 4) & (x.result == 'L')).sum())}"}),
        include_groups=False)
    extra = []
    if flags_log and os.path.exists(flags_log):
        fl = pd.read_csv(flags_log, dtype={"date": str, "list_id": str}).fillna({"flags": ""})
        fl = fl[fl.date >= FWD_FROM].drop_duplicates(["date", "player", "side", "line"], keep="first")
        m = d.merge(fl[["date", "player", "side", "line", "flags", "clean"]], on=["date", "player", "side", "line"], how="inner", suffixes=("", "_log"))
        bad = int(((m["flags"].fillna("") != m["flags_log"].fillna("")) | (m.clean.astype(str) != m.clean_log.astype(str))).sum())
        extra = [f"Consistency: {len(m)} ledger sides also in flags_log.csv (list-time record); {bad} differ.", ""]
    txt = "\n".join(head + ["## 5+ of 7 list", "", md(t5), "", "## 4 of 7 list: LOGGED ONLY, NOT A LEAN", "", md(t4), "",
                           "## By day (graded)", "", by_day.to_markdown() if len(by_day) else "(none)", ""] + extra)
    open(out_md, "w").write(txt)
    pick = t5[t5.group.isin(["5+ of 7 list, all", "flagged (any of O25/HOT/MODEL_AHEAD)", "CLEAN list (none of the three)"])]
    lines = ["Display-only flags, FORWARD ONLY from 2026-12-07 (full table: majority/flags_forward_report.md):"]
    lines += [f"  {r.group}: {r['W-L']}, {r.units:+.2f}u, in band {r['inband_W-L']} {r.inband_units:+.2f}u ({r.graded}/100)" for _, r in pick.iterrows()]
    r4 = t4.iloc[0]
    lines.append(f"  4 of 7 list (logged only, not a lean): {r4['W-L']}, {r4.units:+.2f}u")
    return "\n".join(lines)

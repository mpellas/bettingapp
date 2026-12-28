#!/usr/bin/env python3
"""Grade sidecars/champion_leans_forward.csv (informational track, not bets).

Usage: python3 sidecars/grade_champion_leans.py

Reads graded/<date>.csv (grade.py output) only; never writes there. A lean is
graded only when its graded row has status OK. VOID_* rows are voids (excluded,
counted separately), same as the champion grader. Anything else is pending.
Result uses the shots (actual) vs the lean's line and side. Units are 1u flat at
the DK price logged for the lean. Sides are deduped by (game, player, side,
line), keeping the earliest list. Read-only except its own stdout.
"""
import csv, glob, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
PT = ZoneInfo("America/Los_Angeles")
LOG = "sidecars/champion_leans_forward.csv"


def amer(v):
    s = str(v or "").strip().replace("+", "")
    return None if s in ("", "nan") else int(round(float(s)))


def profit(price):
    return price / 100.0 if price > 0 else 100.0 / -price


def ptime(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def load_graded():
    idx = {}
    for f in sorted(glob.glob("graded/2026*.csv")):
        day = os.path.basename(f)[:8]
        for r in csv.DictReader(open(f)):
            try:
                k = (str(r["gameId"]).strip(), r["player"].strip(), float(r["line"]))
            except (KeyError, ValueError):
                continue
            idx.setdefault(k, []).append((day, r))
    return idx


def summarize(rows, label):
    g = [r for r in rows if r["result"] in ("W", "L")]
    w = sum(r["result"] == "W" for r in g)
    l = len(g) - w
    u = sum(r["units"] for r in g)
    roi = (u / len(g) * 100) if g else float("nan")
    voids = sum(r["result"] == "void" for r in rows)
    pend = sum(r["result"] == "pending" for r in rows)
    roi_s = f"{roi:+.1f}%" if g else "n/a"
    print(f"{label}: {w}-{l}, {u:+.2f}u, ROI {roi_s}, graded {len(g)}, voids {voids}, pending {pend}, leans {len(rows)}")


def main():
    if not os.path.exists(LOG):
        sys.exit("no champion_leans_forward.csv yet")
    rows = list(csv.DictReader(open(LOG)))
    rows.sort(key=lambda r: r["list_id"])
    seen, uniq = set(), []
    for r in rows:
        k = (r["game_id"], r["player"], r["side"], float(r["line"]))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    G = load_graded()
    out = []
    for r in uniq:
        day = ptime(r["start_utc"]).astimezone(PT).strftime("%Y%m%d") if r["start_utc"] else r["list_id"][:8]
        cands = G.get((r["game_id"], r["player"].strip(), float(r["line"])), [])
        same = [c for c in cands if c[0] == day] or cands
        res, units, status = "pending", 0.0, "no graded row"
        if same:
            g = same[-1][1]
            status = g["status"]
            if status == "OK":
                a = float(g["actual"])
                line = float(r["line"])
                if a == line:
                    res = "void"
                else:
                    win = a > line if r["side"] == "OVER" else a < line
                    dk = amer(r["dk_price"])
                    res = "W" if win else "L"
                    units = (profit(dk) if dk is not None else 0.0) if win else -1.0
            elif status.startswith("VOID"):
                res = "void"
        out.append({**r, "result": res, "units": units, "gstatus": status})
    print("Champion leans forward record (informational, not bets), graded at the DK price, 1u flat")
    print(f"rows in log {len(rows)}, unique sides {len(uniq)}")
    summarize(out, "All")
    summarize([r for r in out if r["written_before_start"] == "True"], "Pre-start only")
    for r in out:
        u = f"{r['units']:+.2f}u" if r["result"] in ("W", "L") else ""
        print(f"  {r['list_id']} {r['player']} ({r['team']}) {r['side']} {r['line']} DK {r['dk_price']}: "
              f"{r['result']} {u} [{r['gstatus']}] pre-start={r['written_before_start']}")


if __name__ == "__main__":
    main()

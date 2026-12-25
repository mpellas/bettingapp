import csv, json, glob, os
from collections import defaultdict

BASE = "/workspace/tester1-review/xcheck_grades_20261222"

def american_profit(price_str, won):
    p = float(str(price_str).replace("+", ""))
    return (p/100.0 if p>0 else 100.0/abs(p)) if won else -1.0

def implied_p(price_str):
    p = float(str(price_str).replace("+", ""))
    return 100.0/(p+100.0) if p>0 else abs(p)/(abs(p)+100.0)

# Load live boxscores
games = {}
skater_sog = {}
skater_played = set()
for path in sorted(glob.glob(f"{BASE}/boxscores/*.json")):
    gid = int(os.path.basename(path).replace(".json", ""))
    d = json.load(open(path))
    games[gid] = (d.get("gameState"), d["awayTeam"]["abbrev"], d["awayTeam"].get("score"), d["homeTeam"]["abbrev"], d["homeTeam"].get("score"))
    for tk in ("awayTeam", "homeTeam"):
        for grp in ("forwards", "defense"):
            for p in d.get("playerByGameStats", {}).get(tk, {}).get(grp, []):
                pid = int(p["playerId"])
                skater_sog[(gid, pid)] = int(p.get("sog", 0))
                skater_played.add((gid, pid))

print("=== LATE GAMES & DEC 20 STAT CORRECTION ===")
for gid in (2026020599, 2026020600, 2026020579):
    print(f"  {gid}: {games[gid]}")
# Brandt Clarke in 2026020579
d579 = json.load(open(f"{BASE}/boxscores/2026020579.json"))
for tk in ("awayTeam", "homeTeam"):
    for grp in ("forwards", "defense"):
        for p in d579.get("playerByGameStats", {}).get(tk, {}).get(grp, []):
            if "Clarke" in p.get("name", {}).get("default", ""):
                print(f"  Dec 20 Brandt Clarke live boxscore: id={p['playerId']} sog={p['sog']}")

gs = list(csv.DictReader(open(f"{BASE}/graded_sides.csv")))

# Verify all 27 Dec 22 5+ sides against live NHL.com boxscores
dec22_5 = [r for r in gs if r["date"] == "20261222" and int(r["agrees_n"]) >= 5]
print(f"\n=== DEC 22 5+ OF 7 ({len(dec22_5)} sides) ===")
w = l = 0
u_sum = 0.0
mismatches = []
for r in dec22_5:
    gid = int(r["gameId"]); pid = int(r["nhl_id"])
    live_sog = skater_sog.get((gid, pid))
    rec_sog = float(r["actual"])
    line = float(r["line"])
    side = r["side"].upper()
    exp_res = "W" if ((live_sog > line) if side == "OVER" else (live_sog < line)) else "L"
    exp_u = american_profit(r["price"], exp_res == "W")
    if live_sog != int(rec_sog) or exp_res != r["result"] or abs(exp_u - float(r["units"])) > 1e-4:
        mismatches.append((r["player"], live_sog, rec_sog, exp_res, r["result"], exp_u, r["units"]))
    if exp_res == "W": w += 1
    else: l += 1
    u_sum += exp_u
    if gid in (2026020599, 2026020600):
        print(f"  LATE: {r['player']} {side} {line} ({r['price']}, in_band={r['in_band']}) -> live SOG={live_sog} {exp_res} ({exp_u:+.2f}u)")
print(f"Dec 22 5+ total: {w}-{l}, {u_sum:+.2f}u | mismatches vs live NHL.com: {len(mismatches)}")
if mismatches:
    print("  MISMATCHES:", mismatches)

# Cumulative stats
def summarize(rows, label):
    w = sum(1 for r in rows if r["result"] == "W")
    l = sum(1 for r in rows if r["result"] == "L")
    v = sum(1 for r in rows if r["result"] not in ("W", "L"))
    dec = [r for r in rows if r["result"] in ("W", "L")]
    u = sum(float(r["units"]) for r in dec)
    pct = 100.0 * w / len(dec) if dec else 0
    be = 100.0 * sum(implied_p(r["price"]) for r in dec) / len(dec) if dec else 0
    print(f"{label}: {w}-{l}-{v} void, {pct:.1f}% of {len(dec)} vs {be:.1f}% BE, {u:+.2f}u")

all5 = [r for r in gs if int(r["agrees_n"]) >= 5]
print("\n=== CUMULATIVE ===")
summarize(all5, "Cumulative 5+-of-7")
summarize([r for r in all5 if r["in_band"] == "True"], "Inside band")
summarize([r for r in all5 if r["in_band"] == "False"], "Outside band")
ex5 = [r for r in gs if int(r["agrees_n"]) == 5]
summarize(ex5, "Exactly 5 of 7")
summarize([r for r in ex5 if r["in_band"] == "True"], "Exactly 5 inside")
summarize([r for r in ex5 if r["in_band"] == "False"], "Exactly 5 outside")

print("\n=== FLAGS (forward from Dec 7, 5+ of 7, decided) ===")
fwd = [r for r in all5 if r["date"] >= "20261207" and r["result"] in ("W", "L")]
for label, fn in [
    ("5+ of 7 list, all", lambda r: True),
    ("O25", lambda r: "O25" in r.get("flags", "")),
    ("HOT", lambda r: "HOT" in r.get("flags", "")),
    ("MODEL_AHEAD", lambda r: "MODEL_AHEAD" in r.get("flags", "")),
    ("GAME4", lambda r: "GAME4" in r.get("flags", "")),
    ("Flagged (O25/HOT/MODEL_AHEAD)", lambda r: any(f in r.get("flags", "") for f in ("O25", "HOT", "MODEL_AHEAD"))),
    ("CLEAN", lambda r: r.get("clean") == "True"),
]:
    sub = [r for r in fwd if fn(r)]
    w = sum(1 for r in sub if r["result"] == "W")
    l = sum(1 for r in sub if r["result"] == "L")
    u = sum(float(r["units"]) for r in sub)
    print(f"  {label}: {w}-{l}, {u:+.2f}u ({w+l}/100)")

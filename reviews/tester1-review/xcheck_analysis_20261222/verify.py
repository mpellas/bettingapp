import csv, json, glob, os
from collections import defaultdict

BASE = "/workspace/tester1-review/xcheck_analysis_20261222"

def american_profit(price_str, won):
    p = float(str(price_str).replace("+", ""))
    if not won:
        return -1.0
    if p > 0:
        return p / 100.0
    return 100.0 / abs(p)

# 1. Load live boxscores
games = {}
skater_sog = {}  # (game_id, nhl_id) -> sog
skater_played = set()  # (game_id, nhl_id)

for path in sorted(glob.glob(f"{BASE}/boxscores/*.json")):
    gid = int(os.path.basename(path).replace(".json", ""))
    d = json.load(open(path))
    state = d.get("gameState")
    away = d["awayTeam"]
    home = d["homeTeam"]
    period = d.get("periodDescriptor", {}).get("number")
    outcome = d.get("gameOutcome", {}).get("lastPeriodType", "")
    games[gid] = {
        "state": state,
        "period": period,
        "away": away["abbrev"],
        "home": home["abbrev"],
        "away_score": away.get("score"),
        "home_score": home.get("score"),
        "outcome": outcome,
    }
    pbg = d.get("playerByGameStats", {})
    for team_key in ("awayTeam", "homeTeam"):
        t = pbg.get(team_key, {})
        for group in ("forwards", "defense"):
            for p in t.get(group, []):
                pid = int(p["playerId"])
                sog = int(p.get("sog", 0))
                skater_sog[(gid, pid)] = sog
                skater_played.add((gid, pid))

print("=== LIVE GAME STATES ===")
final_gids = set()
for gid, g in sorted(games.items()):
    print(f"{gid}: {g['away']} {g['away_score']} @ {g['home']} {g['home_score']} | state={g['state']} P{g['period']} {g['outcome']}")
    if g["state"] in ("FINAL", "OFF"):
        final_gids.add(gid)
print(f"Final games: {len(final_gids)} of {len(games)}")

# 2. All DK skater lines from 20261222_D.csv
rows_d = list(csv.DictReader(open(f"{BASE}/picks/20261222_D.csv")))
print(f"\n=== ALL DK SKATER LINES (finished games) ===")
graded_lines = 0
dnp_lines = 0
over_w = under_w = 0
game_sog_ou = defaultdict(lambda: [0, 0])  # gid -> [over, under]
d_by_key = {}
for r in rows_d:
    gid = int(r["gameId"])
    pid = int(r["nhl_id"])
    d_by_key[(gid, pid)] = r
    if gid not in final_gids:
        continue
    if (gid, pid) not in skater_played:
        dnp_lines += 1
        print(f"  DNP: {r['player']} ({r['game']})")
        continue
    graded_lines += 1
    sog = skater_sog[(gid, pid)]
    line = float(r["line"])
    if sog > line:
        over_w += 1
        game_sog_ou[gid][0] += 1
    else:
        under_w += 1
        game_sog_ou[gid][1] += 1

print(f"Graded lines: {graded_lines}, DNPs: {dnp_lines}")
print(f"Overs: {over_w}-{under_w} ({100*over_w/graded_lines:.1f}%), Unders: {under_w}-{over_w} ({100*under_w/graded_lines:.1f}%)")
print("Per-game SOG O-U:")
for gid in sorted(final_gids):
    g = games[gid]
    ou = game_sog_ou[gid]
    print(f"  {gid} {g['away']}@{g['home']} ({g['away_score']}-{g['home_score']} {g['outcome']}, tot={g['away_score']+g['home_score']}): SOG O-U {ou[0]}-{ou[1]}")

# 3. Champion leans (5+ pts over DK no-vig, in band)
print(f"\n=== CHAMPION LEANS (20261222, finished games) ===")
leans = [r for r in csv.DictReader(open(f"{BASE}/sidecars/champion_leans_forward.csv")) if r["list_id"].startswith("20261222_")]
# Match player to nhl_id via 20261222_D.csv
name_gid_to_pid = {(int(r["gameId"]), r["player"]): int(r["nhl_id"]) for r in rows_d}
cl_stats = defaultdict(lambda: [0, 0, 0.0])  # bucket -> [W, L, units]
cl_all = [0, 0, 0.0]
for r in leans:
    gid = int(r["game_id"])
    if gid not in final_gids:
        continue
    pid = name_gid_to_pid.get((gid, r["player"]))
    if (gid, pid) not in skater_played:
        print(f"  Lean DNP: {r['player']}")
        continue
    price = float(str(r["dk_price"]).replace("+", ""))
    edge = float(r["edge_pts"])
    in_band = (price >= -150)
    if not (edge >= 5.0 and in_band):
        print(f"  Lean excluded: {r['player']} edge={edge} price={price}")
        continue
    sog = skater_sog[(gid, pid)]
    line = float(r["line"])
    side = r["side"].upper()
    won = (sog > line) if side == "OVER" else (sog < line)
    u = american_profit(price, won)
    cl_all[0 if won else 1] += 1
    cl_all[2] += u
    cl_stats[side][0 if won else 1] += 1
    cl_stats[side][2] += u
print(f"Champion leans in-band 5+pts: {cl_all[0]}-{cl_all[1]} ({cl_all[2]:+.2f}u)")
for s in ("OVER", "UNDER"):
    st = cl_stats[s]
    print(f"  {s}: {st[0]}-{st[1]} ({st[2]:+.2f}u)")

# 4. 5+ of 7 majority list tonight (from flags_log.csv)
print(f"\n=== 5+ OF 7 MAJORITY LIST TONIGHT (20261222) ===")
flags_today = [r for r in csv.DictReader(open(f"{BASE}/majority/flags_log.csv")) if r["date"] == "20261222" and int(r["agrees_n"]) >= 5]
# deduplicate if any
seen = set()
maj_in = [0, 0, 0.0]
maj_in_side = defaultdict(lambda: [0, 0, 0.0])
maj_out = [0, 0, 0.0]
maj_live_in = []
for r in flags_today:
    gid = int(r["gameId"])
    pid = int(r["nhl_id"])
    side = r["side"].upper()
    key = (gid, pid, side)
    if key in seen:
        continue
    seen.add(key)
    drow = d_by_key[(gid, pid)]
    price_str = drow["over"] if side == "OVER" else drow["under"]
    price = float(str(price_str).replace("+", ""))
    in_band = (price >= -150)
    if gid not in final_gids:
        if in_band:
            maj_live_in.append((r["player"], side, r["line"], price_str, r["game"]))
        continue
    if (gid, pid) not in skater_played:
        print(f"  5+ DNP: {r['player']}")
        continue
    sog = skater_sog[(gid, pid)]
    line = float(r["line"])
    won = (sog > line) if side == "OVER" else (sog < line)
    u = american_profit(price, won)
    if in_band:
        maj_in[0 if won else 1] += 1
        maj_in[2] += u
        maj_in_side[side][0 if won else 1] += 1
        maj_in_side[side][2] += u
        print(f"  IN-BAND  {r['player']} {side} {line} ({price_str}) -> SOG={sog} {'W' if won else 'L'} ({u:+.2f}u)")
    else:
        maj_out[0 if won else 1] += 1
        maj_out[2] += u
        print(f"  OUT-BAND {r['player']} {side} {line} ({price_str}) -> SOG={sog} {'W' if won else 'L'} ({u:+.2f}u)")

print(f"5+ IN-BAND: {maj_in[0]}-{maj_in[1]} ({maj_in[2]:+.2f}u)")
for s in ("OVER", "UNDER"):
    st = maj_in_side[s]
    print(f"  {s}: {st[0]}-{st[1]} ({st[2]:+.2f}u)")
print(f"5+ OUT-BAND: {maj_out[0]}-{maj_out[1]} ({maj_out[2]:+.2f}u)")
print(f"5+ COMBINED: {maj_in[0]+maj_out[0]}-{maj_in[1]+maj_out[1]} ({maj_in[2]+maj_out[2]:+.2f}u)")
print(f"5+ LIVE IN-BAND ({len(maj_live_in)}): {maj_live_in}")

# 5. Fliff checks tonight (from picks/*_room.txt or GATE csvs — let's check GATE csvs or picks)
print(f"\n=== FLIFF CHECKS TONIGHT ===")
# Let's check what rows in 20261222_D_*_GATE.csv or 20261222_D.csv are Fliff checks
# Actually let's check 20261222_D.csv pick column
for r in rows_d:
    if r.get("pick"):
        gid = int(r["gameId"])
        pid = int(r["nhl_id"])
        print(f"  D.csv pick: {r['player']} {r['pick']} {r['line']} O={r['over']} U={r['under']} ({r['game']})")

import csv, json, glob, os
from collections import defaultdict
import openpyxl

BASE = "/workspace/tester1-review/xcheck_analysis_20261222"

def american_profit(price_str, won):
    p = float(str(price_str).replace("+", ""))
    if not won:
        return -1.0
    if p > 0:
        return p / 100.0
    return 100.0 / abs(p)

games = {}
skater_sog = {}
skater_played = set()
for path in sorted(glob.glob(f"{BASE}/boxscores/*.json")):
    gid = int(os.path.basename(path).replace(".json", ""))
    d = json.load(open(path))
    games[gid] = {
        "state": d.get("gameState"),
        "away": d["awayTeam"]["abbrev"],
        "home": d["homeTeam"]["abbrev"],
        "away_score": d["awayTeam"].get("score"),
        "home_score": d["homeTeam"].get("score"),
        "outcome": d.get("gameOutcome", {}).get("lastPeriodType", ""),
    }
    pbg = d.get("playerByGameStats", {})
    for tk in ("awayTeam", "homeTeam"):
        for grp in ("forwards", "defense"):
            for p in pbg.get(tk, {}).get(grp, []):
                pid = int(p["playerId"])
                skater_sog[(gid, pid)] = int(p.get("sog", 0))
                skater_played.add((gid, pid))
final_gids = {gid for gid, g in games.items() if g["state"] in ("FINAL", "OFF")}

rows_d = list(csv.DictReader(open(f"{BASE}/picks/20261222_D.csv")))
name_gid_to_pid = {(int(r["gameId"]), r["player"]): int(r["nhl_id"]) for r in rows_d}

print("=== CHAMPION LEANS DETAIL (20261222) ===")
leans = [r for r in csv.DictReader(open(f"{BASE}/sidecars/champion_leans_forward.csv")) if r["list_id"].startswith("20261222_")]
print(f"Total 20261222 lean rows: {len(leans)}")
in_final = [r for r in leans if int(r["game_id"]) in final_gids]
in_live = [r for r in leans if int(r["game_id"]) not in final_gids]
print(f"In final games: {len(in_final)}, in live games: {len(in_live)}")
# Check if any lean is in champion_leans_forward vs 20261222_D.csv directly!
cl_from_d = [0, 0, 0.0]
cl_from_d_side = defaultdict(lambda: [0, 0, 0.0])
lean_keys = {(int(r["game_id"]), r["player"], r["side"].upper()) for r in in_final}
for r in rows_d:
    gid = int(r["gameId"])
    if gid not in final_gids:
        continue
    pid = int(r["nhl_id"])
    if (gid, pid) not in skater_played:
        continue
    p_m = float(r["p_model_over"])
    nv = float(r["nv_over"])
    for side, edge, price_str in [
        ("OVER", (p_m - nv) * 100.0, r["over"]),
        ("UNDER", ((1.0 - p_m) - (1.0 - nv)) * 100.0, r["under"]),
    ]:
        price = float(str(price_str).replace("+", ""))
        if edge >= 5.0 and price >= -150:
            sog = skater_sog[(gid, pid)]
            line = float(r["line"])
            won = (sog > line) if side == "OVER" else (sog < line)
            u = american_profit(price, won)
            cl_from_d[0 if won else 1] += 1
            cl_from_d[2] += u
            cl_from_d_side[side][0 if won else 1] += 1
            cl_from_d_side[side][2] += u
            if (gid, r["player"], side) not in lean_keys:
                print(f"  IN D.csv BUT NOT champion_leans_forward.csv: {r['player']} {side} {line} DK={price_str} edge={edge:.2f} -> SOG={sog} {'W' if won else 'L'} ({u:+.2f}u)")
print(f"Champion leans rebuilt from D.csv (edge>=5.0, price>=-150): {cl_from_d[0]}-{cl_from_d[1]} ({cl_from_d[2]:+.2f}u)")
for s in ("OVER", "UNDER"):
    st = cl_from_d_side[s]
    print(f"  {s}: {st[0]}-{st[1]} ({st[2]:+.2f}u)")

print("\n=== FLIFF CHECKS (from xlsx sheets) ===")
fc_all = [0, 0, 0.0]
fc_by_pass = defaultdict(lambda: [0, 0, 0.0])
for sp in sorted(glob.glob(f"{BASE}/sheets/20261222_D_*_picks.xlsx")):
    bn = os.path.basename(sp)
    wb = openpyxl.load_workbook(sp, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(x).strip() if x is not None else "" for x in rows[0]]
    # find status/action col
    for row in rows[1:]:
        rd = dict(zip(hdr, row))
        # check if any cell contains "Fliff check"
        vals_str = " ".join(str(v) for v in row if v is not None)
        if "Fliff check" in vals_str or "fliff check" in vals_str.lower():
            player = rd.get("Player") or rd.get("player")
            side = (rd.get("Side") or rd.get("side") or "").upper()
            line = float(rd.get("Line") or rd.get("line"))
            # find in D.csv
            matches = [dr for dr in rows_d if dr["player"] == player]
            gid = int(matches[0]["gameId"])
            pid = int(matches[0]["nhl_id"])
            price_str = matches[0]["over"] if side == "OVER" else matches[0]["under"]
            if gid not in final_gids:
                print(f"  LIVE {bn}: {player} {side} {line} DK={price_str}")
                continue
            sog = skater_sog[(gid, pid)]
            won = (sog > line) if side == "OVER" else (sog < line)
            u = american_profit(price_str, won)
            fc_all[0 if won else 1] += 1
            fc_all[2] += u
            fc_by_pass[bn][0 if won else 1] += 1
            fc_by_pass[bn][2] += u
            print(f"  {bn}: {player} {side} {line} DK={price_str} -> SOG={sog} {'W' if won else 'L'} ({u:+.2f}u)")
print(f"Fliff checks total (finished): {fc_all[0]}-{fc_all[1]} ({fc_all[2]:+.2f}u)")
for bn, st in sorted(fc_by_pass.items()):
    print(f"  {bn}: {st[0]}-{st[1]} ({st[2]:+.2f}u)")

print("\n=== PUCK LINE PAPER ===")
pl_rows = list(csv.DictReader(open(f"{BASE}/puckline_forward_picks.csv")))
pl_graded = []
for r in pl_rows:
    res = r["result"].strip().lower()
    if res in ("win", "loss"):
        pl_graded.append((r["written_utc"], r["game"], r["team"], r["line"], r["price"], res, float(r["units"])))
    else:
        print(f"  UNGRADED PL: {r['written_utc']} | {r['game']} | {r['team']} +{r['line']} ({r['price']})")
        if r["written_utc"].startswith("2026-12-22"):
            for gid, g in games.items():
                if r["team"] in (g["away"], g["home"]):
                    margin = (g["away_score"] - g["home_score"]) if r["team"] == g["away"] else (g["home_score"] - g["away_score"])
                    won = (margin + float(r["line"]) > 0)
                    u = american_profit(r["price"], won)
                    res_s = "win" if won else "loss"
                    print(f"    -> GRADED: {g['away']} {g['away_score']} @ {g['home']} {g['home_score']} ({g['outcome']}) => {res_s} ({u:+.4f}u)")
                    pl_graded.append((r["written_utc"], r["game"], r["team"], r["line"], r["price"], res_s, u))

w_all = sum(1 for x in pl_graded if x[5] == "win")
l_all = sum(1 for x in pl_graded if x[5] == "loss")
u_all = sum(x[6] for x in pl_graded)
print(f"Puck line total (incl tonight): {w_all}-{l_all} ({u_all:+.2f}u) on {len(pl_graded)} graded")
last10 = pl_graded[-10:]
w10 = sum(1 for x in last10 if x[5] == "win")
l10 = sum(1 for x in last10 if x[5] == "loss")
u10 = sum(x[6] for x in last10)
print(f"Puck line last 10: {w10}-{l10} ({u10:+.2f}u)")

print("\n=== HISTORICAL 5+ OF 7 IN-BAND (from graded_sides.csv) ===")
gs = list(csv.DictReader(open(f"{BASE}/majority/graded_sides.csv")))
def agg(rows):
    w = sum(1 for r in rows if r["result"] == "W")
    l = sum(1 for r in rows if r["result"] == "L")
    u = sum(float(r["units"]) for r in rows if r["result"] in ("W", "L"))
    return w, l, u

gs_5in = [r for r in gs if int(r["agrees_n"]) >= 5 and r["in_band"] == "True" and r["result"] in ("W", "L")]
print("All-time 5+ in-band through Dec 21:")
for s in ("OVER", "UNDER"):
    w, l, u = agg([r for r in gs_5in if r["side"] == s])
    print(f"  {s}: {w}-{l} ({u:+.2f}u)")

for label, dates in [("Dec 16-17", {"20261216", "20261217"}), ("Dec 18-21", {"20261218", "20261219", "20261220", "20261221"})]:
    sub = [r for r in gs_5in if r["date"] in dates]
    w, l, u = agg(sub)
    print(f"{label} 5+ in-band: {w}-{l} ({u:+.2f}u)")
    for d in sorted(dates):
        wd, ld, ud = agg([r for r in sub if r["date"] == d])
        print(f"  {d}: {wd}-{ld} ({ud:+.2f}u)")
    if label == "Dec 18-21":
        for s in ("OVER", "UNDER"):
            ws, ls, us = agg([r for r in sub if r["side"] == s])
            print(f"  {s}: {ws}-{ls} ({us:+.2f}u)")
            for ln in sorted({r["line"] for r in sub if r["side"] == s}):
                wl, ll, ul = agg([r for r in sub if r["side"] == s and r["line"] == ln])
                print(f"    {s} {ln}: {wl}-{ll} ({ul:+.2f}u)")

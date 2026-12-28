#!/usr/bin/env python3
"""Pull FREE on-ice data per game for the opponent-D-pairing feature (challenger v4 research input; paper only).
For every completed 2025-26 and 2026-27 regular-season game in data/s*.pkl: shift charts (api.nhle.com/stats/rest/en/shiftcharts) +
play-by-play (api-web.nhle.com) -> challenger_v4/onice/<gameId>.csv with one row per skater: team, pos, 5v5 TOI seconds on ice,
5v5 shots on goal against / for while on ice, 5v5 shot attempts against / for. 5v5 = situationCode 1551 (state of the latest event, regulation only).
Idempotent (skips cached games). Usage: python3 challenger_v4/pull_onice.py [--workers 6]"""
import glob, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
OUT = "challenger_v4/onice"; UA = {"User-Agent": "Mozilla/5.0"}
def get(u, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r: return json.load(r)
        except Exception as e:
            err = e; time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{u}: {err}")
sec = lambda s: int(s.split(":")[0]) * 60 + int(s.split(":")[1])
SOG = {"shot-on-goal", "goal"}; ATT = SOG | {"missed-shot", "blocked-shot"}
def one(gid):
    fp = f"{OUT}/{gid}.csv"
    if os.path.exists(fp): return 0
    pbp = get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play")
    sh = get(f"https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}")["data"]
    team = {p["playerId"]: p["teamId"] for p in pbp["rosterSpots"]}; pos = {p["playerId"]: p["positionCode"] for p in pbp["rosterSpots"]}
    ab = {pbp["homeTeam"]["id"]: pbp["homeTeam"]["abbrev"], pbp["awayTeam"]["id"]: pbp["awayTeam"]["abbrev"]}
    ev = [e for e in pbp["plays"] if e.get("situationCode") and e["periodDescriptor"]["number"] <= 3]
    tl = {}                                         # period -> [(t, is5v5)]
    for e in ev: tl.setdefault(e["periodDescriptor"]["number"], []).append((sec(e["timeInPeriod"]), e["situationCode"] == "1551"))
    iv = {}
    for per, lst in tl.items():
        lst.sort(); segs = []; t0 = 0; st = lst[0][1]
        for t, f in lst:
            if f != st or True: segs.append((t0, t, st)); t0 = t; st = f
        segs.append((t0, 1200, st)); iv[per] = [(a, b) for a, b, f in segs if f and b > a]
    rows = {}
    def R(p): return rows.setdefault(p, dict(gameId=gid, playerId=p, team=ab.get(team.get(p)), pos=pos.get(p), toi5=0, sog_a=0, sog_f=0, att_a=0, att_f=0))
    shifts = {}
    for s in sh:
        if s.get("typeCode") != 517 or not s.get("startTime") or not s.get("endTime") or s["period"] > 3: continue
        a, b = sec(s["startTime"]), sec(s["endTime"]); p = s["playerId"]
        if p not in team: continue
        shifts.setdefault(s["period"], []).append((p, a, b))
        r = R(p)
        for x, y in iv.get(s["period"], []): r["toi5"] += max(0, min(b, y) - max(a, x))
    for e in ev:
        k = e["typeDescKey"]
        if e["situationCode"] != "1551" or k not in ATT: continue
        per = e["periodDescriptor"]["number"]; t = sec(e["timeInPeriod"]); own = e["details"].get("eventOwnerTeamId")
        for p, a, b in shifts.get(per, []):
            if a < t <= b or a <= t < b:
                r = R(p)
                if team[p] == own:
                    r["att_f"] += 1; r["sog_f"] += k in SOG
                else:
                    r["att_a"] += 1; r["sog_a"] += k in SOG
    pd.DataFrame(rows.values()).to_csv(fp, index=False); return 1
def main():
    w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
    L = pd.concat([pd.read_pickle(f)[["gameId", "gameDate"]] for f in sorted(glob.glob("data/s202[56].pkl"))]).drop_duplicates("gameId")
    ids = [int(g) for g in L.gameId if not os.path.exists(f"{OUT}/{int(g)}.csv")]
    print(f"{len(ids)} games to pull ({len(L)} total)", flush=True); done = bad = 0
    with ThreadPoolExecutor(w) as ex:
        for i, r in enumerate(ex.map(lambda g: (g, _safe(g)), ids)):
            done += r[1] is True; bad += r[1] is not True
            if (i + 1) % 100 == 0: print(f"  {i+1}/{len(ids)} bad={bad}", flush=True)
    print(f"done: pulled {done}, failed {bad}")
def _safe(g):
    try: return one(g) == 1
    except Exception as e: print("FAIL", g, str(e)[:120], file=sys.stderr); return str(e)
if __name__ == "__main__": main()

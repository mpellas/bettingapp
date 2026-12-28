#!/usr/bin/env python3
"""Feasibility proof-of-concept (report only, NOT used by v4): who faced which opposing D on-ice, from FREE data.
Sources: api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=<id> (per-player shifts) + api-web.nhle.com/v1/gamecenter/<id>/play-by-play
(shot-on-goal events with shooter, game clock, situationCode). For each 5v5 shot on goal (situationCode 1551) we list the defending skaters
whose shift covers that clock second, then aggregate: shots against per opposing D (and per D pair, = the two D with the most shared 5v5 shift time).
Usage: python3 challenger_v4/pairing_poc.py <gameId> [<gameId> ...]   -> prints a table; writes nothing else."""
import json, sys, urllib.request, collections
import pandas as pd
UA = {"User-Agent": "Mozilla/5.0"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r: return json.load(r)
sec = lambda s: int(s.split(":")[0]) * 60 + int(s.split(":")[1])
def game(gid):
    pbp = get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play")
    sh = get(f"https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}")["data"]
    pos = {p["playerId"]: p["positionCode"] for p in pbp["rosterSpots"]}; team = {p["playerId"]: p["teamId"] for p in pbp["rosterSpots"]}
    tname = {pbp["homeTeam"]["id"]: pbp["homeTeam"]["abbrev"], pbp["awayTeam"]["id"]: pbp["awayTeam"]["abbrev"]}
    S = [(s["playerId"], s["period"], sec(s["startTime"]), sec(s["endTime"])) for s in sh if s.get("startTime") and s.get("endTime") and s.get("typeCode") == 517]
    by_p = collections.defaultdict(list)
    for pid, per, a, b in S: by_p[per].append((pid, a, b))
    sa = collections.Counter(); pair_sa = collections.Counter(); n5 = 0
    for ev in pbp["plays"]:
        if ev["typeDescKey"] != "shot-on-goal" or ev.get("situationCode") != "1551": continue
        d = ev["details"]; shooter_team = d["eventOwnerTeamId"]; per = ev["periodDescriptor"]["number"]; t = sec(ev["timeInPeriod"])
        on = [pid for pid, a, b in by_p[per] if a < t <= b + 0 or a <= t < b]           # shift covers the clock second
        dfn = [p for p in on if team.get(p) is not None and team[p] != shooter_team and pos.get(p) == "D"]
        n5 += 1
        for p in dfn: sa[p] += 1
        if len(dfn) == 2: pair_sa[tuple(sorted(dfn))] += 1
    name = {p["playerId"]: f"{p['firstName']['default'][0]}. {p['lastName']['default']}" for p in pbp["rosterSpots"]}
    rows = [{"gameId": gid, "team": tname[team[p]], "D": name[p], "5v5_SOG_against_on_ice": n} for p, n in sa.items()]
    prs = [{"gameId": gid, "team": tname[team[a]], "pair": f"{name[a]} / {name[b]}", "5v5_SOG_against_on_ice": n} for (a, b), n in pair_sa.items() if n >= 3]
    return n5, pd.DataFrame(rows), pd.DataFrame(prs)
if __name__ == "__main__":
    for g in sys.argv[1:]:
        n5, d, p = game(int(g))
        print(f"game {g}: {n5} five-on-five shots on goal; D on-ice SA (top)"); print(d.sort_values('5v5_SOG_against_on_ice', ascending=False).head(8).to_string(index=False))
        print("D pairs with >=3 shots against while together:"); print(p.sort_values(['team', '5v5_SOG_against_on_ice'], ascending=[True, False]).to_string(index=False))

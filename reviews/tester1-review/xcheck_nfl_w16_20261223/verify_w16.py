import json, re, subprocess
from collections import defaultdict
from datetime import datetime, timezone, timedelta

BASE = "/workspace/tester1-review/xcheck_nfl_w16_20261223"
src = open(f"{BASE}/source.canvas.tsx").read()

# Extract GAMES and TEAMS via node so JS object literals parse cleanly
m_g = re.search(r"const GAMES: Game\[\] = (\[[\s\S]*?\n\]);", src)
m_t = re.search(r"const TEAMS: Record<string, Team> = (\{[\s\S]*?\n\});", src)
js = f"const GAMES = {m_g.group(1)};\nconst TEAMS = {m_t.group(1)};\nconsole.log(JSON.stringify({{GAMES, TEAMS}}));"
out = subprocess.check_output(["node", "-e", js], text=True)
data = json.loads(out)
games_page = data["GAMES"]
teams_page = data["TEAMS"]
print(f"Page has {len(games_page)} Week 16 games and {len(teams_page)} teams.")

# Normalize ESPN team abbrs to match page abbrs if any differ
def norm(ab):
    return {"WAS": "WSH", "LA": "LAR"}.get(ab, ab)

# 1. Verify Weeks 1-15 from live ESPN scoreboards
team_games = defaultdict(list)  # abbr -> list of (week, home_away, pf, pa, opp)
total_w1_15 = 0
for w in range(1, 16):
    d = json.load(open(f"{BASE}/espn/w{w}.json"))
    for ev in d.get("events", []):
        comp = ev["competitions"][0]
        if not comp["status"]["type"]["completed"]:
            print(f"  UNFINISHED W{w}: {ev['shortName']}")
            continue
        total_w1_15 += 1
        cs = comp["competitors"]
        home = [c for c in cs if c["homeAway"] == "home"][0]
        away = [c for c in cs if c["homeAway"] == "away"][0]
        ha = norm(home["team"]["abbreviation"])
        aa = norm(away["team"]["abbreviation"])
        hs = int(home["score"])
        as_ = int(away["score"])
        team_games[ha].append((w, "H", hs, as_, aa))
        team_games[aa].append((w, "A", as_, hs, ha))

print(f"Live ESPN Weeks 1-15 completed games: {total_w1_15}")

def fmt_rec(gl):
    w = sum(1 for _,_,pf,pa,_ in gl if pf > pa)
    l = sum(1 for _,_,pf,pa,_ in gl if pf < pa)
    t = sum(1 for _,_,pf,pa,_ in gl if pf == pa)
    return f"{w}-{l}-{t}" if t else f"{w}-{l}"

team_mismatches = []
for ab, t in sorted(teams_page.items()):
    gl = sorted(team_games[ab], key=lambda x: x[0])
    su = fmt_rec(gl)
    su_h = fmt_rec([g for g in gl if g[1] == "H"])
    su_a = fmt_rec([g for g in gl if g[1] == "A"])
    su_l5 = fmt_rec(gl[-5:])
    ppg = round(sum(g[2] for g in gl) / len(gl), 1)
    papg = round(sum(g[3] for g in gl) / len(gl), 1)
    diff = round((sum(g[2]-g[3] for g in gl)) / len(gl), 1)
    l5_ppg = round(sum(g[2] for g in gl[-5:]) / 5, 1)
    l5_papg = round(sum(g[3] for g in gl[-5:]) / 5, 1)
    l5_diff = round((sum(g[2]-g[3] for g in gl[-5:])) / 5, 1)
    l3_diff = round((sum(g[2]-g[3] for g in gl[-3:])) / 3, 1)
    checks = [
        ("su", su, t["su"]),
        ("su_home", su_h, t["su_home"]),
        ("su_away", su_a, t["su_away"]),
        ("su_l5", su_l5, t["su_l5"]),
        ("ppg", ppg, round(t["ppg"], 1)),
        ("papg", papg, round(t["papg"], 1)),
        ("diff", diff, round(t["diff"], 1)),
        ("l5_ppg", l5_ppg, round(t["l5_ppg"], 1)),
        ("l5_papg", l5_papg, round(t["l5_papg"], 1)),
        ("l5_diff", l5_diff, round(t["l5_diff"], 1)),
        ("l3_diff", l3_diff, round(t["l3_diff"], 1)),
    ]
    for k, exp, got in checks:
        if exp != got:
            team_mismatches.append((ab, k, exp, got))

print(f"Team record/scoring/L5 mismatches across all 32 teams: {len(team_mismatches)}")
for m in team_mismatches[:20]:
    print(" ", m)

# 2. Verify Week 16 games and live DK odds from ESPN w16.json
w16 = json.load(open(f"{BASE}/espn/w16.json"))
espn_w16 = {}
for ev in w16.get("events", []):
    comp = ev["competitions"][0]
    cs = comp["competitors"]
    home = [c for c in cs if c["homeAway"] == "home"][0]
    away = [c for c in cs if c["homeAway"] == "away"][0]
    ha = norm(home["team"]["abbreviation"])
    aa = norm(away["team"]["abbreviation"])
    odds = comp.get("odds", [{}])[0] if comp.get("odds") else {}
    dt_utc = datetime.fromisoformat(ev["date"].replace("Z", "+00:00"))
    dt_pt = dt_utc.astimezone(timezone(timedelta(hours=-8)))
    espn_w16[(aa, ha)] = {
        "kickoff_pt": dt_pt.strftime("%a %b %-d, %-I:%M %p PT"),
        "details": odds.get("details"),
        "spread": odds.get("spread"),
        "total": odds.get("overUnder"),
        "provider": odds.get("provider", {}).get("name"),
    }

print(f"\nLive ESPN Week 16 games: {len(espn_w16)}")
w16_mismatches = []
line_moves = []
for g in games_page:
    key = (g["away"], g["home"])
    if key not in espn_w16:
        w16_mismatches.append(("MISSING_MATCHUP", key))
        continue
    e = espn_w16[key]
    if e["kickoff_pt"] != g["kickoff_pt"]:
        w16_mismatches.append(("KICKOFF", key, e["kickoff_pt"], g["kickoff_pt"]))
    if e["spread"] != g["spread_home"] or e["total"] != g["total"]:
        line_moves.append((key, f"page: {g['odds_details']} / {g['total']}", f"live ESPN ({e['provider']}): {e['details']} (home {e['spread']}) / {e['total']}"))

print(f"Week 16 matchup/kickoff mismatches: {len(w16_mismatches)}")
for m in w16_mismatches:
    print(" ", m)
print(f"Week 16 DK line diffs (live vs page): {len(line_moves)}")
for lm in line_moves:
    print(" ", lm)

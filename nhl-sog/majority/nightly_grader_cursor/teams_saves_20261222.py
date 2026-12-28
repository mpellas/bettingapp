import csv
from collections import defaultdict

pre=list(csv.DictReader(open('/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv')))
by=defaultdict(set)
for r in pre:
    by[r['player']].add((r['team'], r['game']))

sb=list(csv.DictReader(open('/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv')))
sa=list(csv.DictReader(open('/workspace/nhl-sog/models_extra/shadow/forward_picks.csv')))
def sk(r):
    return (r['model'], r['period'], r['game_date'], r['espn_id'], r['playerId'], r['pick'], r['line'])
sbm={sk(r) for r in sb}
news=[]
for r in sa:
    if r['model'] not in ('saves','saves_bc') or r['period']!='forward':
        continue
    if sk(r) not in sbm and (r.get('pick_result') or '').strip() not in ('','PENDING','pending'):
        news.append(r)

print('SHADOW TEAMS')
missing=set()
for r in sorted(news, key=lambda r: (r['game_date'], r['game'], r['player'], r['model'])):
    teams=sorted({t for t,g in by.get(r['player'], set())})
    same=[t for t,g in by.get(r['player'], set()) if g==r['game']]
    print(r['game_date'], r['player'], 'teams', teams, 'samegame', sorted(set(same)), '|', r['game'], r['model'], r['pick'], r['line'], r['pick_price'], r['pick_result'])
    if not teams:
        missing.add(r['player'])
print('missing', sorted(missing))

# actual saves? check goalie stats files
print('--- pregame actuals for newly graded already known ---')

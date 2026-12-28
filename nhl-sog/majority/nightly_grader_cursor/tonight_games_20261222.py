import csv
from collections import defaultdict

rows=list(csv.DictReader(open('/workspace/nhl-sog/majority/graded_sides.csv')))
tonight=[r for r in rows if r['date']=='20261222' and int(float(r['agrees_n']))>=5]
by=defaultdict(list)
for r in tonight:
    by[r['game']].append(r)
for g, rs in by.items():
    w=sum(1 for r in rs if r['result']=='W')
    l=sum(1 for r in rs if r['result']=='L')
    u=sum(float(r['units']) for r in rs)
    print(f"{g}: {w}-{l}, {u:+.2f}u, n={len(rs)}")
print('tonight units', sum(float(r['units']) for r in tonight))

pre=list(csv.DictReader(open('/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv')))
bef=list(csv.DictReader(open('/workspace/nhl-sog/majority/nightly_grader_cursor/saves_pregame.before_20261222.csv')))
def k(r):
    return (r['game_date_et'], r['espn_id'], r['playerId'], r['model'], r['pick'], r['line'])
bm={k(r):r for r in bef}
newly=[]
for r in pre:
    prev=bm.get(k(r))
    pr=(prev.get('result') or '').strip() if prev else ''
    ar=(r.get('result') or '').strip()
    if prev is not None and pr in ('','PENDING','pending') and ar not in ('','PENDING','pending'):
        newly.append(r)
for model in ('saves','saves_bc'):
    rs=[r for r in newly if r['model']==model]
    w=sum(1 for r in rs if r['result']=='win')
    l=sum(1 for r in rs if r['result']=='loss')
    print('pregame newly', model, f'{w}-{l}', 'n', len(rs), 'inband', sum(1 for r in rs if str(r['in_band']).lower()=='true'))

sa=list(csv.DictReader(open('/workspace/nhl-sog/models_extra/shadow/forward_picks.csv')))
sb=list(csv.DictReader(open('/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv')))
def sk(r):
    return (r['model'], r['period'], r['game_date'], r['espn_id'], r['playerId'], r['pick'], r['line'])
sbm={sk(r) for r in sb}
news=[r for r in sa if r['model'] in ('saves','saves_bc') and r['period']=='forward' and sk(r) not in sbm]
for model in ('saves','saves_bc'):
    rs=[r for r in news if r['model']==model]
    w=sum(1 for r in rs if r['pick_result']=='win')
    l=sum(1 for r in rs if r['pick_result']=='loss')
    other=set(r['pick_result'] for r in rs)-{'win','loss'}
    prices=[float(r['pick_price']) for r in rs]
    out=[p for p in prices if p < -150]
    print('shadow newly', model, f'{w}-{l}', 'n', len(rs), 'other', other, 'outside', out)

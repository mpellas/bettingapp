import csv
from collections import Counter, defaultdict

def load(p):
    return list(csv.DictReader(open(p)))

b=load('/workspace/nhl-sog/majority/nightly_grader_cursor/saves_pregame.before_20261222.csv')
a=load('/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv')

def k(r):
    return (r['game_date_et'], r['espn_id'], r['playerId'], r['model'], r['pick'], r['line'])
bm={k(r):r for r in b}
print('PREGAME NEWLY GRADED')
for r in a:
    prev=bm.get(k(r))
    pr=(prev.get('result') or '').strip() if prev else ''
    ar=(r.get('result') or '').strip()
    if prev is None or (pr in ('','PENDING','pending') and ar not in ('','PENDING','pending')) or (prev is not None and pr!=ar and ar not in ('','PENDING')):
        print(' | '.join([
            r['game_date_et'], r['player'], r['team'], r['opp'], r['game'], r['home_away'],
            r['pick'], r['line'], r['pick_price'], r['model'], r['starter_status'],
            r['result'], r['actual_saves'], r['units'], r['in_band'], r['label']
        ]))

print('\nPREGAME CUMULATIVE IN BAND')
for model in ('saves','saves_bc'):
    rows=[r for r in a if r['model']==model]
    decided=[r for r in rows if r['result'] in ('win','loss')]
    inb=[r for r in decided if str(r['in_band']).lower() in ('true','1','yes')]
    def wl(rs):
        w=sum(1 for r in rs if r['result']=='win')
        l=sum(1 for r in rs if r['result']=='loss')
        u=sum(float(r['units']) for r in rs if r['units'] not in ('',None))
        return w,l,u,len(rs)
    print(model, 'all decided', wl(decided), 'inband', wl(inb), 'results', Counter(r['result'] for r in rows), 'starter', Counter((r['starter_status'], r['result'], r['in_band']) for r in rows))
    for st in sorted(set(r['starter_status'] for r in rows)):
        sub=[r for r in inb if r['starter_status']==st]
        print('  ', st, wl(sub), 'void', sum(1 for r in rows if r['starter_status']==st and r['result']=='VOID_dnp'))

sb=load('/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv')
sa=load('/workspace/nhl-sog/models_extra/shadow/forward_picks.csv')
def sk(r):
    return (r['model'], r['period'], r['game_date'], r['espn_id'], r['playerId'], r['pick'], r['line'])
sbm={sk(r):r for r in sb}
print('\nSHADOW NEWLY GRADED saves/saves_bc forward')
news=[]
for r in sa:
    if r['model'] not in ('saves','saves_bc') or r['period']!='forward':
        continue
    prev=sbm.get(sk(r))
    ar=(r.get('pick_result') or '').strip()
    if prev is None:
        if ar not in ('','PENDING','pending'):
            news.append(r)
    else:
        pr=(prev.get('pick_result') or '').strip()
        if pr in ('','PENDING','pending') and ar not in ('','PENDING','pending'):
            news.append(r)
print('count', len(news))
for r in sorted(news, key=lambda r: (r['game_date'], r['game'], r['player'], r['model'])):
    print(' | '.join([r['game_date'], r['player'], r['game'], r['pick'], r['line'], r['pick_price'], r['model'], r['pick_result'], r.get('written_before_start','')]))

print('\nnew shadow models/periods', Counter((r['model'], r['period']) for r in sa if sk(r) not in sbm))

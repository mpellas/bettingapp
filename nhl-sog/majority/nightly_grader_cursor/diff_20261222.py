import csv
from collections import Counter

def load(p):
    return list(csv.DictReader(open(p)))

b=load('/workspace/nhl-sog/majority/nightly_grader_cursor/graded_sides.before_20261222.csv')
a=load('/workspace/nhl-sog/majority/graded_sides.csv')

def k(r):
    return (r['date'], r['list_id'], r['gameId'], r['nhl_id'], r['side'], r['line'], r['player'])

bm={k(r):r for r in b}
am={k(r):r for r in a}
new=[am[x] for x in am if x not in bm]
missing=[bm[x] for x in bm if x not in am]
changed=[]
for x in am:
    if x in bm:
        diffs=[]
        for c in a[0]:
            if bm[x].get(c)!=am[x].get(c):
                diffs.append((c, bm[x].get(c), am[x].get(c)))
        if diffs:
            changed.append((am[x], diffs))
print('new', len(new), 'missing', len(missing), 'changed', len(changed))
print('new by date', Counter(r['date'] for r in new))
print('new by agrees', Counter(r['agrees_n'] for r in new))
print('new results', Counter(r['result'] for r in new))

def n5(r):
    try:
        return int(float(r['agrees_n']))>=5
    except:
        return False
print('new 5+', sum(1 for r in new if n5(r)))
print('--- NEW 5+ ---')
for r in sorted([r for r in new if n5(r)], key=lambda r: (r['game'], r['player'])):
    print('|'.join([r['date'], r['list_id'], r['game'], r['player'], r['side'], r['line'], r['agrees_n'], r['result'], r['actual'], str(r['price']), r['price_source'], r['in_band'], r['units'], r['flags'], r['clean'], r['pos'], r['game_sides_5p'], r['dk_price'], r['fliff_price']]))
print('--- CHANGED ---')
for r, diffs in changed:
    print(r['date'], r['player'], r['side'], r['line'], r['agrees_n'], r['game'], diffs)
print('--- MISSING ---')
for r in missing:
    print(r['date'], r['player'], r['side'], r['line'])

for label, before, after in [
 ('pregame','/workspace/nhl-sog/majority/nightly_grader_cursor/saves_pregame.before_20261222.csv','/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv'),
 ('shadow','/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv','/workspace/nhl-sog/models_extra/shadow/forward_picks.csv'),
]:
    bb=load(before)
    aa=load(after)
    print('====', label, 'before', len(bb), 'after', len(aa))
    print('cols', list(aa[0].keys()))

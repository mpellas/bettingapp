import csv
from collections import Counter

def load(p):
    return list(csv.DictReader(open(p)))

def diff(label, before, after, keycols, watch):
    b=load(before); a=load(after)
    def k(r):
        return tuple(r.get(c,'') for c in keycols)
    bm={k(r):r for r in b}
    am={k(r):r for r in a}
    new=[am[x] for x in am if x not in bm]
    missing=[x for x in bm if x not in am]
    changed=[]
    for x in am:
        if x in bm and bm[x]!=am[x]:
            diffs=[(c, bm[x].get(c), am[x].get(c)) for c in a[0] if bm[x].get(c)!=am[x].get(c)]
            changed.append((am[x], diffs))
    print('====', label, 'new', len(new), 'missing', len(missing), 'changed', len(changed))
    print('new models', Counter((r.get('model'), r.get('period',''), r.get('game_date') or r.get('game_date_et') or r.get('date')) for r in new))
    print('--- new rows ---')
    for r in new:
        print(' | '.join(f"{c}={r.get(c,'')}" for c in watch))
    print('--- changed ---')
    for r, diffs in changed:
        ident=' | '.join(f"{c}={r.get(c,'')}" for c in keycols)
        print(ident, diffs)

diff('pregame',
 '/workspace/nhl-sog/majority/nightly_grader_cursor/saves_pregame.before_20261222.csv',
 '/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv',
 ['game_date_et','espn_id','playerId','model','pick','line'],
 ['game_date_et','player','team','opp','game','pick','line','pick_price','model','starter_status','result','actual_saves','units','in_band','graded_utc'])

diff('shadow',
 '/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv',
 '/workspace/nhl-sog/models_extra/shadow/forward_picks.csv',
 ['model','period','game_date','espn_id','playerId','pick','line'],
 ['model','period','game_date','player','game','pick','line','pick_price','pick_result','first_scored_utc','updated_utc'])

# Clarke units/result
b=load('/workspace/nhl-sog/majority/nightly_grader_cursor/graded_sides.before_20261222.csv')
a=load('/workspace/nhl-sog/majority/graded_sides.csv')
print('--- Clarke ---')
for label, rows in [('before', b), ('after', a)]:
    for r in rows:
        if r['player']=='Brandt Clarke' and r['date']=='20261220':
            print(label, r['player'], r['side'], r['line'], r['agrees_n'], r['result'], r['actual'], r['units'], r['price'], r['game'])

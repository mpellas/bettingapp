import csv
from collections import Counter

def load(p):
    return list(csv.DictReader(open(p)))

def summarize(label, before, after, keycols, datecol, rescol):
    b=load(before); a=load(after)
    def k(r):
        return tuple(r.get(c,'') for c in keycols)
    bm={k(r):r for r in b}
    newly=[]
    for r in a:
        prev=bm.get(k(r))
        if prev is None:
            if (r.get(rescol) or '').strip() not in ('', 'PENDING', 'pending'):
                newly.append(('newrow', r))
        else:
            pr=(prev.get(rescol) or '').strip()
            ar=(r.get(rescol) or '').strip()
            if pr in ('', 'PENDING', 'pending') and ar not in ('', 'PENDING', 'pending'):
                newly.append(('graded', r))
            elif pr != ar:
                newly.append(('result_changed', r))
    print('====', label, 'newly', len(newly))
    print(Counter((kind, r.get('model'), r.get('period',''), r.get(datecol), r.get(rescol)) for kind,r in newly))
    dates=Counter((r.get(datecol), r.get(rescol) or 'blank') for r in a if r.get('model') in ('saves','saves_bc') and (label!='shadow' or r.get('period')=='forward'))
    print('all saves by date/result:')
    for item in sorted(dates.items()):
        print(' ', item)
    pend=[r for r in a if (r.get(rescol) or '').strip() in ('', 'PENDING', 'pending') and r.get('model') in ('saves','saves_bc')]
    print('pending saves rows', len(pend), Counter((r.get(datecol), r.get('model')) for r in pend))

summarize('pregame',
 '/workspace/nhl-sog/majority/nightly_grader_cursor/saves_pregame.before_20261222.csv',
 '/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv',
 ['game_date_et','espn_id','playerId','model','pick','line'],
 'game_date_et', 'result')

summarize('shadow',
 '/workspace/nhl-sog/majority/nightly_grader_cursor/shadow_forward.before_20261222.csv',
 '/workspace/nhl-sog/models_extra/shadow/forward_picks.csv',
 ['model','period','game_date','espn_id','playerId','pick','line'],
 'game_date', 'pick_result')

"""Read-only research fetch: ESPN public odds feed (DraftKings provider 100) open/close game totals incl. juice.
Writes only under total_test/espn_odds/. Polite 0.5 s between calls."""
import json, glob, os, time, urllib.request, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'espn_odds')
evs = set()
for f in glob.glob('/workspace/nhl-sog/graded/2*.csv'):
    if '.bak' in f: continue
    evs |= set(pd.read_csv(f, usecols=['event']).event.astype(str))
for f in glob.glob('/workspace/nhl-sog/captures/*/gamelines/*.json'):
    evs.add(str(json.load(open(f))['event']))
ev = pd.read_csv('/tmp/ev.csv', dtype={'event': str})
todo = sorted(evs)
print('events', len(todo), flush=True)
for i, e in enumerate(todo):
    p = os.path.join(OUT, f'{e}.json')
    if os.path.exists(p): continue
    u = f'https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/{e}/competitions/{e}/odds'
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as h:
                d = json.load(h)
            json.dump(d, open(p, 'w')); break
        except Exception as ex:
            print('retry', e, ex, flush=True); time.sleep(2 + 3 * k)
    time.sleep(0.5)
    if i % 50 == 0: print(i, e, flush=True)
print('done')

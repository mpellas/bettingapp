import csv, os, shutil
from pathlib import Path

base = Path('/workspace/nhl-sog')
ledger = base / 'shadow/card_puck_edge_only/forward.csv'
graded = base / 'extra_markets/graded/nhl_puckline.csv'

with graded.open(newline='') as f:
    games = {(r['event'], r['team'], float(r['line'])): r for r in csv.DictReader(f)}
with ledger.open(newline='') as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)

changed = False
for r in rows:
    if r['result']:
        continue
    g = games.get((r['event'], r['team'], float(r['line'])))
    if not g or g['result'] not in ('win', 'loss', 'push'):
        continue
    price = float(r['price'])
    r['result'] = g['result']
    if g['result'] == 'win':
        units = price / 100 if price > 0 else 100 / abs(price)
    elif g['result'] == 'loss':
        units = -1.0
    else:
        units = 0.0
    r['units'] = str(units)
    changed = True

if changed:
    backup = ledger.with_name('forward.csv.bak_latest_grading')
    shutil.copy2(ledger, backup)
    tmp = ledger.with_suffix('.tmp')
    with tmp.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, ledger)

for label, subset in [('today', [r for r in rows if r['list_id'].startswith(__import__('datetime').datetime.now().strftime('%Y%m%d'))]), ('all', rows)]:
    done = [r for r in subset if r['result'] in ('win', 'loss', 'push')]
    print(label, 'wins', sum(r['result']=='win' for r in done), 'losses', sum(r['result']=='loss' for r in done),
          'pushes', sum(r['result']=='push' for r in done),
          'units', round(sum(float(r['units']) for r in done), 4), 'pending', len(subset)-len(done))

picks = base / 'models_extra/puckline/forward_picks.csv'
with picks.open(newline='') as f:
    old = list(csv.DictReader(f))
for label, subset in [('paper all', old), ('paper underdog', [r for r in old if float(r['line']) == 1.5])]:
    done = [r for r in subset if r['result'] in ('win','loss','push')]
    print(label, 'wins', sum(r['result']=='win' for r in done), 'losses', sum(r['result']=='loss' for r in done),
          'units', round(sum(float(r['units']) for r in done),4), 'pending', len(subset)-len(done))

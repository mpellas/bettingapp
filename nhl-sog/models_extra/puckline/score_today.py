"""Forward puckline paper picks. Usage: score_today.py YYYYMMDD [--asof ISO_UTC] [--out DIR] [--dry]
PAPER ONLY. For PT date YYYYMMDD: games not yet started (puck drop after now), latest captured DK puckline snapshot
captured before puck drop, frozen model, rules in RULES.md. Writes forward_picks.csv (picks only, never rewritten)
and forward_evals.csv (every game evaluated, with all sides). A game's first valid evaluation is final.
--asof/--out are for testing only (simulated clock, alternate output dir)."""
import os, sys, glob, json, argparse, datetime as dt
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pl_lib as L

ap = argparse.ArgumentParser()
ap.add_argument('date'); ap.add_argument('--asof'); ap.add_argument('--out'); ap.add_argument('--dry', action='store_true')
a = ap.parse_args()
OUT = a.out or L.HERE
os.makedirs(OUT, exist_ok=True)
now = pd.Timestamp(a.asof, tz='UTC') if a.asof else pd.Timestamp.now(tz='UTC')
err = L.verify_frozen()
if err:
    sys.exit(f'puckline: {err}; nothing written')
d0 = dt.datetime.strptime(a.date, '%Y%m%d')
pt0 = pd.Timestamp(d0, tz='America/Los_Angeles').tz_convert('UTC')       # PT calendar day window
pt1 = pt0 + pd.Timedelta(days=1)

snaps = {}
for dd in (d0 - dt.timedelta(days=1), d0, d0 + dt.timedelta(days=1)):
    for f in glob.glob(os.path.join(L.ROOT, 'captures', dd.strftime('%Y%m%d'), 'gamelines', '*.json')):
        try:
            s = json.load(open(f))
        except Exception:
            continue
        if s.get('tag') not in ('D', 'C') or not s.get('puckline'):
            continue
        st = pd.Timestamp(s['start_utc'], tz='UTC') if not str(s['start_utc']).endswith('+00:00') else pd.Timestamp(s['start_utc'])
        if not (pt0 <= st < pt1):
            continue
        cap = pd.Timestamp(s['captured_utc'])
        if cap >= st or cap > now:
            continue                                   # only pregame snapshots, never future-dated
        pk = s['puckline']
        if not pk.get('home') or not pk.get('away'):
            continue
        s['_f'] = os.path.relpath(f, L.ROOT); s['_cap'] = cap; s['_st'] = st
        if s['event'] not in snaps or cap > snaps[s['event']]['_cap']:
            snaps[s['event']] = s
# every game in the PT day we can see (any snapshot, even post-start) to report refusals
seen = {}
for dd in (d0, d0 + dt.timedelta(days=1)):
    for f in glob.glob(os.path.join(L.ROOT, 'captures', dd.strftime('%Y%m%d'), 'gamelines', '*.json')):
        try:
            s = json.load(open(f)); st = pd.Timestamp(s['start_utc'], tz='UTC')
        except Exception:
            continue
        if pt0 <= st < pt1:
            seen[s['event']] = st
started = {e: st for e, st in seen.items() if st <= now}
todo = {e: s for e, s in snaps.items() if s['_st'] > now}

fp, fe = os.path.join(OUT, 'forward_picks.csv'), os.path.join(OUT, 'forward_evals.csv')
done = set()
for p in (fp, fe):
    if os.path.exists(p):
        done |= set(pd.read_csv(p, dtype={'event': str}).event)
todo = {e: s for e, s in todo.items() if e not in done}
msg = (f'puckline score_today {a.date}: {len(seen)} games seen, {len(started)} already started (refused), '
       f'{len(done & set(seen))} already evaluated')
if not todo:
    print(msg + '; 0 new games to score'); sys.exit(0)

# Dec 27, 2026: refresh once per day if this live pass runs before the morning update
# or the morning update did not run. Test runs never refresh data.
today_pt = pd.Timestamp.now(tz='America/Los_Angeles')
if not a.dry and not a.asof and not a.out and a.date == today_pt.strftime('%Y%m%d'):
    built_today = os.path.exists(L.TEAM_ALL) and pd.Timestamp(os.path.getmtime(L.TEAM_ALL), unit='s', tz='UTC').tz_convert('America/Los_Angeles').date() == today_pt.date()
    if not built_today:
        import subprocess
        try:
            r = subprocess.run([sys.executable, os.path.join(L.HERE, 'build_team_all.py')], cwd=L.ROOT, timeout=80)
            if r.returncode:
                print(f'puckline: data refresh failed (exit {r.returncode})')
        except subprocess.TimeoutExpired:
            print('puckline: data refresh timed out')
        # Use the actual time after refreshing so games that started meanwhile are not scored.
        now = pd.Timestamp.now(tz='UTC')
        started = {e: st for e, st in seen.items() if st <= now}
        todo = {e: s for e, s in todo.items() if s['_st'] > now}
        msg = (f'puckline score_today {a.date}: {len(seen)} games seen, {len(started)} already started (refused), '
               f'{len(done & set(seen))} already evaluated')
        if not todo:
            print(msg + '; 0 new games to score'); sys.exit(0)
    if not os.path.exists(L.TEAM_ALL):
        sys.exit('puckline: team data unavailable; nothing written')

feats, mh, ma = L.load_models()
# Neutral-site game matching (2026-12-25 #6): reconcile ESPN home/away against NHL API official home team via (date, frozenset({team_a, team_b}))
import requests as _req
_nhl_by_date = {}
for _s in todo.values():
    _ed = L.eastern_date(_s['start_utc'])
    if _ed not in _nhl_by_date:
        try:
            _nhl_by_date[_ed] = _req.get(f'https://api-web.nhle.com/v1/score/{_ed}', timeout=15).json().get('games', [])
        except Exception:
            _nhl_by_date[_ed] = []
for _e, _s in todo.items():
    _ed = L.eastern_date(_s['start_utc'])
    for _g in _nhl_by_date.get(_ed, []):
        _hn, _an = _g['homeTeam']['name']['default'], _g['awayTeam']['name']['default']
        if _hn in _s['away'] and _an in _s['home']:
            # ESPN flipped home/away vs NHL official designation; normalize to NHL official home/away
            _s['home'], _s['away'] = _s['away'], _s['home']
            _s['home_abbr'], _s['away_abbr'] = _s['away_abbr'], _s['home_abbr']
            if 'puckline' in _s and isinstance(_s['puckline'], dict):
                _s['puckline']['home'], _s['puckline']['away'] = _s['puckline']['away'], _s['puckline']['home']
            break
ups = [dict(key='EV' + e, date=L.eastern_date(s['start_utc']), home=s['home'], away=s['away']) for e, s in todo.items()]
try:
    g, nm, through = L.game_features(ups)
except KeyError as x:
    sys.exit(f'puckline: unknown team name {x}; nothing written')
if (pd.Timestamp(through) < pd.Timestamp(d0) - pd.Timedelta(days=3)):
    sys.exit(f'puckline: team data stale (through {through}); nothing written')
g = L.predict(g, feats, mh, ma).set_index('gameId')
written = now.isoformat(timespec='seconds')
picks, evals, skips = [], [], []
for e, s in todo.items():
    row = g.loc['EV' + e]
    if row.h_n_prior < 5 or row.a_n_prior < 5:
        skips.append(f'{s["name"]}: <5 prior games'); continue
    pk = s['puckline']
    recs, pick, why = L.evaluate(row, dict(home_price=pk['home'].get('american'), away_price=pk['away'].get('american'),
                                           home_line=pk['home'].get('line'), away_line=pk['away'].get('line')), None)
    if why:
        skips.append(f'{s["name"]}: {why}'); continue
    base = dict(label='FORWARD', written_utc=written, event=e, game=s['name'], start_utc=s['start_utc'],
                captured_utc=s['captured_utc'], minutes_to_start_at_capture=s.get('minutes_to_start'),
                written_before_start=bool(now < s['_st']), snapshot=s['_f'], data_through=str(through),
                mu_home=round(float(row.mu_home), 3), mu_away=round(float(row.mu_away), 3))
    ev = dict(base)
    for r in recs:
        for k in ('line', 'price', 'model_p', 'nv_p', 'edge'):
            ev[f"{r['side']}_{k}"] = round(r[k], 4)
    ev['pick'] = pick['side'] if pick else ''
    evals.append(ev)
    if pick:
        team = s['home_abbr'] if pick['side'] == 'home' else s['away_abbr']
        picks.append({**base, 'side': pick['side'], 'team': team, 'line': pick['line'], 'price': pick['price'],
                      'model_p': round(pick['model_p'], 4), 'nv_p': round(pick['nv_p'], 4),
                      'edge': round(pick['edge'], 4), 'result': 'PENDING', 'units': ''})
print(msg + f'; scored {len(evals)} new games, {len(picks)} paper picks, {len(skips)} skipped')
for x in skips:
    print('  skip', x)
for p in picks:
    print(f"  PAPER PICK {p['game']}: {p['team']} {p['line']:+} ({p['side']}) at {p['price']:+.0f}, model {p['model_p']:.3f} vs no-vig {p['nv_p']:.3f}, edge {p['edge']:+.3f}")
if a.dry:
    sys.exit(0)
for path, rows in ((fp, picks), (fe, evals)):
    if rows:
        new = pd.DataFrame(rows)
        old = pd.read_csv(path, dtype={'event': str}) if os.path.exists(path) else None
        pd.concat([old, new], ignore_index=True).to_csv(path, index=False) if old is not None else new.to_csv(path, index=False)

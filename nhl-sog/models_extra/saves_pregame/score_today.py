"""Pregame total-saves paper picks (models `saves` and `saves_bc`). PAPER ONLY. Rules: RULES.md.
Usage: score_today.py YYYYMMDD [--asof ISO_UTC] [--out DIR] [--dry] [--no-refresh] [--no-fetch]
                               [--no-starter-filter]   (the last one is for validation only; needs --out)
For the PT date: every game that has not started, has a captured DraftKings D snapshot (150-210 min window, same
price source as grade_shadow) taken before puck drop, and a goalie with a Total Saves O/U pair. The frozen saves
model + frozen selection rule score each goalie-line; the starter check only decides whether it is scored at all.
Writes forward_picks.csv (picks, one row per model), forward_evals.csv (every scored goalie-line, pick or not) and
skipped_log.csv (not scored, with reason). A scored goalie-game is final: never rewritten. No Fliff / Odds API calls."""
import os, sys, argparse, glob, json, datetime as dt
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_lib as L

ap = argparse.ArgumentParser()
ap.add_argument('date'); ap.add_argument('--asof'); ap.add_argument('--out'); ap.add_argument('--dry', action='store_true')
ap.add_argument('--no-refresh', action='store_true'); ap.add_argument('--no-fetch', action='store_true')
ap.add_argument('--no-starter-filter', action='store_true')
ap.add_argument('--starter-log', help='alternate goalie_log.csv (test only)')
ap.add_argument('--replay', action='store_true', help='test only (needs --out): use only stats dated before each game date')
a = ap.parse_args()
OUT = a.out or L.HERE
if (a.no_starter_filter or a.replay or a.starter_log) and not a.out:
    sys.exit('--no-starter-filter / --replay / --starter-log are test-only and require --out (scratch dir)')
os.makedirs(OUT, exist_ok=True)
now = pd.Timestamp(a.asof, tz='UTC') if a.asof else pd.Timestamp.now(tz='UTC')
err = L.verify_frozen()
if err:
    sys.exit(f'saves pregame: {err}; nothing written')
pt0 = pd.Timestamp(dt.datetime.strptime(a.date, '%Y%m%d'), tz='America/Los_Angeles').tz_convert('UTC')
pt1 = pt0 + pd.Timedelta(days=1)
date_pt = pt0.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')

# 1. latest D snapshot per game (captured before puck drop and before now)
snaps, seen, started = {}, {}, set()
for off in (-1, 0, 1):
    d = (pt0.tz_convert('UTC') + pd.Timedelta(days=off)).strftime('%Y%m%d')
    for f in sorted(glob.glob(os.path.join(L.ROOT, 'captures', d, 'extra', '*.json'))):
        s = L.gx.load_json(f)
        if not s or s.get('tag') != 'D' or not s.get('start_utc'):
            continue
        st = pd.Timestamp(s['start_utc']); cap = pd.Timestamp(s['captured_utc'])
        if not (pt0 <= st < pt1) or cap >= st or cap > now:
            continue
        seen[s['event']] = st
        if s['event'] not in snaps or cap > pd.Timestamp(snaps[s['event']]['captured_utc']):
            s['_f'] = os.path.relpath(f, L.ROOT); snaps[s['event']] = s
for e, s in list(snaps.items()):
    if pd.Timestamp(s['start_utc']) <= now:
        started.add(e)
todo = {e: s for e, s in snaps.items() if e not in started}

fe, fp, fs = (os.path.join(OUT, n) for n in ('forward_evals.csv', 'forward_picks.csv', 'skipped_log.csv'))
done = set()
if os.path.exists(fe):
    dd = pd.read_csv(fe, dtype={'event': str, 'espn_id': str}); done = set(zip(dd.event, dd.espn_id))
msg = (f'saves pregame score_today {a.date}: {len(snaps)} games with a D snapshot, {len(started)} already started '
       f'(refused), {len(done)} goalie-games already scored')
if not todo:
    print(msg + '; 0 games to score'); sys.exit(0)

# 2. fresh 2026 NHL stats (free), same incremental refresh grade_shadow uses; refuse stale data
through = None
if not a.no_refresh and not a.replay:
    try:
        through = str(L.gs.refresh_forward(dt.date.today()))
    except Exception as x:
        print(f'  stats refresh failed ({type(x).__name__}: {x}); using cached data')
g_all = pd.read_pickle(L.GOALIE_ALL)
through = str(g_all.gameDate.max())
need = (pt0.tz_convert('America/New_York').date() - dt.timedelta(days=2)).isoformat()
if through < need and not a.replay:
    sys.exit(f'saves pregame: goalie stats stale (through {through}, need >= {need}); nothing written')

# 3. goalie -> team / opponent, placeholders for the frozen feature code
team_all = pd.read_pickle(L.TEAM_ALL)
nm = {L.norm(n): ab for n, ab in team_all.drop_duplicates('teamFullName')[['teamFullName', 'teamAbbrev']].values}
last_team = g_all.sort_values('gameDate').groupby('playerId').teamAbbrev.last().to_dict()
cand = L.graded_like(todo, {})
if cand.empty:
    print(msg + '; no Total Saves O/U in the D snapshots'); sys.exit(0)
skips, ups, meta = [], [], {}
ev_names = {e: (s['home'], s['away']) for e, s in todo.items()}
for (ev, aid), grp in cand.groupby(['event', 'espn_id']):
    r0 = grp.iloc[0]; hn, an = ev_names[ev]
    base = dict(event=ev, espn_id=aid, player=r0.player, game=r0.game)
    if (ev, aid) in done:
        continue
    try:
        home, away = nm[L.norm(hn)], nm[L.norm(an)]
    except KeyError as x:
        skips.append({**base, 'reason': f'unknown team name {x}'}); continue
    if pd.isna(r0.playerId):
        skips.append({**base, 'reason': 'no NHL id for goalie'}); continue
    tm = last_team.get(int(r0.playerId))
    if tm not in (home, away):
        skips.append({**base, 'reason': f'goalie last team {tm} not in game {away}@{home}'}); continue
    opp = away if tm == home else home
    key = int(ev) % 10_000_000
    ups.append(dict(playerId=int(r0.playerId), team=tm, opp=opp, home=(tm == home), date=r0.game_date, key=key, name=r0.player))
    meta[(ev, aid)] = dict(playerId=int(r0.playerId), team=tm, opp=opp, home_away='H' if tm == home else 'A', key=key)

# 4. starter info (never guessed silently)
rows_log, snap_pt, src_note = pd.DataFrame(), None, ''
if not a.no_starter_filter:
    log_csv = a.starter_log or os.path.join(OUT, 'goalie_snap', 'goalie_log.csv')
    if not a.no_fetch and not a.starter_log:
        ok, m = L.fetch_starter_snapshot(date_pt, os.path.join(OUT, 'goalie_snap'))
        src_note = 'fresh Daily Faceoff + GameDay Tweets snapshot' if ok else f'fresh snapshot FAILED ({m[0] if m else ""})'
    rows_log, snap_pt = L.latest_rows(log_csv, date_pt, now if a.asof else None)
    if not len(rows_log):
        rows_log, snap_pt = L.latest_rows(L.GOALIE_LOG_CSV, date_pt, now if a.asof else None)
        src_note += ' ; fell back to the Tester2 goalie_log.csv'
        if snap_pt:     # fallback must be fresh enough: projections older than 6 h are not trusted
            age = now - pd.Timestamp(snap_pt.replace(' PT', ''), tz='America/Los_Angeles').tz_convert('UTC')
            if age > pd.Timedelta(hours=6):
                rows_log = rows_log.iloc[0:0]; src_note += f' (snapshot {snap_pt} is {age} old: unusable)'

ok_ups = []
for u in ups:
    k = next(kk for kk, m_ in meta.items() if m_['key'] == u['key'] and m_['playerId'] == u['playerId'])
    base = dict(event=k[0], espn_id=k[1], player=u['name'], game=cand[cand.event == k[0]].game.iloc[0])
    if a.no_starter_filter:
        meta[k].update(starter_status='not_checked', starter_detail='', starter_snapshot_pt=''); ok_ups.append(u); continue
    ok, status, why, det = L.starter_decision(u['name'], u['team'], rows_log)
    if ok:
        meta[k].update(starter_status=status, starter_detail=det, starter_snapshot_pt=snap_pt or ''); ok_ups.append(u)
    else:
        skips.append({**base, 'reason': f'starter: {why}', 'detail': det})
if not ok_ups:
    print(msg + f'; {len(skips)} skipped'); [print('  skip', x['player'], '-', x['reason'], x.get('detail', '')) for x in skips]
    if skips and not a.dry:
        w = pd.Timestamp.now(tz='UTC').isoformat(timespec='seconds')
        new = pd.DataFrame([{**x, 'checked_utc': w, 'date_pt': date_pt} for x in skips])
        new.to_csv(fs, mode='a', header=not os.path.exists(fs), index=False)
    sys.exit(0)

# 5. model + frozen selection rule
svs, bcs, thr = [], [], []
for dd in sorted({u['date'] for u in ok_ups}):
    _sv, _bc, _k, _thr = L.build_predictions([u for u in ok_ups if u['date'] == dd], cutoff=dd if a.replay else None)
    svs.append(_sv); bcs.append(_bc); thr.append(_thr)
sv, bc, data_through = pd.concat(svs, ignore_index=True), pd.concat(bcs, ignore_index=True), max(thr)
ok_keys = {kk for kk in meta if 'starter_status' in meta[kk]}
ok_graded = cand[[(e, i) in ok_keys for e, i in zip(cand.event, cand.espn_id)]]
written = now.isoformat(timespec='seconds') if a.asof else pd.Timestamp.now(tz='UTC').isoformat(timespec='seconds')
evals, picks = [], []
res = {}
for model, pred in (('saves', sv), ('saves_bc', bc)):
    res[model] = L.select(pred, ok_graded)
mu_of = {('saves', int(r.playerId)): r.mu for r in sv.itertuples() if r.gameId >= L.PH_BASE}
mu_of.update({('saves_bc', int(r.playerId)): r.mu for r in bc.itertuples() if r.gameId >= L.PH_BASE})
for (ev, aid), m_ in meta.items():
    if 'starter_status' not in m_:
        continue
    s = todo[ev]; grp = ok_graded[(ok_graded.event == ev) & (ok_graded.espn_id == aid)]
    if grp.empty:
        continue
    base = dict(label='FORWARD', scored_utc=written, event=ev, game=s['name'], start_utc=s['start_utc'],
                game_date_et=grp.game_date.iloc[0], espn_id=aid, playerId=m_['playerId'], player=grp.player.iloc[0],
                team=m_['team'], opp=m_['opp'], home_away=m_['home_away'],
                written_before_start=bool(now < pd.Timestamp(s['start_utc'])), snapshot=s['_f'],
                snapshot_captured_utc=s['captured_utc'], minutes_to_start_at_capture=s.get('minutes_to_start'),
                data_through=data_through, starter_status=m_['starter_status'], starter_snapshot_pt=m_['starter_snapshot_pt'],
                starter_sources=m_['starter_detail'])
    for line in sorted(grp.line.unique()):
        ev_row = dict(base, line=line)
        for model in ('saves', 'saves_bc'):
            pr = res[model]
            pr = pr[(pr.event == ev) & (pr.espn_id == aid) & (pr.line == line)] if len(pr) else pr
            ev_row[f'{model}_mu'] = round(float(mu_of[(model, m_['playerId'])]), 3) if (model, m_['playerId']) in mu_of else ''
            if len(pr) and pd.notna(pr.iloc[0].pick):
                p = pr.iloc[0]
                ev_row[f'{model}_pick'] = p.pick
                picks.append(dict(base, model=model, line=line, pick=p.pick, pick_price=float(p.pick_price),
                                  pick_edge=round(float(p.pick_edge), 4), p_over=round(float(p.p_over), 4),
                                  mu=ev_row[f'{model}_mu'], over_price=p.over_D, under_price=p.under_D,
                                  in_band=bool(L.in_band(p.pick_price)), result='PENDING', actual_saves='', units=''))
            else:
                ev_row[f'{model}_pick'] = ''
        evals.append(ev_row)
print(msg + f'; scored {len(evals)} goalie-lines, {len(picks)} paper sides, {len(skips)} not scored ({src_note.strip()})')
for x in skips:
    print('  skip', x['player'], '-', x['reason'], x.get('detail', ''))
for p in picks:
    tag = '' if p['in_band'] else ' [OUT OF BAND: logged, not counted]'
    print(f"  PAPER SIDE [{p['model']}] {p['player']} ({p['team']}) {p['pick'].upper()} {p['line']} saves, {p['game']}, "
          f"price {p['pick_price']:+.0f}, edge {p['pick_edge']:+.3f}, starter {p['starter_status']}{tag}")
if a.dry:
    sys.exit(0)
w = written
for path, rows in ((fe, evals), (fp, picks)):
    if rows:
        new = pd.DataFrame(rows)
        new.to_csv(path, mode='a', header=not os.path.exists(path), index=False)
if skips:
    new = pd.DataFrame([{**x, 'checked_utc': w, 'date_pt': date_pt} for x in skips])
    new.to_csv(fs, mode='a', header=not os.path.exists(fs), index=False)

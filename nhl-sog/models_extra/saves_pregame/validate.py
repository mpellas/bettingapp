"""Validation (not part of the frozen scorer): does the pregame code pick the same sides grade_shadow did?
For each ET game date from 2026-11-23, rebuild the saves/saves_bc picks with ONLY data dated before that date plus
placeholder rows (what the pregame scorer sees), using each game's latest D snapshot, starter filter OFF, and compare
with models_extra/shadow/forward_picks.csv. Writes only to a scratch dir. Usage: validate.py [SCRATCH_DIR]"""
import os, sys, glob
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_lib as L

OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/saves_pregame_validate'
os.makedirs(OUT, exist_ok=True)
led = pd.read_csv(os.path.join(L.XDIR, 'shadow', 'forward_picks.csv'), dtype={'event': str, 'espn_id': str})
led = led[led.model.isin(['saves', 'saves_bc'])]
g_all = pd.read_pickle(L.GOALIE_ALL)
team_all = pd.read_pickle(L.TEAM_ALL)
nm = {L.norm(n): ab for n, ab in team_all.drop_duplicates('teamFullName')[['teamFullName', 'teamAbbrev']].values}
# latest D snapshot per event
snaps = {}
for f in sorted(glob.glob(os.path.join(L.ROOT, 'captures', '2*', 'extra', '*.json'))):
    s = L.gx.load_json(f)
    if not s or s.get('tag') != 'D':
        continue
    if L.eastern_date(s["start_utc"]) < "2026-11-23":
        continue
    if s['event'] not in snaps or s['captured_utc'] > snaps[s['event']]['captured_utc']:
        snaps[s['event']] = s
print('events with a D snapshot since 2026-11-23:', len(snaps))
out = []
by_date = {}
for e, s in snaps.items():
    by_date.setdefault(L.eastern_date(s['start_utc']), {})[e] = s
for d in sorted(by_date):
    cand = L.graded_like(by_date[d], {})
    if cand.empty:
        continue
    ups, meta = [], {}
    for (ev, aid), grp in cand.groupby(['event', 'espn_id']):
        r0 = grp.iloc[0]; s = by_date[d][ev]
        try:
            home, away = nm[L.norm(s['home'])], nm[L.norm(s['away'])]
        except KeyError:
            continue
        if pd.isna(r0.playerId):
            continue
        prior = g_all[(g_all.playerId == int(r0.playerId)) & (g_all.gameDate < d)].sort_values('gameDate')
        if not len(prior):
            continue
        tm = prior.teamAbbrev.iloc[-1]          # last team BEFORE this game (what pregame knows)
        if tm not in (home, away):
            continue
        opp = away if tm == home else home
        ups.append(dict(playerId=int(r0.playerId), team=tm, opp=opp, home=(tm == home), date=d, key=int(ev) % 10_000_000, name=r0.player))
    if not ups:
        continue
    sv, bc, k, thr = L.build_predictions(ups, cutoff=d)
    for model, pred in (('saves', sv), ('saves_bc', bc)):
        pr = L.select(pred, cand)
        if len(pr):
            pr = pr[pr.pick.notna()].copy(); pr['model'] = model; pr['d'] = d
            out.append(pr)
mine = pd.concat(out, ignore_index=True)
mine = mine.rename(columns={'pick': 'my_pick', 'pick_price': 'my_price', 'pick_edge': 'my_edge', 'p_over': 'my_p_over'})
mine['event'] = mine.event.astype(str); mine['espn_id'] = mine.espn_id.astype(str)
cols = ['model', 'event', 'espn_id', 'line']
m = mine[cols + ['d', 'player', 'my_pick', 'my_price', 'my_edge', 'my_p_over']].merge(
    led[cols + ['pick', 'pick_price', 'pick_edge', 'p_over', 'pick_result', 'game_date']], on=cols, how='outer', indicator='src')
m.to_csv(os.path.join(OUT, 'compare.csv'), index=False)
lines = []
for model in ('saves', 'saves_bc'):
    x = m[m.model == model]
    both = x[x.src == 'both']
    same = both[(both.my_pick == both.pick) & (both.my_price == both.pick_price)]
    pdiff = (both.my_p_over - both.p_over).abs()
    lines.append(f'{model}: ledger sides {int((x.src != "left_only").sum())}; mine {int((x.src != "right_only").sum())}; '
                 f'both {len(both)}; same side+price {len(same)} ({len(same)/max(len(both),1):.1%}); '
                 f'only in ledger {int((x.src=="right_only").sum())}; only in mine {int((x.src=="left_only").sum())}; '
                 f'max |p_over diff| {pdiff.max():.4f}; mean {pdiff.mean():.5f}')
    for r in x[x.src != 'both'].itertuples():
        lines.append(f'   {r.src} {r.player if isinstance(r.player,str) else ""} {r.event} {r.line} mine={r.my_pick} ledger={r.pick}')
print('\n'.join(lines))
open(os.path.join(OUT, 'validation_summary.txt'), 'w').write('\n'.join(lines) + '\n')

# ---- part 2: how does the starter rule behave on the dates Tester2's log covers? (mine = every pregame side, filter OFF)
lg = pd.read_csv(L.GOALIE_LOG_CSV, dtype=str).fillna('')
rows = []
for r in mine.drop_duplicates(['model', 'event', 'espn_id', 'line']).itertuples():
    if r.model != 'saves':
        continue
    d_et = r.d
    s = snaps[r.event]
    start_pt = pd.Timestamp(s['start_utc']).tz_convert('America/Los_Angeles')
    date_pt = start_pt.strftime('%Y-%m-%d')
    x = lg[(lg.game_date == date_pt) & (pd.to_datetime(lg.snapshot_time_pt.str.replace(' PT', '')) <= start_pt.tz_localize(None))]
    if not len(x):
        continue
    x = x[x.snapshot_time_pt == x.snapshot_time_pt.max()]
    tm = [u for u in [None]]  # team via goalie's last team before the game
    prior = g_all[(g_all.playerId == int(r.playerId)) & (g_all.gameDate < d_et)].sort_values('gameDate')
    team = prior.teamAbbrev.iloc[-1]
    ok, st, why, det = L.starter_decision(r.player, team, x)
    act = g_all[(g_all.playerId == int(r.playerId)) & (g_all.gameDate == d_et)]
    played = len(act) > 0
    started = bool(played and act.gamesStarted.iloc[0] >= 1)
    rows.append(dict(date=date_pt, player=r.player, team=team, scored=ok, status=st, reason=why, played=played, started=started))
rr = pd.DataFrame(rows)
rr.to_csv(os.path.join(OUT, 'starter_rule_check.csv'), index=False)
t = ['starter rule check on Tester2-log dates (%s to %s), saves model sides with filter OFF: %d' % (rr.date.min(), rr.date.max(), len(rr))]
if len(rr):
    sc = rr[rr.scored]
    t.append(f'  scored by rule: {len(sc)} (confirmed {int((sc.status=="confirmed").sum())}, projected {int((sc.status=="projected").sum())}); '
             f'of those, actually started {int(sc.started.sum())}, played {int(sc.played.sum())}')
    sk = rr[~rr.scored]
    t.append(f'  skipped by rule: {len(sk)}; of those, actually started {int(sk.started.sum())}, did not play {int((~sk.played).sum())}')
    t.append('  skip reasons: ' + str(sk.reason.value_counts().to_dict()))
    for st in ('confirmed', 'projected'):
        z = sc[sc.status == st]
        if len(z):
            t.append(f'  {st}: {len(z)} scored, {int(z.started.sum())} started ({z.started.mean():.0%})')
    nos = rr[~rr.started]
    t.append(f'  all sides on goalies who did NOT start (filter off): {len(nos)}; rule scored {int(nos.scored.sum())} of them, skipped {int((~nos.scored).sum())}')
print('\n'.join(t))
open(os.path.join(OUT, 'validation_summary.txt'), 'a').write('\n'.join(t) + '\n')

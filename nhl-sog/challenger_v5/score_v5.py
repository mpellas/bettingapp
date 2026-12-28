"""Score one window pass with challenger v5 and append to challenger_v5/forward_log.csv (append-only; first write wins).
Usage: python3 challenger_v5/score_v5.py YYYYMMDD HHMM [--log PATH]
Reads picks/<DATE>_D_<HHMM>.csv (the champion's lines and mu for this pass), the D snapshot's DailyFaceoff lineup (player's
team) and the latest D game-line snapshot captured at or before now (DK moneyline). Writes nothing else; never changes picks."""
import sys, os, json, hashlib, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_v5 import ROOT, CFG, norm, p_over, d_snapshot, player_team_names, gameline_at, team_win_p, apply_v5
HERE = os.path.dirname(os.path.abspath(__file__))
def frozen_ok():
    for ln in open(os.path.join(HERE, 'FROZEN.sha1')):
        h, f = ln.split()
        if hashlib.sha1(open(os.path.join(HERE, f), 'rb').read()).hexdigest() != h: return f
    return None
args = [a for a in sys.argv[1:]]
LOG = os.path.join(HERE, 'forward_log.csv')
if '--log' in args: i = args.index('--log'); LOG = args[i + 1]; del args[i:i + 2]
DATE, HHMM = args[0], args[1]
bad = frozen_ok()
if bad: sys.exit(f'HASH MISMATCH {bad}: challenger v5 files changed since they were locked; nothing scored')
cfg = json.load(open(CFG))
f = os.path.join(ROOT, 'picks', f'{DATE}_D_{HHMM}.csv')
if not os.path.exists(f): sys.exit(f'no pass file {f}')
P = pd.read_csv(f)
now = dt.datetime.now(dt.timezone.utc)
rows = []
for ev, g in P.groupby('event'):
    snap = d_snapshot(ev); teams = player_team_names(snap); gl = gameline_at(ev, now.isoformat())
    start = (snap or {}).get('start_utc')
    for r in g.itertuples():
        t = teams.get(norm(r.player)); wp = team_win_p(gl, t) if (t and gl) else float('nan')
        rows.append(dict(slate=DATE, list_id=f'{DATE}_{HHMM}', event=ev, gameId=r.gameId, nhl_id=r.nhl_id, player=r.player,
                         line=r.line, nv_over=r.nv_over, mu_champ=getattr(r, 'mu_raw', r.mu), team=t, team_win_p=wp, start_utc=start,
                         scored_utc=now.isoformat()))
R = pd.DataFrame(rows)
mu_a, mu_b = apply_v5(R.mu_champ, R.team_win_p, cfg)
R['mu_a'] = mu_a; R['mu_b'] = mu_b
R['p_champ'] = p_over(R.mu_champ, R.line, cfg['k']); R['p_a'] = p_over(mu_a, R.line, cfg['k']); R['p_b'] = p_over(mu_b, R.line, cfg['k'])
R['written_before_start'] = [pd.Timestamp(s) > pd.Timestamp(now) if isinstance(s, str) else False for s in R.start_utc]
if os.path.exists(LOG):
    old = pd.read_csv(LOG, dtype={'event': str})
    key = lambda d: d.event.astype(str) + '|' + d.nhl_id.astype(str) + '|' + d.line.astype(str)
    R = R[~key(R).isin(set(key(old)))]
if len(R): R.to_csv(LOG, mode='a', header=not os.path.exists(LOG), index=False)
print(f'challenger v5 {DATE}_{HHMM}: {len(R)} new lines, {R.event.nunique() if len(R) else 0} games; moneyline found for '
      f'{int(R.team_win_p.notna().sum()) if len(R) else 0}; all before puck drop: {bool(R.written_before_start.all()) if len(R) else "n/a"}')

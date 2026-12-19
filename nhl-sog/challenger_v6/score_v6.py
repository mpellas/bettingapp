"""Score one window pass with challenger v6 and append to challenger_v6/forward_log.csv (append-only; first write wins).
Usage: python3 challenger_v6/score_v6.py YYYYMMDD HHMM [--log PATH]
Reads picks/<DATE>_D_<HHMM>.csv, the D snapshot (DailyFaceoff lineup -> player's team and opponent), the latest D game-line
snapshot at or before now (moneyline), and team_blocks_2026.csv (opponent's last 20 games before the slate date). Never changes picks."""
import sys, os, json, hashlib, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_v6 import ROOT, CFG, BLOCKS, NAME2AB, norm, p_over, d_snapshot, player_team_names, gameline_at, team_win_p, apply_v5, apply_v6, blend, blocks_r20
HERE = os.path.dirname(os.path.abspath(__file__))
for ln in open(os.path.join(HERE, 'FROZEN.sha1')):
    h, f = ln.split()
    fp = os.path.normpath(os.path.join(HERE, f))
    if hashlib.sha1(open(fp, 'rb').read()).hexdigest() != h: sys.exit(f'HASH MISMATCH {f}: challenger v6 files changed since they were locked; nothing scored')
args = sys.argv[1:]; LOG = os.path.join(HERE, 'forward_log.csv')
if '--log' in args: i = args.index('--log'); LOG = args[i + 1]; del args[i:i + 2]
DATE, HHMM = args[0], args[1]; iso = f'{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}'
cfg = json.load(open(CFG)); B = pd.read_csv(BLOCKS); B['gameDate'] = B.gameDate.astype(str)
f = os.path.join(ROOT, 'picks', f'{DATE}_D_{HHMM}.csv')
if not os.path.exists(f): sys.exit(f'no pass file {f}')
P = pd.read_csv(f); now = dt.datetime.now(dt.timezone.utc); rows = []
for ev, g in P.groupby('event'):
    snap = d_snapshot(ev); teams = player_team_names(snap); gl = gameline_at(ev, now.isoformat())
    start = (snap or {}).get('start_utc'); home, away = (snap or {}).get('home'), (snap or {}).get('away')
    for r in g.itertuples():
        t = teams.get(norm(r.player)); wp = team_win_p(gl, t) if (t and gl) else float('nan')
        opp = away if t == home else (home if t == away else None)
        ob = blocks_r20(NAME2AB.get(opp), iso, B) if opp in NAME2AB else float('nan')
        rows.append(dict(slate=DATE, list_id=f'{DATE}_{HHMM}', event=ev, gameId=r.gameId, nhl_id=r.nhl_id, player=r.player, line=r.line,
                         nv_over=r.nv_over, mu_champ=getattr(r, 'mu_raw', r.mu), team=t, opp=opp, team_win_p=wp, opp_blk_r20=ob, start_utc=start, scored_utc=now.isoformat()))
R = pd.DataFrame(rows)
_, mu_b = apply_v5(R.mu_champ, R.team_win_p, cfg); R['mu_b'] = mu_b; R['mu_v6'] = apply_v6(mu_b, R.opp_blk_r20, cfg)
R['p_champ'] = p_over(R.mu_champ, R.line, cfg['k']); R['p_b'] = p_over(R.mu_b, R.line, cfg['k']); R['p_v6'] = p_over(R.mu_v6, R.line, cfg['k'])
R['p_blend'] = blend(R.p_v6, R.nv_over, cfg)
R['written_before_start'] = [pd.Timestamp(s) > pd.Timestamp(now) if isinstance(s, str) else False for s in R.start_utc]
if os.path.exists(LOG):
    old = pd.read_csv(LOG, dtype={'event': str}); key = lambda d: d.event.astype(str) + '|' + d.nhl_id.astype(str) + '|' + d.line.astype(str)
    R = R[~key(R).isin(set(key(old)))]
if len(R): R.to_csv(LOG, mode='a', header=not os.path.exists(LOG), index=False)
print(f'challenger v6 {DATE}_{HHMM}: {len(R)} new lines, {R.event.nunique() if len(R) else 0} games; moneyline {int(R.team_win_p.notna().sum()) if len(R) else 0}, '
      f'opp blocks {int(R.opp_blk_r20.notna().sum()) if len(R) else 0}; all before puck drop: {bool(R.written_before_start.all()) if len(R) else "n/a"}')

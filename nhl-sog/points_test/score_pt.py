"""Score one window pass with the points/assists paper test and append to points_test/forward_log.csv (append-only; first write wins).
Usage (from nhl-sog/): python3 points_test/score_pt.py YYYYMMDD HHMM [--log PATH]
Games = the events in picks/<DATE>_D_<HHMM>.csv. Lines = Total Points / Total Assists O/U pairs in the latest extra D snapshot at or
before now (captures/*/extra/<event>_D_*.json). Player team = his latest NHL boxscore team; opponent = the other team in the snapshot.
Paper only: never changes picks, sheets or anything else."""
import sys, os, json, glob, hashlib, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_pt import ROOT, CFG, NAME2AB, ou_lines, load_box, load_mp, Inputs, zf, lam, p_over_pois, p_md, blend
HERE = os.path.dirname(os.path.abspath(__file__))
for ln in open(os.path.join(HERE, 'FROZEN.sha1')):
    h, f = ln.split()
    if hashlib.sha1(open(os.path.join(HERE, f), 'rb').read()).hexdigest() != h: sys.exit(f'HASH MISMATCH {f}: points test files changed since they were locked; nothing scored')
args = sys.argv[1:]; LOG = os.path.join(HERE, 'forward_log.csv')
if '--log' in args: i = args.index('--log'); LOG = args[i + 1]; del args[i:i + 2]
DATE, HHMM = args[0], args[1]; iso = f'{DATE[:4]}-{DATE[4:6]}-{DATE[6:]}'
f = os.path.join(ROOT, 'picks', f'{DATE}_D_{HHMM}.csv')
if not os.path.exists(f): sys.exit(f'no pass file {f}')
cfg = json.load(open(CFG)); P = load_box(); MPD = load_mp(); I = Inputs(P, MPD, cfg); now = dt.datetime.now(dt.timezone.utc)
if MPD is None: print('WARN no MoneyPuck file: opponent defense input missing (z = 0)')
elif (pd.Timestamp(iso) - pd.Timestamp(MPD.gameDate.max())).days > 3: print(f'WARN MoneyPuck data ends {MPD.gameDate.max()}')
if (pd.Timestamp(iso) - pd.Timestamp(P.gameDate.max())).days > 3: print(f'WARN player_box ends {P.gameDate.max()}: run points_test/build_data_pt.py')
rows, skipped = [], []
for ev in sorted(pd.read_csv(f, dtype={'event': str}).event.unique()):
    snaps = []
    for g in glob.glob(os.path.join(ROOT, 'captures', '*', 'extra', f'{ev}_D_*.json')):
        try:
            s = json.load(open(g))
            if pd.Timestamp(s['captured_utc']) <= pd.Timestamp(now): snaps.append(s)
        except Exception: pass
    if not snaps: skipped.append(f'{ev}: no extra D snapshot'); continue
    s = max(snaps, key=lambda x: x['captured_utc']); A, H = NAME2AB.get(s.get('away')), NAME2AB.get(s.get('home'))
    for l in ou_lines(s):
        if not l['nhl_id']: continue
        rt = I.rates(int(l['nhl_id']), iso)
        if not rt or rt['exp_toi'] != rt['exp_toi']: continue
        opp = H if rt['team'] == A else A if rt['team'] == H else None
        if opp is None: continue
        rows.append(dict(slate=DATE, list_id=f'{DATE}_{HHMM}', event=ev, game=s.get('name'), start_utc=s.get('start_utc'), snapshot_utc=s['captured_utc'],
                         nhl_id=int(l['nhl_id']), espn_id=l['espn_id'], player=l['player'], team=rt['team'], opp=opp, market=l['market'], line=l['line'],
                         over=l['over'], under=l['under'], nv_over=l['nv_over'], side_method=l['side_method'], a60=rt['a60'], g60=rt['g60'],
                         exp_toi=rt['exp_toi'], gf_r20=I.gf(rt['team'], iso), opp_xga_r20=I.xga(opp, iso), scored_utc=now.isoformat()))
R = pd.DataFrame(rows)
if len(R):
    R['z_gf'] = zf(R.gf_r20, cfg['gf_mean'], cfg['gf_sd']); R['z_xga'] = zf(R.opp_xga_r20, cfg['xga_mean'], cfg['xga_sd'])
    R['lam_pl'] = [float(lam(m, a, g, t, zg, zx, cfg)) for m, a, g, t, zg, zx in zip(R.market, R.a60, R.g60, R.exp_toi, R.z_gf, R.z_xga)]
    R['p_pl'] = p_over_pois(R.lam_pl, R.line); R['p_md'] = p_md(R.nv_over, R.z_xga, R.market, cfg); R['p_plb'] = blend(R.p_pl, R.nv_over)
    R['written_before_start'] = [pd.Timestamp(x) > pd.Timestamp(now) if isinstance(x, str) else False for x in R.start_utc]
    if os.path.exists(LOG):
        old = pd.read_csv(LOG, dtype={'event': str}); key = lambda d: d.event.astype(str) + '|' + d.nhl_id.astype(str) + '|' + d.market + '|' + d.line.astype(str)
        R = R[~key(R).isin(set(key(old)))]
    if len(R): R.to_csv(LOG, mode='a', header=not os.path.exists(LOG), index=False)
for x in skipped: print('  skip', x)
print(f'points test {DATE}_{HHMM}: {len(R)} new lines ({int((R.market == "points").sum()) if len(R) else 0} points, {int((R.market == "assists").sum()) if len(R) else 0} assists), '
      f'{R.event.nunique() if len(R) else 0} games; opp defense {int(R.opp_xga_r20.notna().sum()) if len(R) else 0}; all before puck drop: {bool(R.written_before_start.all()) if len(R) else "n/a"}')

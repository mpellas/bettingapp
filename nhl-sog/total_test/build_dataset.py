"""Build the NHL SOG x book game total research dataset (paper only, read-only on pipeline files).
Writes total_test/lines.csv (one row per graded SOG line), total_test/sides.csv (two sides per line),
total_test/games_totals.csv (one row per game with open / D-pass / close totals)."""
import pandas as pd, numpy as np, glob, json, os, re
from scipy import stats
ROOT = '/workspace/nhl-sog'; OUT = os.path.join(ROOT, 'total_test')
K = 21.864496795480857
def p_over(mu, line):
    mu = np.asarray(mu, float); line = np.asarray(line, float)
    return 1 - stats.nbinom.cdf(np.floor(line), K, K / (K + mu))
def imp(a):
    a = np.asarray(a, float)
    return np.where(a > 0, 100 / (a + 100), -a / (-a + 100))
def nv_over(o, u):
    po, pu = imp(o), imp(u); return po / (po + pu)

# ---------- graded lines ----------
L = []
for f in sorted(glob.glob(f'{ROOT}/graded/2*.csv')):
    if '.bak' in f: continue
    d = pd.read_csv(f, low_memory=False); d['gdate'] = f.split('/')[-1][:8]; L.append(d)
G = pd.concat(L, ignore_index=True); G['event'] = G.event.astype(str)
G['decision_utc'] = pd.to_datetime(G.captured_utc, utc=True)
G = G[~G.status.isin(['VOID_dnp', 'VOID_pulled_before_close']) & G.actual.notna()].copy()
G['mu_champ_raw'] = G.mu_raw.fillna(G.mu)   # mu_raw only stored from Dec 19 (blocks adj.); before that mu == frozen mean
G['p_cal_over'] = p_over(np.exp(0.11 + 0.86 * np.log(G.mu_champ_raw)), G.line)
G['p_blend_audit_over'] = 0.25 * G.p_cal_over + 0.75 * G.nv_over

# ---------- game totals ----------
E = pd.read_csv(f'{OUT}/espn_dk_totals.csv', dtype={'event': str})
GL = []
for f in glob.glob(f'{ROOT}/captures/*/gamelines/*.json'):
    j = json.load(open(f)); t = j.get('total') or {}
    GL.append(dict(event=str(j['event']), tag=j['tag'], cap=pd.Timestamp(j['captured_utc']), start=pd.Timestamp(j['start_utc']),
                   line=t.get('line'), over=(t.get('over') or {}).get('american'), under=(t.get('under') or {}).get('american'),
                   oline=(t.get('over') or {}).get('open_line'), o_open=(t.get('over') or {}).get('american_open'),
                   u_open=(t.get('under') or {}).get('american_open')))
GL = pd.DataFrame(GL)
games = G.groupby('event').agg(game=('game', 'first'), gdate=('gdate', 'first'), decision_utc=('decision_utc', 'first'), gameId=('gameId', 'first')).reset_index()
games = games.merge(E.drop(columns=['has_dk']), on='event', how='left')
# D-pass total: latest D-tag gamelines snapshot captured at or before the graded decision capture
rows = []
for _, g in games.iterrows():
    d = GL[(GL.event == g.event) & (GL.tag == 'D') & (GL.cap <= g.decision_utc + pd.Timedelta(seconds=1))]
    if len(d):
        r = d.sort_values('cap').iloc[-1]
        rows.append(dict(event=g.event, d_line=r.line, d_over=r.over, d_under=r.under, d_cap=r.cap,
                         gl_open_line=r.oline, gl_open_over=r.o_open, gl_open_under=r.u_open, n_d_snaps=len(d)))
    c = GL[(GL.event == g.event) & (GL.tag == 'C')]
    if len(c):
        r = c.sort_values('cap').iloc[-1]
        rows.append(dict(event=g.event, c_line=r.line, c_over=r.over, c_under=r.under, c_cap=r.cap))
gd = pd.DataFrame([r for r in rows if 'd_line' in r]); gc = pd.DataFrame([r for r in rows if 'c_line' in r])
games = games.merge(gd, on='event', how='left').merge(gc, on='event', how='left')
for c in ['open_line', 'open_over', 'open_under', 'close_line', 'close_over', 'close_under', 'd_line', 'd_over', 'd_under']:
    games[c] = pd.to_numeric(games[c], errors='coerce')
games['open_nv_over'] = nv_over(games.open_over, games.open_under)
games['d_nv_over'] = nv_over(games.d_over, games.d_under)
games['close_nv_over'] = nv_over(games.close_over, games.close_under)
games['has_d'] = games.d_line.notna()
# pick-time total: D-pass snapshot when captured, else the open (known before any pick)
games['pt_line'] = np.where(games.has_d, games.d_line, games.open_line)
games['pt_nv_over'] = np.where(games.has_d, games.d_nv_over, games.open_nv_over)
games['pt_src'] = np.where(games.has_d, 'D-pass', 'open')
# steam index: expected-total shift. line move counts 1 goal per point; juice move scaled later by calibration slope
games.to_csv(f'{OUT}/games_totals.csv', index=False)

keep = ['event', 'open_line', 'open_over', 'open_under', 'open_nv_over', 'd_line', 'd_over', 'd_under', 'd_nv_over', 'has_d',
        'close_line', 'close_nv_over', 'c_line', 'pt_line', 'pt_nv_over', 'pt_src']
G = G.merge(games[keep], on='event', how='left')
G.to_csv(f'{OUT}/lines.csv', index=False)

# ---------- sides ----------
S = pd.read_pickle(f'{OUT}/sheets_all.pkl')
S = S[S.agrees_n.notna()].copy(); S['side_u'] = S.side.str.upper()
agg = S.groupby(['date', 'game', 'player', 'line', 'side_u']).agg(agrees_max=('agrees_n', 'max'), n_sheets=('agrees_n', 'size')).reset_index()
first = S.sort_values('hhmm').groupby(['date', 'game', 'player', 'line', 'side_u']).agrees_n.first().rename('agrees_first').reset_index()
agg = agg.merge(first, on=['date', 'game', 'player', 'line', 'side_u'])
sides = []
for side in ['OVER', 'UNDER']:
    x = G.copy(); x['side'] = side
    if side == 'OVER':
        x['price'] = x.over; x['nv'] = x.nv_over; x['p_champ'] = x.p_model_over; x['p_cal'] = x.p_cal_over; x['p_blend'] = x.p_blend_audit_over
        x['win'] = (x.actual > x.line).astype(int)
    else:
        x['price'] = x.under; x['nv'] = 1 - x.nv_over; x['p_champ'] = 1 - x.p_model_over; x['p_cal'] = 1 - x.p_cal_over; x['p_blend'] = 1 - x.p_blend_audit_over
        x['win'] = (x.actual < x.line).astype(int)
    sides.append(x)
SD = pd.concat(sides, ignore_index=True)
SD = SD.merge(agg, left_on=['gdate', 'game', 'player', 'line', 'side'], right_on=['date', 'game', 'player', 'line', 'side_u'], how='left')
SD['in_band'] = SD.price >= -150
SD['champ_edge'] = SD.p_champ - SD.nv
SD['champ_lean'] = (SD.champ_edge >= 0.05) & SD.in_band
SD['five7'] = SD.agrees_max >= 5
SD['five7_inband'] = SD.five7 & SD.in_band
SD['units'] = np.where(SD.win == 1, np.where(SD.price > 0, SD.price / 100, 100 / -SD.price), -1.0)
SD.to_csv(f'{OUT}/sides.csv', index=False)
print('lines', len(G), 'games', G.event.nunique(), 'sides', len(SD))
print(G.pt_src.value_counts().to_dict(), 'games by pt_src', games.pt_src.value_counts().to_dict())
print('pt_line dist', games.pt_line.value_counts(dropna=False).to_dict(), 'open', games.open_line.value_counts(dropna=False).to_dict())
print('status', G.status.value_counts().to_dict())
print('sides champ_lean', SD.champ_lean.sum(), '5of7', SD.five7.sum(), '5of7 inband', SD.five7_inband.sum(), 'agrees missing', SD.agrees_max.isna().sum())

"""Weekly improvement report for the NHL shots model, posted to Slack #nhl-cards (same webhook as send_cards.py).
Read-only on the model and data. Writes only reports/weekly/<date>.md (full tables) and reports/weekly/latest.json (flags,
read by the daily health check's decision queue). health_check.py runs it on Monday mornings; it can also be run by hand.

Usage (from nhl-sog/):  python3 ops/weekly_report.py [--date YYYYMMDD] [--dry-run]
  --date     last slate to include (default: yesterday in PT)
  --dry-run  print the card and the tables; write and post nothing

Sections (rules fixed here and in IDEAS.md, so the weekly numbers can't be tuned after the fact):
  1. Calibration, season (champion era, from Oct 17): mean predicted over rate (model, DK no-vig) vs actual, by line,
     position and shooter volume. A group is flagged when |model - actual| >= 3 standard errors.
     Log loss, last 28 days: model minus DK and 25/75 blend minus DK, game-clustered 95% range.
  2. Closing-line value (closing no-vig at close minus at D, points toward the side, same line only), last 6 weeks:
     2026-12-31 (yinzerduck): no prices and no price groups are listed; win-loss and units, then closing-line value in probability points.
     5+ of 7 sides, and every side the 25/75 blend (25% model, 75% DK no-vig) favors by >= 1 pt.
  3. Candidate inputs (the fixed list below): effect on shots beyond the live model mean (Poisson, offset log mu) and on
     the over beyond DK no-vig (logistic, offset logit nv), game-clustered standard errors. Flagged only at |z| >= 3.
  4. Paper tests: standings from ../docs/data.json.
  5. Majority list: the week's 5+ of 7 record."""
import glob, json, os, sys, time, urllib.request, datetime as dt
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
DRY = '--dry-run' in sys.argv
PT = dt.timezone(dt.timedelta(hours=-8))
day = sys.argv[sys.argv.index('--date') + 1] if '--date' in sys.argv else (dt.datetime.now(PT).date() - dt.timedelta(days=1)).strftime('%Y%m%d')
START = '20261017'  # champion c3ab760178 era
Z_FLAG = 3.0
iso = lambda d: f'{d[:4]}-{d[4:6]}-{d[6:]}'
D0 = pd.Timestamp(iso(day))


def boot_ci(vals, groups, n=2000, seed=5):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups)
    if len(ug) < 5: return None, None
    idx = {g: np.where(groups == g)[0] for g in ug}; rng = np.random.default_rng(seed)
    b = [vals[np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])].mean() for _ in range(n)]
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def glm(y, x, off, groups, fam):
    """One-variable GLM with offset (Poisson log link or logistic), cluster-robust SE by game. Returns (b, se, mean weight)."""
    X = np.column_stack([np.ones_like(x), x]); b = np.zeros(2)
    for _ in range(50):
        eta = off + X @ b
        m = np.exp(eta) if fam == 'pois' else 1 / (1 + np.exp(-eta))
        w = m if fam == 'pois' else m * (1 - m)
        H = (X * w[:, None]).T @ X; step = np.linalg.solve(H, X.T @ (y - m)); b = b + step
        if np.abs(step).max() < 1e-10: break
    S = pd.DataFrame(X * (y - m)[:, None]).groupby(np.asarray(groups)).sum().values
    Hi = np.linalg.inv(H); V = Hi @ (S.T @ S) @ Hi
    return float(b[1]), float(np.sqrt(V[1, 1])), float(w.mean())


# ---------- data ----------
cols = ['nhl_id', 'gameId', 'line', 'nv_over', 'nv_over_C', 'line_C', 'over_open', 'under_open', 'p_model_over', 'mu', 'mu_raw',
        'toi_r5', 'toi_r30', 'pptoi_r5', 'pptoi_r30', 'l10_over_rate', 'actual', 'status']
fr = []
for f in sorted(glob.glob('graded/2026[01][0-9][0-9][0-9].csv')):
    s = os.path.basename(f)[:8]
    if START <= s <= day: fr.append(pd.read_csv(f).reindex(columns=cols).assign(slate=s))
G = pd.concat(fr, ignore_index=True)
G = G[(G.status == 'OK') & G.actual.notna() & G.nv_over.between(0.01, 0.99) & (G.mu > 0)].copy()
G['y'] = (G.actual > G.line).astype(int); G['sd'] = pd.to_datetime(G.slate, format='%Y%m%d')
G['p_blend'] = 0.25 * G.p_model_over + 0.75 * G.nv_over
S26 = pd.read_pickle('data/s2026.pkl')
G = G.merge(S26[['playerId', 'gameId', 'positionCode', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad', 'gameDate']],
            left_on=['nhl_id', 'gameId'], right_on=['playerId', 'gameId'], how='left')
G['pos'] = np.where(G.positionCode == 'D', 'Defensemen', np.where(G.positionCode.notna(), 'Forwards', None))
G['vol'] = pd.cut(G.mu, [0, 1.75, 2.5, 99], labels=['Low volume (mu < 1.75)', 'Mid volume (1.75-2.5)', 'High volume (mu >= 2.5)'])
flags, md, card = [], [], []
week_from = (D0 - pd.Timedelta(days=6)).strftime('%Y%m%d')

# ---------- 1. calibration ----------
def calib(sub, label):
    n = len(sub)
    if n < 50: return None
    a, p, k = sub.y.mean(), sub.p_model_over.mean(), sub.nv_over.mean(); se = np.sqrt(max(a * (1 - a), 1e-6) / n); z = (p - a) / se
    if abs(z) >= Z_FLAG: flags.append(f'Calibration: {label} model over rate {p:.1%} vs actual {a:.1%} (z {z:+.1f}, n {n})')
    return f'{label}: {p * 100:.1f} / {k * 100:.1f} / {a * 100:.1f} (n {n:,}){" ⚠️" if abs(z) >= Z_FLAG else ""}', (label, n, p, k, a, z)

L28 = G[G.sd > D0 - pd.Timedelta(days=28)]
groups = [(G[G.line == ln], f'Line {ln}') for ln in (1.5, 2.5, 3.5)] + [(G[G.line >= 4.5], 'Line 4.5+')]
groups += [(G[G.pos == v], v) for v in ('Forwards', 'Defensemen')] + [(G[G.vol == v], v) for v in G.vol.cat.categories]
cal = [c for c in (calib(s, l) for s, l in groups) if c]
card.append(f'*Calibration, season* (over rate %: model / DK / actual, from {iso(START)}):')
card += ['• ' + c[0] for c in cal]
md += ['## 1. Calibration, season', '', f'Graded lines {iso(START)} to {iso(day)}, status OK. Flag: |model - actual| >= {Z_FLAG} SE.', '',
       '| Group | n | Model | DK no-vig | Actual | z (model - actual) |', '| --- | --- | --- | --- | --- | --- |']
md += [f'| {l} | {n:,} | {p:.1%} | {k:.1%} | {a:.1%} | {z:+.1f} |' for _, (l, n, p, k, a, z) in cal]
ll = lambda p, y: -(y * np.log(np.clip(p, 1e-4, 1 - 1e-4)) + (1 - y) * np.log(np.clip(1 - p, 1e-4, 1 - 1e-4)))
if len(L28) > 200:
    y = L28.y.values; dk = ll(L28.nv_over.values, y)
    out = []
    for col, lab in (('p_model_over', 'model − DK'), ('p_blend', '25/75 blend − DK')):
        d = ll(L28[col].values, y) - dk; lo, hi = boot_ci(d, L28.gameId.values); out.append(f'{lab} {d.mean():+.4f} ({lo:+.4f} to {hi:+.4f})')
    card.append(f'• Log loss, last 28 days (n {len(L28):,}; below 0 beats DK): ' + '; '.join(out))
    md += ['', f'Log loss, last 28 days (n {len(L28):,}, game-clustered 95% range; below 0 beats DK): ' + '; '.join(out)]

# ---------- 2. closing-line value by week ----------
C = G[G.nv_over_C.notna() & (G.line_C == G.line)].copy()
C['wk'] = C.sd - pd.to_timedelta(C.sd.dt.weekday, unit='D')
edge = C.p_blend - C.nv_over
C['clv_blend'] = np.where(edge > 0, 1, -1) * (C.nv_over_C - C.nv_over) * 100
B = C[edge.abs() >= 0.01]
M = pd.read_csv('majority/graded_sides.csv'); M['date'] = M.date.astype(str)
M = M[(M.agrees_n >= 5) & M.result.isin(['W', 'L'])]  # 2026-12-28: all 5+ of 7 sides
MJ = M.merge(C[['slate', 'nhl_id', 'line', 'nv_over', 'nv_over_C', 'wk']], left_on=['date', 'nhl_id', 'line'], right_on=['slate', 'nhl_id', 'line'])
MJ['clv'] = np.where(MJ.side.str.upper() == 'OVER', 1, -1) * (MJ.nv_over_C - MJ.nv_over) * 100
wks = sorted(C.wk.unique())[-6:]
def wkline(X, col):
    parts = []
    for w in wks:
        x = X[X.wk == w]
        if len(x): parts.append(f'{pd.Timestamp(w):%-m/%-d} {x[col].mean():+.2f} (n {len(x)})')
    return ' · '.join(parts)
card.append('*Closing line by week* (win-loss and units; closing no-vig change toward our side, pts; week starting):')
md += ['', '## 2. Closing line (win-loss and units; closing no-vig at close minus at D, points toward the side; same line only; by week starting)']
def wl(X):
    if 'result' not in X or not len(X): return ''
    u = X.units.dropna() if 'units' in X else []
    return f"{int((X.result == 'W').sum())}-{int((X.result == 'L').sum())}" + (f', {u.sum():+.1f}u' if len(u) else '')
for X, col, lab in ((MJ, 'clv', '5+ of 7'), (B, 'clv_blend', 'Blend favors by ≥1 pt')):
    lo, hi = boot_ci(X[col], X.gameId) if len(X) else (None, None)
    season = f'season {X[col].mean():+.2f} ({lo:+.2f} to {hi:+.2f}, n {len(X):,})' if lo is not None else 'n/a'
    rec = wl(X); toward = 'closing no-vig change toward our side'
    card.append(f'• {lab}: ' + (f'{rec}; ' if rec else '') + f'{toward} {season}'); card.append(f'   {wkline(X, col)}')
    md += ['', f'**{lab}:** ' + (f'{rec}; ' if rec else '') + f'{toward} {season}', '', wkline(X, col)]

# ---------- 3. candidate inputs ----------
tg = S26[['teamAbbrev', 'gameDate']].drop_duplicates(); tg['d'] = pd.to_datetime(tg.gameDate)
tg = tg.sort_values(['teamAbbrev', 'd']); tg['b2b'] = (tg.groupby('teamAbbrev').d.diff().dt.days == 1).astype(int)
b2b = tg.set_index(['teamAbbrev', 'gameDate']).b2b
G['team_b2b'] = [b2b.get((t, d), np.nan) for t, d in zip(G.teamAbbrev, G.gameDate)]
G['opp_b2b'] = [b2b.get((t, d), np.nan) for t, d in zip(G.opponentTeamAbbrev, G.gameDate)]
G['home'] = np.where(G.homeRoad.notna(), (G.homeRoad == 'H').astype(float), np.nan)
G['is_d'] = np.where(G.positionCode.notna(), (G.positionCode == 'D').astype(float), np.nan)
G['toi_trend'] = np.log((G.toi_r5 + 0.5) / (G.toi_r30 + 0.5))
G['pp_trend'] = G.pptoi_r5 - G.pptoi_r30
am = lambda a: np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
po, pu = am(G.over_open.astype(float)), am(G.under_open.astype(float))
G['line_move'] = G.nv_over - po / (po + pu)
mp = 'points_test/data/mp_all_teams.csv'
if os.path.exists(mp):
    m = pd.read_csv(mp, usecols=['team', 'season', 'gameDate', 'situation', 'playoffGame', 'xGoalsAgainst'], low_memory=False)
    m = m[(m.season == m.season.max()) & (m.situation == 'all') & (m.playoffGame == 0)].copy()
    m['team'] = m.team.replace({'L.A': 'LAK', 'N.J': 'NJD', 'S.J': 'SJS', 'T.B': 'TBL'})
    m['gameDate'] = pd.to_datetime(m.gameDate.astype(str)).dt.strftime('%Y-%m-%d'); m = m.sort_values('gameDate')
    def xga(t, d):
        g = m[(m.team == t) & (m.gameDate < d)].tail(20); return g.xGoalsAgainst.mean() if len(g) >= 5 else np.nan
    cache = {}
    G['opp_xga'] = [cache.setdefault((t, d), xga(t, d)) for t, d in zip(G.opponentTeamAbbrev, G.gameDate)]
CANDS = [('team_b2b', 'Team on a back-to-back', 1), ('opp_b2b', 'Opponent on a back-to-back', 1), ('home', 'Home ice', 1),
         ('is_d', 'Defenseman', 1), ('toi_trend', 'Ice-time trend (last 5 vs 30)', 0), ('pp_trend', 'Power-play time trend (last 5 vs 30)', 0),
         ('l10_over_rate', 'Player beat his line, last 10', 0), ('line_move', 'DK line move, open to D', 0), ('opp_xga', 'Opponent xGA, last 20 (MoneyPuck)', 0)]
res = []
for c, lab, binary in CANDS:
    if c not in G: res.append((lab, None)); continue
    X = G[G[c].notna()]
    if len(X) < 300 or X[c].std() == 0: res.append((lab, None)); continue
    x = X[c].values.astype(float); x = x if binary else (x - x.mean()) / x.std()
    bs, ss, _ = glm(X.actual.values.astype(float), x, np.log(X.mu.values), X.gameId.values, 'pois')
    bo, so, w = glm(X.y.values.astype(float), x, np.log(X.nv_over / (1 - X.nv_over)).values, X.gameId.values, 'logit')
    r = dict(n=len(X), shots=np.expm1(bs) * 100, shots_lo=np.expm1(bs - 1.96 * ss) * 100, shots_hi=np.expm1(bs + 1.96 * ss) * 100, zs=bs / ss,
             over=bo * w * 100, over_lo=(bo - 1.96 * so) * w * 100, over_hi=(bo + 1.96 * so) * w * 100, zo=bo / so, unit='if yes' if binary else 'per SD')
    res.append((lab, r))
    for k, what in (('zs', 'shots beyond the model'), ('zo', 'over beyond DK')):
        if abs(r[k]) >= Z_FLAG: flags.append(f'Candidate: {lab}, {what} (z {r[k]:+.1f}, n {r["n"]:,})')
ok = [(l, r) for l, r in res if r]
top = max(ok, key=lambda t: max(abs(t[1]['zs']), abs(t[1]['zo']))) if ok else None
nflag = sum(1 for f in flags if f.startswith('Candidate'))
card.append(f'*Candidate inputs* ({len(ok)} re-tested, flag at |z| ≥ {Z_FLAG:.0f}): ' + (f'{nflag} flagged' if nflag else 'none flagged'))
if top:
    l, r = top
    card.append(f'• Strongest: {l}, shots {r["shots"]:+.1f}% (z {r["zs"]:+.1f}), over vs DK {r["over"]:+.1f} pts (z {r["zo"]:+.1f})')
md += ['', '## 3. Candidate inputs (fixed list; game-clustered SE; flag at |z| >= 3)', '',
       '| Input | n | Shots vs model | z | Over vs DK, pts | z |', '| --- | --- | --- | --- | --- | --- |']
for l, r in res:
    md.append(f'| {l} | not available | | | | |' if not r else
              f'| {l} ({r["unit"]}) | {r["n"]:,} | {r["shots"]:+.1f}% ({r["shots_lo"]:+.1f} to {r["shots_hi"]:+.1f}) | {r["zs"]:+.1f} | '
              f'{r["over"]:+.2f} ({r["over_lo"]:+.2f} to {r["over_hi"]:+.2f}) | {r["zo"]:+.1f} |')

# ---------- 4. paper tests ----------
try:
    T = json.load(open(os.path.join(os.path.dirname(ROOT), 'docs', 'data.json'))).get('tests', [])
except Exception:
    T = []
card.append('*Paper tests:*' + ('' if T else ' site data missing (run site/build_site.py)'))
md += ['', '## 4. Paper tests (interim; log loss differences, below 0 favors the first model)', '']
for t in T:
    comps = [f"{c['label']} {c['diff']:+.4f} ({c['lo']:+.4f} to {c['hi']:+.4f})" for c in t.get('comparisons') or [] if c.get('lo') is not None]
    head = f"{t['name'].split(':')[0]}: {t['lines']}/{t['target_lines']} lines, {t['games']}/{t['target_games']} games"
    card.append('• ' + head + (' · ' + comps[0] if comps else '')); md.append('- ' + head + ('; ' + '; '.join(comps) if comps else ''))

# ---------- 5. majority week ----------
W = M[(M.date >= week_from) & (M.date <= day)]
u = W.units.dropna()
wk_line = f"{int((W.result == 'W').sum())}-{int((W.result == 'L').sum())}, {u.sum():+.1f}u" if len(W) else 'no sides'
card.append(f'*5+ of 7, {iso(week_from)} to {iso(day)}:* {wk_line}')
md += ['', f'## 5. Majority list, 5+ of 7, {iso(week_from)} to {iso(day)}', '', wk_line]

# ---------- output ----------
head = f'*NHL weekly report · through {iso(day)}* · ' + (f'⚠️ {len(flags)} flag' + ('s' if len(flags) != 1 else '') if flags else '✅ no flags')
if flags: card = ['*Flags* (say "run a review" to check one before anything changes):'] + ['• ' + f for f in flags] + card
out_md = f'reports/weekly/{day}.md'
card.append(f'Full tables: nhl-sog/{out_md}')
msg = '\n'.join([head] + card)
doc = '\n'.join([f'# NHL weekly report, through {iso(day)}', '', '**Flags:** ' + ('; '.join(flags) if flags else 'none'), ''] + md) + '\n'
if DRY:
    print(msg); print('\n----- tables -----\n'); print('\n'.join(md)); sys.exit(0)
os.makedirs('reports/weekly', exist_ok=True)
open(out_md, 'w').write(doc)
json.dump(dict(date=day, written=dt.datetime.now(PT).strftime('%Y-%m-%d %H:%M PT'), flags=flags), open('reports/weekly/latest.json', 'w'), indent=1)
url = os.environ.get('SLACK_WEBHOOK_URL', '').strip(); f = os.path.join(ROOT, 'data', 'secrets', 'slack_webhook')
if not url and os.path.exists(f): url = open(f).read().strip()
if not url:
    print(msg); print('weekly_report: no webhook URL; printed only'); sys.exit(0)
err = None
for i in range(2):
    try:
        req = urllib.request.Request(url, data=json.dumps({'text': msg}).encode(), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=15) as r: print(f'weekly_report: posted ({r.status})'); break
    except Exception as e:
        time.sleep(3); err = e
else:
    print(f'weekly_report: post failed ({type(err).__name__})')

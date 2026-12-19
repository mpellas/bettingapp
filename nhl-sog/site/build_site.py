"""Build docs/data.json for the GitHub Pages results site. Display only: reads graded outputs, writes docs/data.json, nothing else.
Usage (from nhl-sog/, after the morning graders):  python3 site/build_site.py
Sources: majority/graded_sides.csv (majority-list sides), graded/<date>.csv (champion lines), challenger_v5/ and challenger_v6/
forward logs (paper tests, interim, computed the same way as their graders: game-clustered bootstrap, 2,000 draws, seed 5)."""
import os, glob, json, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); OUT = os.path.join(os.path.dirname(ROOT), 'docs', 'data.json')
os.chdir(ROOT)

def boot(vals, groups, stat=np.mean, n=2000, seed=5):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups)
    if len(ug) < 5: return None, None
    idx = {g: np.where(groups == g)[0] for g in ug}; rng = np.random.default_rng(seed); b = []
    for _ in range(n):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))]); b.append(stat(vals[ii]))
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))

def record(d, label):
    w = int((d.result == 'W').sum()); l = int((d.result == 'L').sum()); u = d[d.units.notna()]
    units = float(u.units.sum()); roi = float(u.units.mean()) if len(u) else None
    lo, hi = boot(u.units, u.gameId) if len(u) else (None, None)
    return dict(label=label, w=w, l=l, units=round(units, 2), roi=None if roi is None else round(roi, 4),
                roi_lo=None if lo is None else round(lo, 4), roi_hi=None if hi is None else round(hi, 4), n_priced=int(len(u)))

# ---- majority list ----
S = pd.read_csv('majority/graded_sides.csv'); S = S[S.result.isin(['W', 'L'])].copy(); S['date'] = S.date.astype(str)
S['band'] = S.in_band.astype(str) == 'True'
main = S[(S.agrees_n >= 5) & S.band]; four = S[(S.agrees_n == 4) & S.band]
dates = sorted(S.date.unique()); last = dates[-1]
iso = lambda d: f'{d[:4]}-{d[4:6]}-{d[6:]}'
cum = {}
for name, d in (('5+ of 7, in band', main), ('4 of 7, in band', four)):
    per = d.groupby('date').units.sum().reindex(dates, fill_value=0.0); cum[name] = [round(x, 2) for x in per.cumsum()]
daily = [dict(date=iso(k), w=int((g.result == 'W').sum()), l=int((g.result == 'L').sum()), units=round(float(g.units.sum()), 2))
         for k, g in main.groupby('date')]
wk = (pd.Timestamp(iso(last)) - pd.Timedelta(days=6)).strftime('%Y%m%d')
breakdown = [record(main, '5+ of 7, in band (main)')]
breakdown += [record(S[(S.agrees_n == k) & S.band], f'{k} of 7, in band') for k in (4, 5, 6, 7) if ((S.agrees_n == k) & S.band).any()]
breakdown += [record(main[main.line == ln], f'5+ in band, line {ln}') for ln in (1.5, 2.5) if (main.line == ln).any()]
if (main.line >= 3.5).any(): breakdown.append(record(main[main.line >= 3.5], '5+ in band, line 3.5+'))
breakdown += [record(main[main.side == s], f'5+ in band, {s.lower()}s') for s in ('OVER', 'UNDER')]
breakdown.append(record(S[(S.agrees_n >= 5) & ~S.band], '5+ of 7, outside band (worse than -150)'))
latest = main[main.date == last].sort_values(['game', 'player'])
latest_rows = [dict(player=r.player, game=r.game, side=r.side.lower(), line=r.line, price=int(r.price) if pd.notna(r.price) else None,
                    actual=None if pd.isna(r.actual) else int(r.actual), result=r.result, units=None if pd.isna(r.units) else round(float(r.units), 2))
               for r in latest.itertuples()]

# ---- champion calibration (graded lines) ----
G = pd.concat([pd.read_csv(f).assign(slate=os.path.basename(f)[:8]) for f in sorted(glob.glob('graded/2026????.csv'))], ignore_index=True)
G = G[(G.status == 'OK') & G.p_model_over.notna() & G.nv_over.notna() & G.actual.notna()].drop_duplicates(['nhl_id', 'gameId', 'line'])
y = (G.actual > G.line).astype(int).values
def ll(p): p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))
bins = [0, .3, .4, .45, .5, .55, .6, .7, 1.0001]
cal = []
for col, name in (('p_model_over', 'Model'), ('nv_over', 'DraftKings no-vig')):
    b = pd.cut(G[col], bins, right=False)
    for k, g in G.groupby(b, observed=True):
        if len(g) >= 30: cal.append(dict(series=name, bin=f'{k.left:.2f}-{min(k.right, 1):.2f}', pred=round(float(g[col].mean()), 4),
                                          actual=round(float((g.actual > g.line).mean()), 4), n=int(len(g))))
calib = dict(lines=int(len(G)), from_date=iso(G.slate.min()), to_date=iso(G.slate.max()), over_rate=round(float(y.mean()), 4),
             logloss_model=round(ll(G.p_model_over), 5), logloss_dk=round(ll(G.nv_over), 5), points=cal)

# ---- paper tests (interim) ----
def test(name, folder, start, cols, primary, extra=None):
    f = os.path.join(folder, 'forward_log.csv')
    base = dict(name=name, start=start[:10], target_lines=1500, target_games=100, end='2027-01-31', lines=0, games=0)
    if not os.path.exists(f): return base
    L = pd.read_csv(f, dtype={'event': str}); L = L[(L.written_before_start.astype(str) == 'True') & (pd.to_datetime(L.scored_utc, utc=True) >= pd.Timestamp(start))]
    gr = [pd.read_csv(f'graded/{s}.csv')[['nhl_id', 'gameId', 'line', 'actual', 'status']] for s in sorted(L.slate.astype(str).unique()) if os.path.exists(f'graded/{s}.csv')]
    if not gr: return base
    M = L.merge(pd.concat(gr).drop_duplicates(['nhl_id', 'gameId', 'line']), on=['nhl_id', 'gameId', 'line'])
    M = M[M.status == 'OK'].drop_duplicates(['nhl_id', 'gameId', 'line'])
    if M.empty: return base
    yy = (M.actual > M.line).astype(int).values
    lv = lambda p: -(yy * np.log(np.clip(M[p].values, 1e-4, 1 - 1e-4)) + (1 - yy) * np.log(np.clip(1 - M[p].values, 1e-4, 1 - 1e-4)))
    out = dict(base, lines=int(len(M)), games=int(M.gameId.nunique()), comparisons=[])
    for a, b, label in [primary] + (extra or []):
        d = lv(cols[a]) - lv(cols[b]); lo, hi = boot(d, M.gameId.values)
        out['comparisons'].append(dict(label=label, diff=round(float(d.mean()), 5), lo=None if lo is None else round(lo, 5), hi=None if hi is None else round(hi, 5)))
    return out
tests = [test('Challenger v5: shrink + team strength', 'challenger_v5', '2026-12-18T21:00:00+00:00', dict(b='p_b', c='p_champ'), ('b', 'c', 'v5 minus raw model')),
         test('Challenger v6: v5 + opponent blocking', 'challenger_v6', '2026-12-19T12:00:00+00:00', dict(v6='p_v6', c='p_champ', b='p_b', bl='p_blend', dk='nv_over'),
              ('v6', 'c', 'v6 minus raw model'), [('v6', 'b', 'v6 minus v5 (blocking)'), ('bl', 'dk', '25/75 blend minus DraftKings')])]

ptj = os.path.join('points_test', 'forward_summary.json')
tests.append(json.load(open(ptj)) if os.path.exists(ptj) else dict(name='Assists/points test: market + defense, player model', start='2026-12-19', target_lines=6000,
             target_games=200, end='2027-01-31', lines=0, games=0))
now = dt.datetime.now(dt.timezone.utc).astimezone(dt.timezone(dt.timedelta(hours=-8)))
data = dict(updated=now.strftime('%Y-%m-%d %H:%M PT'), majority_through=iso(last), majority_from=iso(dates[0]),
            tiles=dict(main=record(main, 'main'), four=record(four, 'four'), last7=record(main[main.date >= wk], 'last7')),
            cumulative=dict(dates=[iso(d) for d in dates], series=cum), daily=daily, breakdown=breakdown, latest_date=iso(last), latest=latest_rows,
            calibration=calib, tests=tests,
            model=dict(champion='c3ab760178', live_note='Opponent shot-blocking adjustment live from Dec 19, 2026 (d = -0.0255 per SD).',
                       credit='Opponent expected goals in the assists/points test: MoneyPuck.com.'))
os.makedirs(os.path.dirname(OUT), exist_ok=True); json.dump(data, open(OUT, 'w'), separators=(',', ':'))
print(f"docs/data.json: majority {data['majority_from']} to {data['majority_through']}, main {data['tiles']['main']['w']}-{data['tiles']['main']['l']} "
      f"{data['tiles']['main']['units']:+.1f}u; calibration {calib['lines']} lines; tests " + ', '.join(f"{t['lines']} lines" for t in tests))

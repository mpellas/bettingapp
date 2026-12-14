"""REBUILT puckline paper history (NOT live; written after the fact). Games from 2026-11-23 with a graded D pair.
Writes rebuilt_picks.csv (picks) and rebuilt_summary.txt. Model frozen; features use only prior games. Paper only."""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pl_lib as L

err = L.verify_frozen()
if err: sys.exit(err)
feats, mh, ma = L.load_models()
g, nm, through = L.game_features()
g = L.predict(g, feats, mh, ma)
g['key'] = g.date.dt.strftime('%Y-%m-%d') + '|' + g.home_name.map(L.norm)
gi = g.set_index('key')

d = pd.read_csv(os.path.join(L.ROOT, 'extra_markets', 'graded', 'nhl_puckline.csv'), dtype={'event': str})
d = d[d.date >= 20261123]
out, stats = [], dict(games=0, no_price=0, no_pair=0, late_capture=0, no_model_row=0, nopick=0)
for ev, x in d.groupby('event'):
    stats['games'] += 1
    r0 = x.iloc[0]
    away_nm, home_nm = r0.game.split(' at ')
    x = x[x.price_D.notna()]
    if not len(x):
        stats['no_price'] += 1; continue
    h, a = x[x.side == 'home'], x[x.side == 'away']
    if not len(h) or not len(a) or h.iloc[0].D_captured_utc != a.iloc[0].D_captured_utc:
        stats['no_pair'] += 1; continue
    h, a = h.iloc[0], a.iloc[0]
    if pd.to_datetime(h.D_captured_utc) >= pd.to_datetime(h.start_utc):
        stats['late_capture'] += 1; continue
    k = L.eastern_date(h.start_utc) + '|' + L.norm(home_nm)
    if k not in gi.index:
        stats['no_model_row'] += 1; continue
    row = gi.loc[k]
    if row.h_n_prior < 5 or row.a_n_prior < 5:
        stats['no_model_row'] += 1; continue
    recs, pick, why = L.evaluate(row, dict(home_price=h.price_D, away_price=a.price_D, home_line=h.line, away_line=a.line), None)
    if pick is None:
        stats['nopick'] += 1; continue
    src = h if pick['side'] == 'home' else a
    out.append(dict(label='REBUILT', date=h.date, event=ev, game=r0.game, start_utc=h.start_utc,
                    D_captured_utc=h.D_captured_utc, side=pick['side'], team=src.team, line=pick['line'],
                    price=pick['price'], model_p=round(pick['model_p'], 4), nv_p=round(pick['nv_p'], 4),
                    edge=round(pick['edge'], 4), result=src.result,
                    units=round(L.units(pick['price'], src.result), 4)))
p = pd.DataFrame(out)
p.to_csv(os.path.join(L.HERE, 'rebuilt_picks.csv'), index=False)
priced = stats['games'] - stats['no_price'] - stats['no_pair'] - stats['late_capture']
w, l = int((p.result == 'win').sum()), int((p.result == 'loss').sum())
u = p.units.sum(); be = p.price.map(L.am2p).mean()
txt = (f"REBUILT puckline paper record (not live; written after the fact; frozen model, rules in RULES.md; data through {through})\n"
       f"games since 2026-11-23 in graded file: {stats['games']}; no D price: {stats['no_price']}; unpaired D: {stats['no_pair']}; "
       f"late capture: {stats['late_capture']}; no model row: {stats['no_model_row']}; priced+scored: {priced - stats['no_model_row']}; "
       f"scored but no side cleared the rule: {stats['nopick']}\n"
       f"picks n={len(p)}: {w}-{l} ({w/max(len(p),1):.1%}) {u:+.2f}u ROI {u/max(len(p),1):.1%} vs avg BE {be:.1%}\n")
for s, q in p.groupby('side'):
    txt += f"  {s}: {(q.result=='win').sum()}-{(q.result=='loss').sum()} {q.units.sum():+.2f}u n={len(q)}\n"
for s, q in p.groupby(p.line):
    txt += f"  line {s:+}: {(q.result=='win').sum()}-{(q.result=='loss').sum()} {q.units.sum():+.2f}u n={len(q)}\n"
open(os.path.join(L.HERE, 'rebuilt_summary.txt'), 'w').write(txt)
print(txt)

"""Novig price list for one window pass (display only; added 2026-12-19 at yinzerduck's request; never changes picks, gates or sheets).
Usage: python3 novig/novig_post.py YYYYMMDD HHMM
Sides: the majority list's 5+ of 7 sides for this pass (majority/flags_log.csv) at any posted DK price. The user removed the price band on 2026-12-28.
The in_band column remains in the log only as a descriptive record of the old price range; it no longer filters the list. Fair = DK no-vig P(side) from the
D snapshot. Post at = fair minus 2 probability points (resting order, fee-free pregame). Take = any offer at fair or better.
Never take worse than the DK price. Writes picks/<DATE>_<HHMM>_novig.txt and appends novig/post_log.csv."""
import os, sys, datetime as dt
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); CUSHION = 0.02; BAND = -150
def american(p):
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)
def fmt(a): return f'+{a}' if a > 0 else str(a)
DATE, HHMM = sys.argv[1], sys.argv[2]; lid = f'{DATE}_{HHMM}'
P = pd.read_csv(os.path.join(ROOT, 'picks', f'{DATE}_D_{HHMM}.csv'))
F = pd.read_csv(os.path.join(ROOT, 'majority', 'flags_log.csv')); F = F[(F.list_id == lid) & (F.agrees_n >= 5)]
rows = []
for r in F.itertuples():
    m = P[(P.nhl_id == r.nhl_id) & (P.line == r.line)]
    if m.empty: continue
    m = m.iloc[0]; over = str(r.side).upper() == 'OVER'
    dk = int(float(str(m.over if over else m.under).replace('+', ''))); p = float(m.nv_over if over else 1 - m.nv_over)
    rows.append(dict(list_id=lid, game=r.game, player=r.player, side=r.side.upper(), line=r.line, agrees_n=r.agrees_n, dk=dk, in_band=dk >= BAND,
                     fair_p=round(p, 4), fair=american(p), post_p=round(p - CUSHION, 4), post=american(p - CUSHION), written_utc=dt.datetime.now(dt.timezone.utc).isoformat()))
R = pd.DataFrame(rows)
out = [f'Novig list {lid}: 5+ of 7 sides, all prices. Prices in both Novig formats: multiplier (x = dollars back per $1; HIGHER is better for you) and precise percentage (price per $1 payout; LOWER is better for you). Post = resting order at fair minus 2 pts; take any offer at fair or better; never worse than DK. UNDER 1.5 = the "fewer than 2" side; OVER 1.5 = "2+".']
B = R
if B.empty: out.append('No 5+ of 7 sides on this pass.')
for r in B.itertuples():
    dkx = 1 + (r.dk / 100 if r.dk > 0 else 100 / -r.dk)
    out.append(f'- {r.player} {r.side} {r.line} ({r.game}, {r.agrees_n} of 7): post at {1 / r.post_p:.2f}x / {r.post_p * 100:.1f}% | take at {1 / r.fair_p:.2f}x / {r.fair_p * 100:.1f}% or better | DK {dkx:.2f}x / {100 / dkx:.1f}% ({fmt(r.dk)})')
txt = '\n'.join(out) + '\n'; open(os.path.join(ROOT, 'picks', f'{lid}_novig.txt'), 'w').write(txt); print(txt, end='')
if len(R):
    L = os.path.join(HERE, 'post_log.csv')
    if os.path.exists(L):  # first write per list/player/side/line wins (reruns don't duplicate)
        old = pd.read_csv(L); k = lambda d: d.list_id.astype(str) + '|' + d.player + '|' + d.side + '|' + d.line.astype(str); R = R[~k(R).isin(set(k(old)))]
    if len(R): R.to_csv(L, mode='a', header=not os.path.exists(L), index=False)

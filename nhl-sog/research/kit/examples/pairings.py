"""Pairing / line-slot drill (IDEAS rows 40-41, 2027-01-01).

5+ of 7 list sides joined to the DailyFaceoff slot each pass saw (GATE `ev_base` d1-d3 / f1-f4, `pp_base`), then
edge = hit - DK no-vig at D with a game-clustered bootstrap; plus beyond-model / beyond-DK tests on all graded lines.
In-sample and exploratory (about 30 slices): the IDEAS bar is |z| >= 3.

Run from nhl-sog/:  python3 -m research.kit.examples.pairings
"""
import glob, os
import numpy as np
import pandas as pd
from research.kit import data, stats


def gate_slots():
    G = []
    for f in sorted(glob.glob('picks/*_GATE.csv')):
        try:
            g = pd.read_csv(f, usecols=lambda c: c in ('nhl_id', 'line', 'ev_base', 'pp_base'))
        except Exception:
            continue
        g['slate'] = int(os.path.basename(f)[:8])
        G.append(g)
    G = pd.concat(G).dropna(subset=['nhl_id']).drop_duplicates(['slate', 'nhl_id', 'line'])   # first pass per slate
    G['nhl_id'] = G.nhl_id.astype(int)
    return G


def rec(S, lab):
    if len(S) < 12:
        return
    b = stats.boot(((S.hit - S.nv) * 100).values, S.gameId.values)
    print(f"{lab:32s} {int((S.result == 'W').sum()):3d}-{int((S.result == 'L').sum()):<3d} {S.u.sum():+6.1f}u  "
          f"edge {b['mean']:+5.1f} ({b['lo']:+5.1f} to {b['hi']:+5.1f})  z {b['z']:+.2f}  n {len(S)}")


def main():
    G = gate_slots()
    M = data.majority()
    M = M[M.result.isin(['W', 'L'])].copy()
    M['u'] = pd.to_numeric(M.units, errors='coerce')
    M['slate'] = M.slate.astype(int); M['nhl_id'] = M.nhl_id.astype(int)
    M = M.merge(G, on=['slate', 'nhl_id', 'line'], how='left')
    isD = M.pos_x.astype(str).str.upper().str.startswith('D') | M.ev_base.astype(str).str.startswith('d')
    print(f'5+ of 7 sides {len(M)}, with a slot {M.ev_base.notna().sum()}')
    rec(M[isD], 'defensemen'); rec(M[~isD], 'forwards')
    for k, S in M[isD].groupby(M.ev_base.fillna('n/a')):
        rec(S, f'D pair {k}')
    for k, S in M[isD].groupby(M.pp_base.fillna('none')):
        rec(S, f'D power play {k}')
    for k, S in M[~isD].groupby(M.ev_base.fillna('n/a')):
        rec(S, f'F line {k}')
    B = M[M.ev_base.isin(['f3', 'f4'])]
    rec(B[B.side == 'OVER'], 'bottom-six F overs')

    L = data.lines().copy()
    L['slate'] = L.slate.astype(int); L['nhl_id'] = L.nhl_id.astype(int)
    L = L.merge(G, on=['slate', 'nhl_id', 'line'], how='left')
    L['isD'] = (L.pos.astype(str).str.upper().str.startswith('D') | L.ev_base.astype(str).str.startswith('d')).astype(float)
    L['bottom6'] = L.ev_base.isin(['f3', 'f4']).astype(float)
    print(f'\nall graded lines {len(L)}')
    for x in ('isD', 'bottom6'):
        bm, bk = stats.beyond_model(L, x, standardize=False), stats.beyond_market(L, x, standardize=False)
        print(f"{x:8s} beyond model coef {float(bm['coef']):+.3f} z {float(bm['z']):+.2f} | beyond DK coef {float(bk['coef']):+.3f} z {float(bk['z']):+.2f}")


if __name__ == '__main__':
    main()

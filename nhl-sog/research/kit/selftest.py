"""Check the kit reproduces results already established by the Dec 29-30 reviews (fixed windows, so they shouldn't move).
Run from nhl-sog/:  python3 -m research.kit.selftest [--votes]     (--votes also rebuilds the 7 votes: a few minutes)"""
import os, sys
import numpy as np, pandas as pd
from . import data, stats
from .paths import nhl

CHECKS = []


def check(name, got, want, tol):
    ok = abs(got - want) <= tol
    CHECKS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}: got {got:.4g}, expected {want:.4g} (+-{tol:g})")


def main():
    # 1. Over 1.5 at 5+ of 7, Nov 5-Dec 27 (pick_rule_test backtest / vote audit): n 243, edge +8.0, hit 63.4 vs 55.4
    M = data.majority('20261105', '20261227')
    o15 = M[M.side.eq('OVER') & (M.line == 1.5)]
    check('O1.5 5+ sides', len(o15), 243, 0)
    check('O1.5 5+ edge (pts)', o15.edge.mean() * 100, 8.0, 0.1)
    check('O1.5 5+ hit %', o15.hit.mean() * 100, 63.4, 0.1)

    # 2. Model edge >= 4 pts, all OK lines Oct 17-Dec 27: edge +2.8, CLV +0.24
    L = data.lines('20261017', '20261227')
    S = data.side_view(L, 'MODEL', edge_cut=0.04)
    check('model edge 4+ edge (pts)', S.edge.mean() * 100, 2.8, 0.15)
    check('model edge 4+ CLV (pts)', stats.boot(S.clv, S.gameId)['mean'] * 100, 0.24, 0.02)

    # 3. The champion's mean is too spread out: Poisson slope of shots on ln(mu) about 0.88 (review: 0.876, z -3.4)
    d = L[L.mu > 0]
    r = stats.beyond_model(d.assign(lmu=np.log(d.mu)), 'lmu', standardize=False)
    check('spread slope (1 + coef)', 1 + r['coef'], 0.876, 0.03)

    # 4. Pooled shot rate beyond the model (rate review V7: coefficient about 0.53, z about 5.1)
    sys.path.insert(0, nhl('sidecars', 'cal2'))
    from common_cal2 import load_logs, pooled
    P = pooled(load_logs(), set(zip(d.nhl_id, d.gameId)))
    d2 = d.merge(P, left_on=['nhl_id', 'gameId'], right_on=['playerId', 'gameId'])
    d2 = d2[d2.mu_pool > 0].assign(lpool=lambda x: np.log(x.mu_pool / x.mu))
    r = stats.beyond_model(d2, 'lpool', standardize=False)
    check('pooled rate coef', r['coef'], 0.53, 0.05)
    check('pooled rate z', r['z'], 5.1, 0.4)

    # 5. Optional: rebuilt votes match the logged agrees_n on every graded 5+ side
    if '--votes' in sys.argv:
        V = data.votes()
        S5 = pd.read_csv(nhl('majority', 'graded_sides.csv'), dtype={'date': str, 'list_id': str})
        S5 = S5[(S5.date <= '20261227')]
        S5['hhmm'] = S5.list_id.str.split('_').str[1]
        from .votes import by_pass
        B = by_pass()
        m = S5.merge(B, on=['date', 'hhmm', 'nhl_id', 'line', 'side'], how='left')
        miss = m.agrees_rec.isna()
        m2 = S5[miss.values].drop(columns='hhmm').merge(B[B.hhmm == ''].drop(columns='hhmm'),
                                                        on=['date', 'nhl_id', 'line', 'side'], how='left')
        mm = pd.concat([m[~miss], m2]); mm = mm[mm.agrees_rec.notna()]
        check('vote rebuild exact-match share', float((mm.agrees_rec == mm.agrees_n).mean()), 1.0, 0.0)
        check('vote rebuild sides matched', len(mm), 2325, 0)
        print(f'      (votes table: {len(V):,} sides, {V.slate.min()} to {V.slate.max()})')

    print(f'\n{sum(CHECKS)} of {len(CHECKS)} checks passed')
    sys.exit(0 if all(CHECKS) else 1)


if __name__ == '__main__':
    main()

"""Example study with the kit (Dec 31, 2026): should the line-move vote be dropped or flipped?

PRE-DECLARED (written before running):
  Background: the Dec 29 vote audit found sides the move vote favors lose closing-line value (-0.16 pts, z -7).
  Sample: every side the model scored, earliest pass, Oct 17-Dec 29 (data.votes()). Edge uses status OK / VOID_noC;
          CLV uses status OK with the same line at close.
  Rules compared (4 tests = 2 comparisons x 2 metrics):
    A  current: 5+ of 7 votes positive
    B  drop:    5+ of the other 6 votes positive (move ignored)
    C  flip:    5+ of 7 with the move vote's sign reversed
  Metrics: edge (hit - DK no-vig at D) and CLV, game-clustered bootstrap; B - A and C - A resample shared games jointly.
  Caveat: the audit that motivated this used Oct 17-Dec 27, so only Dec 28-29 is new data: in-sample, not evidence.
Run from nhl-sog/:  python3 -m research.kit.examples.move_vote [--log]
"""
import sys
import numpy as np
from research.kit import data, stats, ledger

SIG = ['champ', 'chal', 'shrunk', 'toi', 'opp', 'lineup']


def main():
    V = data.votes()
    other = sum((V[f'sig_{s}'] > 0).astype(int) for s in SIG)
    rules = {'A current 5+ of 7': V.agrees >= 5,
             'B drop move (5+ of 6)': other >= 5,
             'C flip move (5+ of 7)': (other + (V.sig_move < 0).astype(int)) >= 5}
    rows, sets = [], {}
    for k, m in rules.items():
        X = V[m]; sets[k] = X; rows.append(stats.rule_summary(X, k))
    print(f'Sides scored: {len(V):,}, {V.slate.min()} to {V.slate.max()}\n')
    print(stats.table(rows, ['rule', 'n', 'games', 'hit', 'market', 'edge', 'clv']))
    A = sets['A current 5+ of 7']
    print('\nDifferences vs A (pts):')
    for k in ('B drop move (5+ of 6)', 'C flip move (5+ of 7)'):
        X = sets[k]
        for metric in ('edge', 'clv'):
            d = stats.boot_two(X[metric], X.gameId, A[metric], A.gameId)
            print(f'  {k[:1]} - A {metric}: {d["mean"]*100:+.2f} ({d["lo"]*100:+.2f} to {d["hi"]*100:+.2f}), z {d["z"]:+.1f}')
            if '--log' in sys.argv:
                ledger.log('move_vote_2026-12-31', f'{k[:1]}-A {metric}', len(X), d['mean'], d['z'], note='in-sample; see examples/move_vote.py')
    print('\nHow often the move vote decides a 5+ side:')
    print(f'  in A not B (move pushed it over): {int((rules["A current 5+ of 7"] & ~rules["B drop move (5+ of 6)"]).sum())}')
    print(f'  in B not A (move held it back):  {int((~rules["A current 5+ of 7"] & rules["B drop move (5+ of 6)"]).sum())}')


if __name__ == '__main__':
    main()

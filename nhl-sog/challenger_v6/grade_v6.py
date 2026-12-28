"""Grade challenger v6's forward log against graded/<slate>.csv (status OK only) and write challenger_v6/forward_summary.md.
Usage: python3 challenger_v6/grade_v5.py [--log PATH] [--out PATH]
Counts only lines written before puck drop, scored at or after FORWARD_START. Log loss of P(over at the DK line);
differences use a game-clustered bootstrap (2,000 draws, seed 5). Decision rules are in PREREG.md."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_v6 import ROOT
HERE = os.path.dirname(os.path.abspath(__file__))
FORWARD_START = '2026-12-19T12:00:00+00:00'   # 4:00 AM PT Dec 19 (first v6 pass is Saturday's first window pass)
MIN_LINES, MIN_GAMES, END_DATE = 1500, 100, '20270131'
args = sys.argv[1:]
LOG = args[args.index('--log') + 1] if '--log' in args else os.path.join(HERE, 'forward_log.csv')
OUT = args[args.index('--out') + 1] if '--out' in args else os.path.join(HERE, 'forward_summary.md')
FS = args[args.index('--since') + 1] if '--since' in args else FORWARD_START
L = pd.read_csv(LOG, dtype={'event': str})
L = L[L.written_before_start.astype(str) == 'True']
L = L[pd.to_datetime(L.scored_utc, utc=True) >= pd.Timestamp(FS)]
G = []
for s in sorted(L.slate.astype(str).unique()):
    f = os.path.join(ROOT, 'graded', f'{s}.csv')
    if os.path.exists(f): G.append(pd.read_csv(f)[['nhl_id', 'gameId', 'line', 'actual', 'status']])
if not G: sys.exit('no graded slates yet')
G = pd.concat(G).drop_duplicates(['nhl_id', 'gameId', 'line'])
M = L.merge(G, on=['nhl_id', 'gameId', 'line'])
M = M[M.status == 'OK'].drop_duplicates(['nhl_id', 'gameId', 'line'])
y = (M.actual > M.line).astype(int).values
def ll(p): p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
cols = dict(champion='p_champ', v5_B='p_b', v6='p_v6', v6_blend='p_blend', DK_novig='nv_over')
LL = {k: ll(M[v]) for k, v in cols.items()}
rng = np.random.default_rng(5); games = M.gameId.values; ug = np.unique(games); idx = {g: np.where(games == g)[0] for g in ug}
def diff(a, b):
    d = LL[a] - LL[b]; bs = []
    for _ in range(2000):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))]); bs.append(d[ii].mean())
    return d.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
n, ng = len(M), len(ug)
done = n >= MIN_LINES and ng >= MIN_GAMES
lines = [f'# Challenger v6 forward summary', '', f'Graded lines {n} from {ng} games (window needs {MIN_LINES} lines and {MIN_GAMES} games, or ends {END_DATE}).',
         f'Slates {M.slate.min()} to {M.slate.max()}. Status: ' + ('WINDOW COMPLETE: apply PREREG decision rules' if done else 'INTERIM, report only'), '',
         '| Model | Log loss | Mean P(over) | Actual over rate |', '| --- | --- | --- | --- |']
for k, v in cols.items(): lines.append(f'| {k} | {LL[k].mean():.4f} | {M[v].mean():.3f} | {y.mean():.3f} |')
lines += ['', '| Comparison (negative = first is better) | Mean diff | 95% range |', '| --- | --- | --- |']
for a, b in (('v6', 'champion'), ('v6', 'v5_B'), ('v6_blend', 'DK_novig'), ('v6', 'DK_novig'), ('champion', 'DK_novig')):
    m, lo, hi = diff(a, b); lines.append(f'| {a} vs {b} | {m:+.4f} | {lo:+.4f} to {hi:+.4f} |')
open(OUT, 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))

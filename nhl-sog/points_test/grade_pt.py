"""Grade the points/assists paper test's forward log; writes points_test/forward_summary.md and forward_summary.json.
Usage (from nhl-sog/, after extra_markets/grade_extra_nhl.py): python3 points_test/grade_pt.py [--log PATH] [--since ISO]
Counts lines written before puck drop and scored at or after FORWARD_START. Results come from NHL box scores (player_box.csv, matched on
the player's NHL id and the slate date; a player with no box row did not play and has no result), per the 2027-01-01 amendment in
PREREG.md. --results extra uses the original source, extra_markets/graded/nhl_<market>.csv, for comparison. Log loss of P(over); differences
use a game-clustered bootstrap (2,000 draws, seed 5). Paper bets: market + defense side with edge >= 2 points over the D price's
implied probability, price -150 or better, 1 unit at the D price. Decision rules are in PREREG.md."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_pt import ROOT, am2p, PB
HERE = os.path.dirname(os.path.abspath(__file__))
FORWARD_START = '2026-12-19T12:00:00+00:00'   # 4:00 AM PT Dec 19 (first pass is Saturday's first window pass)
MIN_LINES, MIN_GAMES, END_DATE, EDGE, BAND = 6000, 200, '20270131', 0.02, -150
args = sys.argv[1:]
LOG = args[args.index('--log') + 1] if '--log' in args else os.path.join(HERE, 'forward_log.csv')
FS = args[args.index('--since') + 1] if '--since' in args else FORWARD_START
RESULTS = args[args.index('--results') + 1] if '--results' in args else 'box'
OUTMD, OUTJS = os.path.join(HERE, 'forward_summary.md'), os.path.join(HERE, 'forward_summary.json')
base = dict(name='Assists/points test: market + defense, player model', start=FS[:10], target_lines=MIN_LINES, target_games=MIN_GAMES, end='2027-01-31', lines=0, games=0)
if not os.path.exists(LOG): json.dump(base, open(OUTJS, 'w')); sys.exit('no forward log yet')
L = pd.read_csv(LOG, dtype={'event': str, 'espn_id': str})
L = L[(L.written_before_start.astype(str) == 'True') & (pd.to_datetime(L.scored_utc, utc=True) >= pd.Timestamp(FS))]
if RESULTS == 'extra':   # original source (PREREG before the 2027-01-01 amendment)
    G = []
    for mk in ('points', 'assists'):
        E = pd.read_csv(os.path.join(ROOT, 'extra_markets', 'graded', f'nhl_{mk}.csv'), dtype={'event': str, 'espn_id': str})
        E = E[(E.bet_type == 'ou') & (E.side == 'over') & E.actual.notna() & ~E.result.astype(str).str.lower().str.startswith('void')]
        G.append(E[['event', 'espn_id', 'line', 'actual']].assign(market=mk))
    M = L.merge(pd.concat(G).drop_duplicates(['event', 'espn_id', 'market', 'line']), on=['event', 'espn_id', 'market', 'line'])
else:   # 2027-01-01 amendment: NHL box scores; the slate date is the game date (lines are scored on game day)
    P = pd.read_csv(PB)
    P = P.assign(gameDate=P.gameDate.astype(str).str[:10], playerId=pd.to_numeric(P.playerId, errors='coerce'))
    P = P.dropna(subset=['playerId']).drop_duplicates(['gameDate', 'playerId'], keep='last')
    P['points'], P['assists'] = P.goals + P.assists, P.assists
    R = P.melt(id_vars=['gameDate', 'playerId'], value_vars=['points', 'assists'], var_name='market', value_name='actual')
    L = L.assign(gameDate=pd.to_datetime(L.slate.astype(str)).dt.strftime('%Y-%m-%d'), playerId=pd.to_numeric(L.nhl_id, errors='coerce'))
    M = L.merge(R.dropna(subset=['actual']), on=['gameDate', 'playerId', 'market'])
if M.empty: json.dump(base, open(OUTJS, 'w')); sys.exit('no graded lines yet')
y = (M.actual > M.line).astype(int).values
def ll(p): p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
cols = dict(DK_novig='nv_over', market_defense='p_md', player_model='p_pl', player_blend='p_plb'); LL = {k: ll(M[v]) for k, v in cols.items()}
ev = M.event.values; ug = np.unique(ev); idx = {g: np.where(ev == g)[0] for g in ug}
def boot(vals, mask=None, n=2000):
    rng = np.random.default_rng(5); v = vals if mask is None else np.where(mask, vals, np.nan); b = []
    for _ in range(n):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))]); b.append(np.nanmean(v[ii]))
    return float(np.nanmean(v)), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))
comps = [('market_defense', 'DK_novig', None, 'Market + defense minus DraftKings (primary)'),
         ('market_defense', 'DK_novig', M.market.values == 'points', 'Market + defense minus DraftKings, points'),
         ('market_defense', 'DK_novig', M.market.values == 'assists', 'Market + defense minus DraftKings, assists'),
         ('player_model', 'DK_novig', None, 'Player model minus DraftKings'), ('player_blend', 'DK_novig', None, '25/75 player blend minus DraftKings')]
res = []
for a, b, mask, label in comps:
    d, lo, hi = boot(LL[a] - LL[b], mask); res.append(dict(label=label, diff=round(d, 5), lo=round(lo, 5), hi=round(hi, 5)))
# paper bets
B = []
for r, yy in zip(M.itertuples(), y):
    po, pu = float(str(r.over).replace('+', '')), float(str(r.under).replace('+', ''))
    eo, eu = r.p_md - am2p(po), (1 - r.p_md) - am2p(pu)
    side, price, e = ('over', po, eo) if eo >= eu else ('under', pu, eu)
    if e >= EDGE and price >= BAND:
        win = (yy == 1) if side == 'over' else (yy == 0)
        B.append(dict(event=r.event, side=side, win=int(win), units=(price / 100 if price > 0 else 100 / -price) if win else -1.0))
B = pd.DataFrame(B)
bets = dict(n=int(len(B)), w=int(B.win.sum()) if len(B) else 0, units=round(float(B.units.sum()), 2) if len(B) else 0.0, roi=None, lo=None, hi=None)
if len(B) >= 20:
    g = B.groupby('event').units.agg(['sum', 'size']); rng = np.random.default_rng(5); bs = []
    for _ in range(2000):
        x = g.sample(len(g), replace=True, random_state=rng.integers(1e9)); bs.append(x['sum'].sum() / x['size'].sum())
    bets.update(roi=round(float(B.units.mean()), 4), lo=round(float(np.percentile(bs, 2.5)), 4), hi=round(float(np.percentile(bs, 97.5)), 4))
n, ng = len(M), len(ug); done = n >= MIN_LINES and ng >= MIN_GAMES
out = dict(base, lines=int(n), games=int(ng), slates=[str(M.slate.min()), str(M.slate.max())], complete=bool(done), comparisons=res, paper_bets=bets,
           mean_logloss={k: round(float(v.mean()), 5) for k, v in LL.items()})
json.dump(out, open(OUTJS, 'w'), indent=1)
md = ['# Points/assists paper test: forward summary', '', f'Graded lines {n} from {ng} games (window needs {MIN_LINES} lines and {MIN_GAMES} games, or ends {END_DATE}). '
      f'Slates {M.slate.min()} to {M.slate.max()}. Status: ' + ('WINDOW COMPLETE: apply PREREG decision rules' if done else 'INTERIM, report only'), '',
      '| Comparison (negative = first is better) | Mean log loss diff | 95% range |', '| --- | --- | --- |'] + \
     [f"| {c['label']} | {c['diff']:+.4f} | {c['lo']:+.4f} to {c['hi']:+.4f} |" for c in res] + ['',
      f"Paper bets (market + defense, edge >= 2 pts, price -150 or better): {bets['w']}-{bets['n'] - bets['w']}, {bets['units']:+.2f}u" +
      (f", ROI {bets['roi'] * 100:+.1f}% [{bets['lo'] * 100:+.0f}%, {bets['hi'] * 100:+.0f}%]" if bets['roi'] is not None else '')]
open(OUTMD, 'w').write('\n'.join(md) + '\n'); print('\n'.join(md))

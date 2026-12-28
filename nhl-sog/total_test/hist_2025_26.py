"""2025-26 historical check (no prop prices exist): champion-recipe P(over) at a proxy line vs DraftKings open game total.
Paper only."""
import pandas as pd, numpy as np, sys
from scipy import stats
sys.path.insert(0, '/workspace/tester1-review/shot_attempts_20261109')
import teams as TM
OUT = '/workspace/nhl-sog/total_test'
P = pd.read_pickle('/workspace/nhl-feature-tests-20261103/preds_2025_26.pkl')
S = pd.read_pickle('/workspace/nhl-sog/data/s2025.pkl')
S = S[['gameId', 'playerId', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad', 'gameDate']].drop_duplicates(['gameId', 'playerId'])
P = P.merge(S, on=['gameId', 'playerId'], how='left', suffixes=('', '_s'))
P['home'] = np.where(P.homeRoad == 'H', P.teamAbbrev, P.opponentTeamAbbrev)
P['gdate'] = pd.to_datetime(P.date).dt.strftime('%Y-%m-%d')
T = pd.read_csv('/workspace/nhl-sog/cache_t1/espn_totals.csv', dtype={'event': str})
T = T[T['mode'] == 's2025'].copy()
T['home'] = [TM.T.get(TM.home_of(x), (None,))[0] for x in T.game]
T['gdate'] = (pd.to_datetime(T.start_utc, utc=True) - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
T['tot_open'] = T.open_total
dup = T.duplicated(['home', 'gdate'], keep=False).sum()
print('s2025 totals rows', len(T), 'dup home+date keys', dup, 'providers', T.provider.value_counts(dropna=False).to_dict())
T = T.drop_duplicates(['home', 'gdate'])
P = P.merge(T[['home', 'gdate', 'tot_open', 'close_total', 'provider']], on=['home', 'gdate'], how='left')
print('player-games', len(P), 'games', P.gameId.nunique(), 'matched total', P.tot_open.notna().sum(), 'games matched', P[P.tot_open.notna()].gameId.nunique())
K = 21.864496795480857
P['line'] = np.floor(P.mu_base) + 0.5
P['p_over'] = 1 - stats.nbinom.cdf(np.floor(P.line), K, K / (K + P.mu_base))
P['over_hit'] = (P.shots > P.line).astype(int)
P['push_na'] = 0
P = P[P.tot_open.notna()].copy()
P['bucket'] = np.where(P.tot_open <= 5.5, '<=5.5', np.where(P.tot_open == 6.0, '6.0', '>=6.5'))
P['mv_close'] = P.close_total - P.tot_open
rows = []
for b, x in P.groupby('bucket'):
    rows.append(dict(bucket=b, rows=len(x), games=x.gameId.nunique(), over_hit=x.over_hit.mean(), champ_p_over=x.p_over.mean(),
                     res_champ=(x.over_hit - x.p_over).mean(), mean_shots=x.shots.mean(), mean_mu=x.mu_base.mean(),
                     shots_minus_mu=(x.shots - x.mu_base).mean()))
for b, x in P.groupby(np.where(P.mv_close > 0, 'close moved up', np.where(P.mv_close < 0, 'close moved down', 'close flat'))):
    rows.append(dict(bucket='(descriptive, close) ' + b, rows=len(x), games=x.gameId.nunique(), over_hit=x.over_hit.mean(), champ_p_over=x.p_over.mean(),
                     res_champ=(x.over_hit - x.p_over).mean(), mean_shots=x.shots.mean(), mean_mu=x.mu_base.mean(),
                     shots_minus_mu=(x.shots - x.mu_base).mean()))
R = pd.DataFrame(rows)
# game-clustered bootstrap CI on residual difference high - low
rng = np.random.default_rng(3)
g = P.groupby(['gameId', 'bucket']).apply(lambda x: pd.Series(dict(r=(x.over_hit - x.p_over).sum(), n=len(x))), include_groups=False).reset_index()
games = g.gameId.unique()
diffs = []
for _ in range(1000):
    pick = pd.Series(rng.choice(games, len(games))).value_counts()
    gg = g.merge(pick.rename('w'), left_on='gameId', right_index=True)
    hi = gg[gg.bucket == '>=6.5']; lo = gg[gg.bucket == '<=5.5']
    diffs.append((hi.r * hi.w).sum() / (hi.n * hi.w).sum() - (lo.r * lo.w).sum() / (lo.n * lo.w).sum())
print(R.round(4).to_string(index=False))
print('resid champ high minus low: 95% game-bootstrap CI', np.percentile(diffs, [2.5, 97.5]).round(4))
print('DK-provider only rows', (P.provider == 'DraftKings').sum())
R.to_csv(f'{OUT}/hist_2025_26_results.csv', index=False)
# DK only subset
x = P[P.provider == 'DraftKings']
print(x.groupby('bucket').apply(lambda x: pd.Series(dict(rows=len(x), over_hit=x.over_hit.mean(), res=(x.over_hit - x.p_over).mean())), include_groups=False).round(4))

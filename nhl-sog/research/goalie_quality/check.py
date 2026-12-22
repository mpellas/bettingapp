"""Exploratory check (IDEAS.md row 29): does starting-goalie quality move skater shots beyond the live model and DK?
Rules fixed before running (see IDEAS.md): starters from NHL boxscores (api-web gamecenter), quality = shrunk save % before
the game, (saves + 2000 x league sv%) / (shots against + 2000), current season only, all appearances. Inputs are expressed
as goalie WEAKNESS (minus the z-score), so a positive effect supports "weak goalies mean more shots".
  (a) opponent starter weakness, per SD
  (b) mean weakness of both starters, per SD
  (c) opponent starter is a backup: under 50% of his team's starts before the date, team has 5+ prior games
  (c2) same, with an opponent back-to-back control
Outcomes: shots beyond the live model mean (Poisson, offset log mu); over beyond DK no-vig (logistic, offset logit nv).
Game-clustered SE. Bar |z| >= 3. Sample: champion era (Oct 17 on), graded lines with status OK.
Usage (from nhl-sog/): python3 research/goalie_quality/check.py"""
import glob, json, os, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); os.chdir(ROOT)
DATA = os.path.join(HERE, 'data'); os.makedirs(DATA, exist_ok=True)
K = 2000; START = '20261017'

S26 = pd.read_pickle('data/s2026.pkl')
gids = sorted(int(g) for g in S26.gameId.unique() if str(g)[4:6] == '02')

def fetch(g):
    f = os.path.join(DATA, f'{g}.json')
    if os.path.exists(f): return
    subprocess.run(['curl', '-s', '--max-time', '30', '-o', f, f'https://api-web.nhle.com/v1/gamecenter/{g}/boxscore'])
with ThreadPoolExecutor(8) as ex: list(ex.map(fetch, gids))

rows = []
for g in gids:
    f = os.path.join(DATA, f'{g}.json')
    if not os.path.exists(f): continue
    d = json.load(open(f))
    for side in ('homeTeam', 'awayTeam'):
        for p in d.get('playerByGameStats', {}).get(side, {}).get('goalies', []):
            rows.append(dict(gameId=g, gameDate=d['gameDate'], team=d[side]['abbrev'], goalie=p['playerId'], starter=bool(p.get('starter')),
                             sa=int(p.get('shotsAgainst') or 0), sv=int(p.get('saves') or 0)))
GL = pd.DataFrame(rows).sort_values(['gameDate', 'gameId'])
print(f'boxscores: {GL.gameId.nunique()} of {len(gids)} games; goalie rows {len(GL)}')

# as-of (strictly before the game date) goalie and league numbers
dates = sorted(GL.gameDate.unique())
day_tot = GL.groupby('gameDate')[['sv', 'sa']].sum().reindex(dates).cumsum().shift(1).fillna(0)
lg = (day_tot.sv / day_tot.sa.replace(0, np.nan)).fillna(0.900)
gd = GL.groupby(['goalie', 'gameDate'])[['sv', 'sa']].sum().reset_index().sort_values(['goalie', 'gameDate'])
gd[['csv', 'csa']] = gd.groupby('goalie')[['sv', 'sa']].cumsum() - gd[['sv', 'sa']].values
ST = GL[GL.starter].copy()
ST = ST.merge(gd[['goalie', 'gameDate', 'csv', 'csa']], on=['goalie', 'gameDate'], how='left')
ST['lg'] = ST.gameDate.map(lg)
ST['q'] = (ST.csv + K * ST.lg) / (ST.csa + K)
# backup flag: share of the team's prior starts
ST = ST.sort_values(['team', 'gameDate', 'gameId'])
ST['team_prior'] = ST.groupby('team').cumcount()
ST['own_prior'] = ST.groupby(['team', 'goalie']).cumcount()
ST['backup'] = np.where(ST.team_prior >= 5, (ST.own_prior / ST.team_prior.replace(0, np.nan) < 0.5).astype(float), np.nan)
ST = ST.drop_duplicates(['gameId', 'team'])
starter = ST.set_index(['gameId', 'team'])

# sample: champion-era graded lines
fr = [pd.read_csv(f).assign(slate=os.path.basename(f)[:8]) for f in sorted(glob.glob('graded/2026[01][0-9][0-9][0-9].csv')) if os.path.basename(f)[:8] >= START]
G = pd.concat(fr, ignore_index=True)
G = G[(G.status == 'OK') & G.actual.notna() & G.nv_over.between(0.01, 0.99) & (G.mu > 0)].copy()
G = G.merge(S26[['playerId', 'gameId', 'teamAbbrev', 'opponentTeamAbbrev', 'gameDate']], left_on=['nhl_id', 'gameId'], right_on=['playerId', 'gameId'], how='inner')
G['y'] = (G.actual > G.line).astype(float)
look = lambda col, team: [starter[col].get((g, t), np.nan) for g, t in zip(G.gameId, G[team])]
G['opp_q'] = look('q', 'opponentTeamAbbrev'); G['own_q'] = look('q', 'teamAbbrev'); G['opp_backup'] = look('backup', 'opponentTeamAbbrev')
tg = S26[['teamAbbrev', 'gameDate']].drop_duplicates(); tg['d'] = pd.to_datetime(tg.gameDate); tg = tg.sort_values(['teamAbbrev', 'd'])
tg['b2b'] = (tg.groupby('teamAbbrev').d.diff().dt.days == 1).astype(float); b2b = tg.set_index(['teamAbbrev', 'gameDate']).b2b
G['opp_b2b'] = [b2b.get((t, d), np.nan) for t, d in zip(G.opponentTeamAbbrev, G.gameDate)]
G = G[G.opp_q.notna() & G.own_q.notna()]
mq, sq = pd.concat([G.opp_q, G.own_q]).mean(), pd.concat([G.opp_q, G.own_q]).std()
G['opp_weak'] = -(G.opp_q - mq) / sq
G['both_weak'] = (-(G.opp_q - mq) / sq - (G.own_q - mq) / sq) / 2
G['both_weak'] = G.both_weak / G.both_weak.std()
print(f'sample: {len(G):,} lines, {G.gameId.nunique()} games, {G.slate.min()} to {G.slate.max()}; '
      f'opponent backups in {int(G.drop_duplicates(["gameId", "opponentTeamAbbrev"]).opp_backup.sum())} team-games; '
      f'shrunk sv% SD {sq:.4f} (range {pd.concat([G.opp_q, G.own_q]).min():.3f} to {pd.concat([G.opp_q, G.own_q]).max():.3f})')

def glm(y, X, off, groups, fam):
    X = np.column_stack([np.ones(len(y))] + [np.asarray(c, float) for c in X]); b = np.zeros(X.shape[1])
    for _ in range(50):
        eta = off + X @ b; m = np.exp(eta) if fam == 'pois' else 1 / (1 + np.exp(-eta)); w = m if fam == 'pois' else m * (1 - m)
        H = (X * w[:, None]).T @ X; step = np.linalg.solve(H, X.T @ (y - m)); b = b + step
        if np.abs(step).max() < 1e-10: break
    Sg = pd.DataFrame(X * (y - m)[:, None]).groupby(np.asarray(groups)).sum().values
    Hi = np.linalg.inv(H); V = Hi @ (Sg.T @ Sg) @ Hi
    return b[1], np.sqrt(V[1, 1]), w.mean()

out = []
for lab, cols in (('(a) Opponent starter weakness, per SD', ['opp_weak']), ('(b) Both starters\' weakness, per SD', ['both_weak']),
                  ('(c) Opponent starter is a backup', ['opp_backup']), ('(c2) Backup, opponent back-to-back control', ['opp_backup', 'opp_b2b'])):
    X = G.dropna(subset=cols)
    bs, ss, _ = glm(X.actual.values.astype(float), [X[c] for c in cols], np.log(X.mu.values), X.gameId.values, 'pois')
    bo, so, w = glm(X.y.values, [X[c] for c in cols], np.log(X.nv_over / (1 - X.nv_over)).values, X.gameId.values, 'logit')
    out.append(dict(input=lab, n=len(X), games=X.gameId.nunique(), shots_pct=np.expm1(bs) * 100, shots_lo=np.expm1(bs - 1.96 * ss) * 100,
                    shots_hi=np.expm1(bs + 1.96 * ss) * 100, z_shots=bs / ss, over_pts=bo * w * 100, over_lo=(bo - 1.96 * so) * w * 100,
                    over_hi=(bo + 1.96 * so) * w * 100, z_over=bo / so))
R = pd.DataFrame(out)
pd.set_option('display.width', 250); print(R.round(2).to_string(index=False))
R.round(3).to_csv(os.path.join(HERE, 'results.csv'), index=False)

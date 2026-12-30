"""Shared code for the cal2 paper layer (PREREG.md): game-log loading and the pooled shot rate.

Pooled rate (shots per hour of ice time) for a player before a game, using only his earlier regular-season games:
    rate = max((sum_j w_j * shots_j + A * m) / (sum_j w_j * hours_j + A), floor)
    w_j  = 2^(-g_j / H) * R^(seasons back), g_j = games back (1 = his previous game)
    m    = frozen prior rate for his position and ice-time tier (tier from his previous <= 10 games' average TOI)
    mu_pool = rate * (average TOI of his previous <= 5 games, in hours)
Constants come from config.json. Paper only; reads game logs, writes nothing.
"""
import json, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
NHL = os.path.dirname(os.path.dirname(HERE))          # nhl-sog/
REPO = os.path.dirname(NHL)
CFG = json.load(open(os.path.join(HERE, 'config.json')))
COLS = ['playerId', 'gameId', 'gameDate', 'season', 'shots', 'timeOnIcePerGame', 'positionCode']


def load_logs():
    """All seasons in config. Box layout: nhl-sog/data/s<yr>.pkl. Public-repo layout: data/nhl/<yr>/skater_shots.parquet."""
    parts = []
    for y in CFG['pool']['seasons_used']:
        pk = os.path.join(NHL, 'data', f's{y}.pkl')
        pq = os.path.join(REPO, 'data', 'nhl', str(y), 'skater_shots.parquet')
        if os.path.exists(pk):
            d = pd.read_pickle(pk)
        elif os.path.exists(pq):
            d = pd.read_parquet(pq)
        else:
            raise SystemExit(f'missing game logs for season {y}')
        if 'season' not in d:
            d['season'] = y
        parts.append(d[COLS])
    df = pd.concat(parts, ignore_index=True).drop_duplicates(['playerId', 'gameId'])
    df['gameDate'] = df.gameDate.astype(str).str[:10]
    return df.sort_values(['gameDate', 'gameId']).reset_index(drop=True)


def pooled(df, keys=None):
    """Return a DataFrame (playerId, gameId, rate, toi5_min, tier, mu_pool) for each game row of the target season
    (optionally only rows in `keys`, a set of (playerId, gameId)). Every value uses only that player's earlier games."""
    P = CFG['pool']
    d = 2.0 ** (-1.0 / P['half_life_games']); rho = P['season_weight']; A = P['prior_hours']
    tgt = P['applies_to_season']
    out = []
    for pid, g in df.groupby('playerId', sort=False):
        s = g.shots.to_numpy(float); t = g.timeOnIcePerGame.to_numpy(float) / 3600.0
        sea = g.season.to_numpy(int); gid = g.gameId.to_numpy(); isD = (g.positionCode.to_numpy() == 'D')
        toi_min = t * 60.0
        a_s = a_t = 0.0
        for c in range(len(g)):
            if c > 0:
                jump = sea[c] - sea[c - 1]
                f = d * (rho ** jump if jump > 0 else 1.0)
                a_s = f * (a_s + s[c - 1]); a_t = f * (a_t + t[c - 1])
            if sea[c] != tgt or (keys is not None and (pid, gid[c]) not in keys):
                continue
            pos = 'D' if isD[c] else 'F'
            prev10 = toi_min[max(0, c - P['tier_games']):c]
            prev5 = toi_min[max(0, c - P['toi_games']):c]
            if len(prev10):
                tier = int(np.digitize(prev10.mean(), P['tier_cuts_min'][pos]))
                m = P['prior_rate_by_tier'][pos][tier]
            else:
                tier, m = -1, P['prior_rate_no_tier'][pos]
            rate = max((a_s + A * m) / (a_t + A), P['rate_floor'])
            toi5 = prev5.mean() if len(prev5) else np.nan
            out.append((pid, gid[c], rate, toi5, tier, rate * toi5 / 60.0))
    return pd.DataFrame(out, columns=['playerId', 'gameId', 'rate', 'toi5_min', 'tier', 'mu_pool'])


def layer_mu(mu, mu_pool):
    mu = np.asarray(mu, float); mp = np.asarray(mu_pool, float)
    return np.exp(CFG['b0'] + CFG['b1'] * np.log(mu) + CFG['b2'] * np.log(mp / mu))

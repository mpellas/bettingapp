"""Statistics used for every test, so all results are comparable.

Bootstrap: resample whole games (gameId), 2,000 draws, seed 5, unless told otherwise.
GLMs: cluster-robust (sandwich) standard errors by game.
  beyond_model(df, x):  Poisson GLM of actual shots with offset log(mu)       -> does x predict shots the model misses?
  beyond_market(df, x): logistic GLM of over hit with offset logit(nv_over)   -> does x predict overs DK misses?
"""
import numpy as np, pandas as pd
from scipy import stats as _st
from .paths import K_CHAMP

DRAWS, SEED = 2000, 5


def _cluster(v, g):
    v = np.asarray(v, float); g = np.asarray(g)
    k = ~np.isnan(v); v, g = v[k], g[k]
    ug, gi = np.unique(g, return_inverse=True)
    return np.bincount(gi, weights=v, minlength=len(ug)), np.bincount(gi, minlength=len(ug)).astype(float), len(v)


def boot(values, games, alpha=0.05, draws=DRAWS, seed=SEED):
    """Mean of `values` with a game-clustered bootstrap range. NaNs are dropped.
    Returns dict(mean, lo, hi, se, z, n, games)."""
    s, c, n = _cluster(values, games)
    if n == 0:
        return dict(mean=np.nan, lo=np.nan, hi=np.nan, se=np.nan, z=np.nan, n=0, games=0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(draws, len(s)))
    m = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1)
    mean = s.sum() / c.sum(); se = m.std(ddof=1)
    return dict(mean=mean, lo=np.percentile(m, 100 * alpha / 2), hi=np.percentile(m, 100 * (1 - alpha / 2)),
                se=se, z=mean / se if se > 0 else np.nan, n=n, games=len(s))


def boot_diff(a, b, games, **kw):
    """Paired difference mean(a - b) on the same rows (e.g. two models' log loss on the same lines)."""
    return boot(np.asarray(a, float) - np.asarray(b, float), games, **kw)


def fmt(r, scale=100, dp=1, unit=''):
    if not r or r.get('n', 0) == 0:
        return 'n 0'
    return f"{r['mean']*scale:+.{dp}f}{unit} ({r['lo']*scale:+.{dp}f} to {r['hi']*scale:+.{dp}f}), z {r['z']:+.1f}, n {r['n']:,}"


def glm(y, X, offset, groups, family='pois'):
    """GLM with offset; X without intercept (one is added). Returns DataFrame coef, se, z per column (cluster-robust)."""
    X = np.asarray(X, float)
    X = X[:, None] if X.ndim == 1 else X
    X = np.column_stack([np.ones(len(X)), X]); y = np.asarray(y, float); off = np.asarray(offset, float)
    b = np.zeros(X.shape[1])
    for _ in range(100):
        eta = off + X @ b
        m = np.exp(eta) if family == 'pois' else 1 / (1 + np.exp(-eta))
        w = m if family == 'pois' else m * (1 - m)
        H = (X * w[:, None]).T @ X; step = np.linalg.solve(H, X.T @ (y - m)); b = b + step
        if np.abs(step).max() < 1e-10:
            break
    S = pd.DataFrame(X * (y - m)[:, None]).groupby(np.asarray(groups)).sum().values
    Hi = np.linalg.inv(H); V = Hi @ (S.T @ S) @ Hi; se = np.sqrt(np.diag(V))
    return pd.DataFrame(dict(coef=b, se=se, z=b / se))


def _prep(df, x, standardize, controls):
    cols = [x] + list(controls or [])
    d = df.dropna(subset=cols + ['actual', 'mu', 'nv_over']).copy()
    X = d[cols].to_numpy(float)
    if standardize:
        X[:, 0] = (X[:, 0] - X[:, 0].mean()) / X[:, 0].std()
    return d, X


def beyond_model(df, x, standardize=True, controls=None):
    """Poisson GLM, offset log(mu). Effect = % change in shots per SD of x (or per unit if standardize=False)."""
    d, X = _prep(df, x, standardize, controls)
    r = glm(d.actual, X, np.log(d.mu), d.gameId, 'pois').iloc[1]
    return dict(x=x, n=len(d), games=d.gameId.nunique(), coef=r.coef, se=r.se, z=r.z,
                effect_pct=(np.exp(r.coef) - 1) * 100, lo_pct=(np.exp(r.coef - 1.96 * r.se) - 1) * 100,
                hi_pct=(np.exp(r.coef + 1.96 * r.se) - 1) * 100)


def beyond_market(df, x, standardize=True, controls=None):
    """Logistic GLM of over hit, offset logit(nv_over). Effect = points of over probability per SD at the mean."""
    d, X = _prep(df, x, standardize, controls)
    p = np.clip(d.nv_over.to_numpy(float), 1e-4, 1 - 1e-4)
    y = (d.actual > d.line).astype(float)
    r = glm(y, X, np.log(p / (1 - p)), d.gameId, 'logit').iloc[1]
    w = (p * (1 - p)).mean()
    return dict(x=x, n=len(d), games=d.gameId.nunique(), coef=r.coef, se=r.se, z=r.z,
                effect_pts=r.coef * w * 100, lo_pts=(r.coef - 1.96 * r.se) * w * 100, hi_pts=(r.coef + 1.96 * r.se) * w * 100)


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def nb_over(mu, line, k=K_CHAMP):
    mu = np.asarray(mu, float)
    return 1 - _st.nbinom.cdf(np.floor(np.asarray(line, float)), k, k / (k + mu))


def count_nll(mu, actual, k=K_CHAMP):
    """Negative log-likelihood of the actual shot count under NB(mu, k): the most powerful way to compare two means."""
    mu = np.asarray(mu, float)
    return -_st.nbinom.logpmf(np.asarray(actual, float), k, k / (k + mu))


def rule_summary(X, label=''):
    """Edge and CLV of a set of sides (output of data.side_view or data.majority)."""
    e, c = boot(X.edge, X.gameId), boot(X.clv, X.gameId)
    return dict(rule=label, n=len(X), games=X.gameId.nunique(), hit=X.hit.mean() * 100, market=X.nv.mean() * 100,
                edge=fmt(e), edge_z=e['z'], clv=fmt(c, dp=2), clv_z=c['z'], _edge=e, _clv=c)


def table(rows, cols):
    out = ['| ' + ' | '.join(cols) + ' |', '| ' + ' | '.join('---' for _ in cols) + ' |']
    for r in rows:
        out.append('| ' + ' | '.join(f'{r[c]:.1f}' if isinstance(r.get(c), float) else str(r.get(c, '')) for c in cols) + ' |')
    return '\n'.join(out)


def boot_two(a_vals, a_games, b_vals, b_games, alpha=0.05, draws=DRAWS, seed=SEED):
    """mean(a) - mean(b) for two sets of rows that may share games (e.g. two pick rules): resamples the union of games
    jointly, so shared games move together. Returns dict(mean, lo, hi, se, z)."""
    games = np.union1d(np.unique(a_games), np.unique(b_games)); pos = {g: i for i, g in enumerate(games)}

    def arr(v, g):
        v = np.asarray(v, float); g = np.asarray(g); k = ~np.isnan(v)
        s = np.zeros(len(games)); c = np.zeros(len(games))
        np.add.at(s, [pos[x] for x in g[k]], v[k]); np.add.at(c, [pos[x] for x in g[k]], 1)
        return s, c
    sa, ca = arr(a_vals, a_games); sb, cb = arr(b_vals, b_games)
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(games), size=(draws, len(games)))
    bd = sa[idx].sum(1) / np.maximum(ca[idx].sum(1), 1) - sb[idx].sum(1) / np.maximum(cb[idx].sum(1), 1)
    m = sa.sum() / ca.sum() - sb.sum() / cb.sum(); se = bd.std(ddof=1)
    return dict(mean=m, lo=np.percentile(bd, 100 * alpha / 2), hi=np.percentile(bd, 100 * (1 - alpha / 2)), se=se,
                z=m / se if se > 0 else np.nan, n=int(ca.sum() + cb.sum()), games=len(games))

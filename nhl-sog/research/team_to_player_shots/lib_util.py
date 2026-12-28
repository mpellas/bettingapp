#!/usr/bin/env python3
"""Shared helpers for the team-to-player SOG study."""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from pathlib import Path

HERE = Path("/workspace/nhl-sog/research/team_to_player_shots")
NHL = Path("/workspace/nhl-sog")
DATA = HERE / "data"
TABLES = HERE / "tables"
FIGS = HERE / "figures"
SEASON_OOS = 2026


def wilson(k, n, z=1.96):
    if n <= 0 or pd.isna(n):
        return (np.nan, np.nan, np.nan)
    k, n = float(k), float(n)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, mid - half, mid + half


def fmt_pct(x, digits=1):
    if x is None or (isinstance(x, float) and (np.isnan(x) or np.isinf(x))):
        return "n/a"
    return f"{100 * x:.{digits}f}%"


def fmt_wl(w, l, units=None):
    n = w + l
    p, lo, hi = wilson(w, n)
    s = f"{int(w)}-{int(l)} ({fmt_pct(p)}, 95% Wilson CI {fmt_pct(lo)}–{fmt_pct(hi)}; n={int(n)})"
    if units is not None and not (isinstance(units, float) and np.isnan(units)):
        s += f", {units:+.2f}u"
    if n < 30:
        s += " [SMALL SAMPLE]"
    return s


def icc_oneway(y, group):
    d = pd.DataFrame({"y": y, "g": group}).dropna()
    if d["g"].nunique() < 2 or len(d) < 10:
        return dict(icc=np.nan, k=d["g"].nunique(), N=len(d), n0=np.nan)
    n_i = d.groupby("g").size()
    ybar_i = d.groupby("g")["y"].mean()
    ybar = d["y"].mean()
    N = len(d)
    k = d["g"].nunique()
    ssb = ((ybar_i - ybar) ** 2 * n_i).sum()
    ssw = ((d["y"] - d["g"].map(ybar_i)) ** 2).sum()
    msb = ssb / (k - 1)
    msw = ssw / (N - k) if N > k else np.nan
    n0 = (N - (n_i.astype(float) ** 2).sum() / N) / (k - 1)
    denom = msb + (n0 - 1) * msw
    icc = (msb - msw) / denom if denom else np.nan
    return dict(icc=float(icc), k=int(k), N=int(N), n0=float(n0), msb=float(msb), msw=float(msw))


def r2_mse(y, pred):
    y = np.asarray(y, float)
    pred = np.asarray(pred, float)
    m = np.isfinite(y) & np.isfinite(pred)
    y, pred = y[m], pred[m]
    if len(y) < 5:
        return dict(n=int(m.sum()), mae=np.nan, rmse=np.nan, r2=np.nan, bias=np.nan)
    resid = y - pred
    sst = ((y - y.mean()) ** 2).sum()
    return dict(
        n=int(len(y)),
        mae=float(np.mean(np.abs(resid))),
        rmse=float(np.sqrt(np.mean(resid ** 2))),
        r2=float(1 - (resid ** 2).sum() / sst) if sst > 0 else np.nan,
        bias=float(resid.mean()),
    )


def ols_cluster(y, X, groups, add_const=True):
    X = pd.DataFrame(X).astype(float)
    y = pd.Series(y, index=X.index).astype(float)
    groups = pd.Series(groups, index=X.index)
    m = y.notna() & groups.notna() & X.notna().all(axis=1)
    y, X, groups = y[m], X[m], groups[m]
    if add_const:
        X = sm.add_constant(X, has_constant="add")
    fit = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": groups})
    out = []
    for name in X.columns:
        out.append(
            dict(
                term=name,
                coef=float(fit.params[name]),
                se=float(fit.bse[name]),
                p=float(fit.pvalues[name]),
                ci_lo=float(fit.conf_int().loc[name, 0]),
                ci_hi=float(fit.conf_int().loc[name, 1]),
            )
        )
    return fit, pd.DataFrame(out), dict(n=int(fit.nobs), r2=float(fit.rsquared), r2_adj=float(fit.rsquared_adj))


def brier_logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    m = np.isfinite(y) & np.isfinite(p)
    y, p = y[m], p[m]
    return dict(
        n=int(len(y)),
        brier=float(np.mean((p - y) ** 2)),
        logloss=float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        pred=float(p.mean()) if len(p) else np.nan,
        actual=float(y.mean()) if len(y) else np.nan,
    )


def nb_p_over(mu, k, line):
    mu = np.asarray(mu, float)
    k = float(k)
    p = k / (k + np.clip(mu, 1e-6, None))
    return 1 - stats.nbinom.cdf(np.floor(line), k, p)


def save_table(df, name):
    path = TABLES / name
    df.to_csv(path, index=False)
    return path


def fmt_wl_row(row):
    if row is None or (isinstance(row, float) and np.isnan(row)):
        return "n/a"
    return fmt_wl(row.w, row.l, row.units)

"""Leak-free expected-total-points model for NFL game totals (over/under).

Team-points ridge model (Massey-style points-for / points-against):
    points(team vs opp) = intercept + off[team] + def[opp] + HOME*is_home + INDOOR*indoor
two rows per game. Expected game total = sum of both rows.
Fit for week W of season S uses only games strictly before (S, W): earlier weeks
of S and the prior LOOKBACK seasons, recency-weighted by an exponential decay.
Same-week and future results never enter.

The raw rating total is much noisier than the market, so it is shrunk toward the
market line with a weight w that is calibrated OUT OF SAMPLE on the previous
CAL_SEASONS seasons of walk-forward predictions only (season S uses S-4..S-1):
    mu = line + w * (raw_total - line)     w = OLS slope through 0, clipped [0, 1]
    sigma = sd(actual - mu) on those same prior seasons, clipped [12, 16]
    p_over = 1 - Phi((line - mu) / sigma)   (continuous normal; push ignored, as in no-vig)

Spec choice (dev 2010-2022 only, by log-loss; 2023-2025 never used to choose):
  lookback 4 seasons, half-life 365 days, ridge 10, indoor stadium flag on,
  no intercept/bias in the shrink (a bias term just re-learns the historical under
  lean and had worse dev log-loss). Wind/temperature are NOT used (nflverse fills
  them after the game; not cleanly pregame).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from common import BAND_FLOOR, EDGE_FLOOR, franchise, in_band, novig, ou_result

LOOKBACK_SEASONS = 4
HALF_LIFE_DAYS = 365.0
RIDGE = 10.0
HOME_RIDGE = 0.25
INDOOR_RIDGE = 0.25
USE_INDOOR = True
CAL_SEASONS = 4
CAL_MIN_GAMES = 200
W_FLOOR, W_CEIL = 0.0, 1.0
SIGMA_FLOOR = 12.0
SIGMA_CEIL = 16.0
SIGMA_DEFAULT = 13.5

PARAMS = {
    "lookback_seasons": LOOKBACK_SEASONS,
    "half_life_days": HALF_LIFE_DAYS,
    "ridge": RIDGE,
    "home_ridge": HOME_RIDGE,
    "indoor_ridge": INDOOR_RIDGE,
    "use_indoor": USE_INDOOR,
    "indoor_definition": "stadium_id majority roof in {dome, closed, open} over seasons < target season; fallback: that row's roof",
    "cal_seasons": CAL_SEASONS,
    "cal_min_games": CAL_MIN_GAMES,
    "shrink_bias_term": False,
    "w_clip": [W_FLOOR, W_CEIL],
    "sigma_floor": SIGMA_FLOOR,
    "sigma_ceil": SIGMA_CEIL,
    "sigma_default": SIGMA_DEFAULT,
    "edge_floor": EDGE_FLOOR,
    "band_floor": BAND_FLOOR,
    "stale_hours": 12.0,
    "d_hours": 3.0,
    "same_week_results": False,
    "total_distribution": "normal_continuous",
    "weather_features": False,
}

INDOOR_ROOFS = ("dome", "closed", "open")


def add_indoor(sched: pd.DataFrame) -> pd.DataFrame:
    """Pregame-known indoor flag from stadium history in PRIOR seasons only.

    Retractable roofs read 'closed'/'open' only after the game, and future rows are
    blank, so the flag is the stadium's majority roof type in earlier seasons.
    """
    s = sched.copy()
    hist = s[s["roof"].notna()][["season", "stadium_id", "roof"]].copy()
    hist["ind"] = hist["roof"].isin(INDOOR_ROOFS).astype(float)
    by = hist.groupby(["stadium_id", "season"])["ind"].agg(["sum", "count"]).reset_index()
    flags = []
    cache = {}
    for rec in s[["season", "stadium_id", "roof"]].itertuples(index=False):
        key = (rec.stadium_id, int(rec.season))
        if key not in cache:
            p = by[(by["stadium_id"] == rec.stadium_id) & (by["season"] < rec.season)]
            cache[key] = None if not len(p) else float(p["sum"].sum() / p["count"].sum() > 0.5)
        v = cache[key]
        if v is None:
            v = 1.0 if rec.roof in INDOOR_ROOFS else 0.0
        flags.append(v)
    s["indoor"] = flags
    return s


@dataclass
class FittedTotals:
    intercept: float
    off: dict
    dfn: dict
    home: float
    indoor: float
    n_prior: int
    raw_sigma: float
    asof_season: int
    asof_week: int
    max_prior_key: tuple  # (season, week) of the latest game used; must be < (asof_season, asof_week)


def _norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def prior_mask(sched: pd.DataFrame, season: int, week: int) -> pd.Series:
    """Final games strictly before this season-week, within the lookback window."""
    return (
        sched["home_score"].notna() & sched["away_score"].notna()
        & (sched["season"] >= season - LOOKBACK_SEASONS)
        & ((sched["season"] < season) | ((sched["season"] == season) & (sched["week"] < week)))
    )


def fit_totals(sched: pd.DataFrame, season: int, week: int) -> FittedTotals:
    """Weighted ridge points-for / points-against ratings, prior weeks only. `sched` needs `indoor`."""
    prior = sched.loc[prior_mask(sched, season, week)]
    if len(prior) < 10:
        return FittedTotals(22.0, {}, {}, 0.0, 0.0, int(len(prior)), SIGMA_DEFAULT, season, week, (0, 0))
    target = sched[(sched["season"] == season) & (sched["week"] == week)]
    if len(target) and target["gameday"].notna().any():
        asof = pd.Timestamp(target["gameday"].min())
    else:
        asof = pd.Timestamp(prior["gameday"].max()) + pd.Timedelta(days=7)

    teams = sorted(set(prior["home_fran"].dropna()) | set(prior["away_fran"].dropna()))
    ix = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    g = len(prior)
    days = np.maximum(0, (asof - prior["gameday"]).dt.days.to_numpy(dtype=float))
    w = 0.5 ** (days / HALF_LIFE_DAYS)
    hi = prior["home_fran"].map(ix).to_numpy()
    ai = prior["away_fran"].map(ix).to_numpy()
    homeflag = (~prior["neutral"].to_numpy()).astype(float)
    ind = prior["indoor"].to_numpy(dtype=float) if USE_INDOOR else np.zeros(g)

    k = 2 * n + 3
    X = np.zeros((2 * g, k))
    r = np.arange(g)
    # home team's points
    X[2 * r, 0] = 1.0
    X[2 * r, 1 + hi] = 1.0
    X[2 * r, 1 + n + ai] = 1.0
    X[2 * r, 1 + 2 * n] = homeflag
    X[2 * r, 2 + 2 * n] = ind
    # away team's points
    X[2 * r + 1, 0] = 1.0
    X[2 * r + 1, 1 + ai] = 1.0
    X[2 * r + 1, 1 + n + hi] = 1.0
    X[2 * r + 1, 2 + 2 * n] = ind
    y = np.empty(2 * g)
    y[0::2] = prior["home_score"].to_numpy(dtype=float)
    y[1::2] = prior["away_score"].to_numpy(dtype=float)
    ww = np.repeat(w, 2)
    sw = np.sqrt(ww)
    Xw = X * sw[:, None]
    yw = y * sw
    rd = np.full(k, float(RIDGE))
    rd[0] = 1e-6
    rd[1 + 2 * n] = HOME_RIDGE
    rd[2 + 2 * n] = INDOOR_RIDGE
    coef = np.linalg.solve(Xw.T @ Xw + np.diag(rd), Xw.T @ yw)
    off = {t: float(coef[1 + i]) for t, i in ix.items()}
    dfn = {t: float(coef[1 + n + i]) for t, i in ix.items()}
    pred = (X @ coef)
    tot_pred = pred[0::2] + pred[1::2]
    raw_sigma = float(np.std((y[0::2] + y[1::2]) - tot_pred, ddof=1))
    mk = prior[["season", "week"]].astype(int).apply(tuple, axis=1).max()
    return FittedTotals(float(coef[0]), off, dfn, float(coef[1 + 2 * n]),
                        float(coef[2 + 2 * n]) if USE_INDOOR else 0.0,
                        int(g), raw_sigma, season, week, tuple(int(x) for x in mk))


def raw_total(fit: FittedTotals, home: str, away: str, neutral: bool, indoor: float) -> float:
    h, a = franchise(home), franchise(away)
    return (2.0 * fit.intercept + fit.off.get(h, 0.0) + fit.off.get(a, 0.0)
            + fit.dfn.get(h, 0.0) + fit.dfn.get(a, 0.0)
            + (0.0 if neutral else fit.home) + fit.indoor * float(indoor or 0.0))


def calibrate(prior_preds: pd.DataFrame) -> dict:
    """w and sigma from PRIOR seasons' walk-forward raw predictions vs their closing lines.

    prior_preds columns: total_pts, line, mu_raw. Caller must pass only seasons < target.
    """
    p = prior_preds.dropna(subset=["total_pts", "line", "mu_raw"])
    if len(p) < CAL_MIN_GAMES:
        return {"w": 0.0, "sigma": SIGMA_DEFAULT, "n_cal": int(len(p)), "note": "too few calibration games"}
    x = (p["mu_raw"] - p["line"]).to_numpy(dtype=float)
    y = (p["total_pts"] - p["line"]).to_numpy(dtype=float)
    w = float(x @ y / (x @ x)) if float(x @ x) > 0 else 0.0
    w = min(W_CEIL, max(W_FLOOR, w))
    sig = float(np.std(y - w * x, ddof=1))
    sig = min(SIGMA_CEIL, max(SIGMA_FLOOR, sig))
    return {"w": w, "sigma": sig, "n_cal": int(len(p))}


def p_over(mu: float, line: float, sigma: float) -> float:
    if sigma is None or sigma <= 0:
        sigma = SIGMA_DEFAULT
    return 1.0 - _norm_cdf((float(line) - float(mu)) / float(sigma))


def decide_side(mu_raw, line, cal: dict, price_over, price_under, edge_floor: float = EDGE_FLOOR) -> dict:
    """Pick at most one side. Both real prices required for no-vig. Never invents juice."""
    out = {"mu_raw": None if mu_raw is None else round(float(mu_raw), 4),
           "mu": None, "line": None if line is None else float(line),
           "w": cal.get("w"), "sigma": cal.get("sigma"),
           "p_over": None, "p_under": None, "nv_over": None, "nv_under": None,
           "edge_over": None, "edge_under": None, "pick_side": None, "pick_line": None,
           "pick_price": None, "pick_edge": None, "p_model": None, "nv": None,
           "in_band": False, "reason": None}
    if mu_raw is None or line is None:
        out["reason"] = "no_prediction"
        return out
    for pr in (price_over, price_under):
        if pr is None or (isinstance(pr, float) and math.isnan(pr)):
            out["reason"] = "missing_price"
            return out
    mu = float(line) + cal["w"] * (float(mu_raw) - float(line))
    po = p_over(mu, line, cal["sigma"])
    pu = 1.0 - po
    nvo, nvu = novig(price_over, price_under)
    if nvo is None:
        out["reason"] = "missing_price"
        return out
    eo, eu = po - nvo, pu - nvu
    out.update({"mu": round(mu, 4), "p_over": round(po, 6), "p_under": round(pu, 6),
                "nv_over": round(nvo, 6), "nv_under": round(nvu, 6),
                "edge_over": round(eo, 6), "edge_under": round(eu, 6)})
    if eo >= eu:
        side, edge, price, pm, nv = "over", eo, price_over, po, nvo
    else:
        side, edge, price, pm, nv = "under", eu, price_under, pu, nvu
    if edge + 1e-12 < edge_floor:
        out["reason"] = "below_edge_floor"
        return out
    if not in_band(price):
        out["reason"] = "out_of_band"
        return out
    out.update({"pick_side": side, "pick_line": float(line), "pick_price": float(price),
                "pick_edge": round(float(edge), 6), "p_model": round(float(pm), 6),
                "nv": round(float(nv), 6), "in_band": True, "reason": "pick"})
    return out


def grade_pick(pick_side: str, pick_line, home_score, away_score):
    """(result, total_points)."""
    for v in (home_score, away_score):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None, None
    tot = float(home_score) + float(away_score)
    return ou_result(pick_side, tot, pick_line), tot


def params_dict() -> dict:
    return dict(PARAMS)

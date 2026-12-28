"""Leak-free expected-margin / power-rating model for NFL spreads.

Ratings for week W of season S are fit only on games from earlier weeks
(and earlier seasons). Same-week results are not used. Residual sigma is
also estimated from those prior games only.

Hyperparameters were set a priori (not tuned on 2023-2025 or 2026):
  4-season lookback, 16-week (112-day) half-life, ridge 3.0,
  sigma clipped to [12, 15], 5-point edge floor, -150 price band.

Internal margin convention matches nflverse: result = home_score - away_score,
spread_line > 0 means the home team is favored by that many points.
The home betting spread is therefore -spread_line.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from common import (
    BAND_FLOOR,
    EDGE_FLOOR,
    am2p,
    ats,
    franchise,
    in_band,
    novig,
    units,
)

# Frozen hyperparameters (copied into models/frozen_config.json at publish).
LOOKBACK_SEASONS = 4
HALF_LIFE_DAYS = 112.0
RIDGE = 3.0
SIGMA_FLOOR = 12.0
SIGMA_CEIL = 15.0
SIGMA_DEFAULT = 13.5
SIGMA_MIN_PRIOR = 200

PARAMS = {
    "lookback_seasons": LOOKBACK_SEASONS,
    "half_life_days": HALF_LIFE_DAYS,
    "ridge": RIDGE,
    "sigma_floor": SIGMA_FLOOR,
    "sigma_ceil": SIGMA_CEIL,
    "sigma_default": SIGMA_DEFAULT,
    "sigma_min_prior": SIGMA_MIN_PRIOR,
    "edge_floor": EDGE_FLOOR,
    "band_floor": BAND_FLOOR,
    "stale_hours": 12.0,
    "d_hours": 3.0,
    "same_week_results": False,
    "margin_distribution": "normal_continuous",
}


@dataclass
class FittedRatings:
    ratings: dict  # franchise -> power rating (points of expected margin)
    hfa: float
    sigma: float
    n_prior: int
    asof_season: int
    asof_week: int


def _norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def p_home_cover(mu: float, spread_line: float, sigma: float) -> float:
    """P(home covers) = P(result > spread_line) under a continuous normal.

    Pushes are ignored in the probability (home + away = 1), which matches
    no-vig implied from two-sided American odds (push returns the stake).
    """
    if sigma <= 0:
        sigma = SIGMA_DEFAULT
    return 1.0 - _norm_cdf((float(spread_line) - float(mu)) / float(sigma))


def prior_mask(sched: pd.DataFrame, season: int, week: int) -> pd.Series:
    """Games strictly before this season-week, within the lookback window."""
    earliest = season - LOOKBACK_SEASONS
    return (
        sched["result"].notna()
        & (sched["season"] >= earliest)
        & (
            (sched["season"] < season)
            | ((sched["season"] == season) & (sched["week"] < week))
        )
    )


def fit_ratings(sched: pd.DataFrame, season: int, week: int) -> FittedRatings:
    """Weighted ridge Massey ratings + HFA, prior weeks only."""
    prior = sched.loc[prior_mask(sched, season, week)].copy()
    if not len(prior):
        return FittedRatings({}, 0.0, SIGMA_DEFAULT, 0, season, week)

    # Recency weight vs the first gameday of the target week (or today if unknown).
    target = sched[(sched["season"] == season) & (sched["week"] == week)]
    if len(target) and target["gameday"].notna().any():
        asof = pd.Timestamp(target["gameday"].min())
    else:
        asof = pd.Timestamp(prior["gameday"].max()) + pd.Timedelta(days=7)

    teams = sorted(set(prior["home_fran"].dropna()) | set(prior["away_fran"].dropna()))
    idx = {t: i for i, t in enumerate(teams)}
    n_t = len(teams)
    # columns: team ratings + HFA
    rows = []
    ys = []
    for rec in prior.itertuples(index=False):
        h, a = rec.home_fran, rec.away_fran
        if h not in idx or a not in idx or rec.result is None or (isinstance(rec.result, float) and math.isnan(rec.result)):
            continue
        days = max(0.0, (asof - pd.Timestamp(rec.gameday)).days) if pd.notna(rec.gameday) else 0.0
        w = 0.5 ** (days / HALF_LIFE_DAYS)
        sw = math.sqrt(w)
        row = np.zeros(n_t + 1, dtype=float)
        row[idx[h]] = sw
        row[idx[a]] = -sw
        if not bool(rec.neutral):
            row[n_t] = sw
        rows.append(row)
        ys.append(sw * float(rec.result))

    if len(rows) < 10:
        return FittedRatings({t: 0.0 for t in teams}, 0.0, SIGMA_DEFAULT, len(rows), season, week)

    X = np.vstack(rows)
    y = np.asarray(ys, dtype=float)
    # Ridge on ratings; light ridge on HFA so it stays identified.
    rdiag = np.full(n_t + 1, RIDGE, dtype=float)
    rdiag[n_t] = max(0.25, RIDGE / 4.0)
    A = X.T @ X + np.diag(rdiag)
    b = X.T @ y
    try:
        coef = np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        coef, *_ = np.linalg.lstsq(A, b, rcond=None)

    ratings = {t: float(coef[i]) for t, i in idx.items()}
    hfa = float(coef[n_t])

    # Residual sigma on the same prior games, unweighted (recency already in the fit).
    mu = np.array([
        ratings.get(rec.home_fran, 0.0) - ratings.get(rec.away_fran, 0.0) + (0.0 if rec.neutral else hfa)
        for rec in prior.itertuples(index=False)
    ])
    resid = prior["result"].to_numpy(dtype=float) - mu
    if len(resid) >= SIGMA_MIN_PRIOR:
        sigma = float(np.std(resid, ddof=1))
        sigma = min(SIGMA_CEIL, max(SIGMA_FLOOR, sigma))
    else:
        sigma = SIGMA_DEFAULT
    return FittedRatings(ratings, hfa, sigma, int(len(prior)), season, week)


def pred_margin(fit: FittedRatings, home: str, away: str, neutral: bool) -> float:
    h = fit.ratings.get(franchise(home), 0.0)
    a = fit.ratings.get(franchise(away), 0.0)
    return h - a + (0.0 if neutral else fit.hfa)


def decide_side(mu: float, spread_line: float, sigma: float,
                price_home, price_away) -> dict:
    """Pick at most one side. Requires both real prices for no-vig. Never invents juice."""
    out = {
        "mu": None if mu is None else round(float(mu), 4),
        "spread_line": None if spread_line is None else float(spread_line),
        "sigma": None if sigma is None else round(float(sigma), 4),
        "p_home": None,
        "p_away": None,
        "nv_home": None,
        "nv_away": None,
        "edge_home": None,
        "edge_away": None,
        "pick_side": None,
        "pick_line": None,
        "pick_price": None,
        "pick_edge": None,
        "p_model": None,
        "nv": None,
        "in_band": False,
        "reason": None,
    }
    if mu is None or spread_line is None or sigma is None:
        out["reason"] = "no_prediction"
        return out
    if price_home is None or price_away is None or (isinstance(price_home, float) and math.isnan(price_home)) or (isinstance(price_away, float) and math.isnan(price_away)):
        out["reason"] = "missing_price"
        return out

    p_h = p_home_cover(mu, spread_line, sigma)
    p_a = 1.0 - p_h
    nv_h, nv_a = novig(price_home, price_away)
    if nv_h is None:
        out["reason"] = "missing_price"
        return out
    e_h = p_h - nv_h
    e_a = p_a - nv_a
    out.update({
        "p_home": round(p_h, 6),
        "p_away": round(p_a, 6),
        "nv_home": round(nv_h, 6),
        "nv_away": round(nv_a, 6),
        "edge_home": round(e_h, 6),
        "edge_away": round(e_a, 6),
    })

    # Complementary edges: at most one side is positive. Take it only if it clears the floor.
    if e_h >= e_a:
        side, edge, price, line, p_m, nv = "home", e_h, price_home, -float(spread_line), p_h, nv_h
    else:
        side, edge, price, line, p_m, nv = "away", e_a, price_away, float(spread_line), p_a, nv_a

    if edge + 1e-12 < EDGE_FLOOR:
        out["reason"] = "below_edge_floor"
        return out
    if not in_band(price):
        out["reason"] = "out_of_band"
        return out

    out.update({
        "pick_side": side,
        "pick_line": float(line),
        "pick_price": float(price),
        "pick_edge": round(float(edge), 6),
        "p_model": round(float(p_m), 6),
        "nv": round(float(nv), 6),
        "in_band": True,
        "reason": "pick",
    })
    return out


def grade_pick(pick_side: str, pick_line, home_score, away_score) -> tuple[str | None, float | None, float | None]:
    """Return (result, actual_team_margin, units-ready result only). actual home margin also returned."""
    if home_score is None or away_score is None:
        return None, None, None
    if isinstance(home_score, float) and math.isnan(home_score):
        return None, None, None
    if isinstance(away_score, float) and math.isnan(away_score):
        return None, None, None
    home_margin = float(home_score) - float(away_score)
    team_margin = home_margin if pick_side == "home" else -home_margin
    res = ats(team_margin, pick_line)
    return res, team_margin, home_margin


def fit_cache(sched: pd.DataFrame, pairs: list[tuple[int, int]]) -> dict:
    """Fit once per (season, week) pair."""
    out = {}
    for s, w in sorted(set(pairs)):
        out[(s, w)] = fit_ratings(sched, s, w)
    return out


def params_dict() -> dict:
    return dict(PARAMS)

"""Walk-forward backtest and freeze for the NFL spread paper sidecar.

- Fit leak-free power ratings week by week on nflverse (prior weeks only).
- Score units only where real closing odds already exist (2010-2025).
- After the freeze rule is applied, run a labeled RESEARCH backtest on 2026
  weeks 4-11 at captured DraftKings D prices. Those rows are not card picks
  and do not count toward the ~100-side forward bar.
- Writes models/frozen_config.json (code hashes + locked hyperparameters)
  and backtest/results.json.

Usage: /workspace/nfl-props/.venv/bin/python sidecars/spread_model/train_and_backtest.py
Paper only. No Odds API. No invented prices. Does not touch the frozen yards track.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from common import (
    BACKTEST,
    BAR,
    EDGE_FLOOR,
    FORWARD_SEASON,
    FORWARD_WEEK,
    MODELS,
    RAW_SCHEDULES,
    SPREAD_CSV,
    load_schedules,
    sha1_file,
    summarize_picks,
    write_json,
)
from model import (
    PARAMS,
    decide_side,
    fit_cache,
    fit_ratings,
    grade_pick,
    params_dict,
    pred_margin,
    prior_mask,
)


HASHED_FILES = ["common.py", "model.py", "dlines.py", "train_and_backtest.py", "grade_shadow.py"]


def _rows_for_period(sched, season_from, season_to, game_type="REG"):
    q = sched["season"].between(season_from, season_to) & sched["result"].notna()
    if game_type:
        q = q & (sched["game_type"] == game_type)
    return sched.loc[q].copy()


def predict_games(sched, games, market="nflverse_close"):
    """Apply frozen pick rules to a game frame. market is 'nflverse_close' or 'dk_D'."""
    pairs = list({(int(s), int(w)) for s, w in zip(games["season"], games["week"])})
    fits = fit_cache(sched, pairs)
    rows = []
    for rec in games.itertuples(index=False):
        fit = fits[(int(rec.season), int(rec.week))]
        mu = pred_margin(fit, rec.home_fran, rec.away_fran, bool(rec.neutral))
        if market == "nflverse_close":
            if rec.spread_line is None or (isinstance(rec.spread_line, float) and np.isnan(rec.spread_line)):
                reason_pre = "no_line"
                spread_line = None
                ph = pa = None
            else:
                reason_pre = None
                spread_line = float(rec.spread_line)
                ph, pa = rec.home_spread_odds, rec.away_spread_odds
        elif market == "dk_D":
            if rec.line_D_home is None or (isinstance(rec.line_D_home, float) and np.isnan(rec.line_D_home)):
                reason_pre = "no_D"
                spread_line = None
                ph = pa = None
            else:
                reason_pre = None
                # Convert DK home betting line to nflverse spread_line (positive = home favored).
                spread_line = -float(rec.line_D_home)
                ph, pa = rec.price_D_home, rec.price_D_away
        else:
            raise ValueError(market)

        dec = decide_side(mu, spread_line, fit.sigma, ph, pa) if reason_pre is None else {
            "mu": None if mu is None else round(float(mu), 4),
            "spread_line": spread_line, "sigma": fit.sigma, "pick_side": None,
            "pick_line": None, "pick_price": None, "pick_edge": None,
            "p_model": None, "nv": None, "in_band": False, "reason": reason_pre,
            "p_home": None, "p_away": None, "nv_home": None, "nv_away": None,
            "edge_home": None, "edge_away": None,
        }
        res = team_margin = home_margin = u = None
        if dec["pick_side"] and rec.home_score is not None and rec.away_score is not None:
            res, team_margin, home_margin = grade_pick(dec["pick_side"], dec["pick_line"], rec.home_score, rec.away_score)
            u = None if res is None else (0.0 if res == "push" else None)
            # units() imported path
            from common import units as _units
            u = _units(res, dec["pick_price"])
        elif dec["pick_side"]:
            res = "PENDING"

        rows.append({
            "season": int(rec.season),
            "week": int(rec.week),
            "game_type": rec.game_type,
            "game_id": rec.game_id,
            "gameday": rec.gameday.strftime("%Y-%m-%d") if pd.notna(rec.gameday) else None,
            "away_team": rec.away_team,
            "home_team": rec.home_team,
            "neutral": bool(rec.neutral),
            "home_score": rec.home_score if pd.notna(rec.home_score) else None,
            "away_score": rec.away_score if pd.notna(rec.away_score) else None,
            "result": rec.result if pd.notna(rec.result) else None,
            "market": market,
            "n_prior": fit.n_prior,
            "hfa": round(fit.hfa, 4),
            "sigma": round(fit.sigma, 4),
            **dec,
            "pick_result": res,
            "team_margin": team_margin,
            "units": u,
        })
    return pd.DataFrame(rows)


def leakage_test(sched) -> dict:
    """Corrupt all 2020+ results and assert 2020-W1 ratings are unchanged."""
    base = fit_ratings(sched, 2020, 1)
    t = sched.copy()
    t.loc[t["season"] >= 2020, "result"] = 99.0
    t.loc[t["season"] >= 2020, "home_score"] = 99.0
    t.loc[t["season"] >= 2020, "away_score"] = 0.0
    alt = fit_ratings(t, 2020, 1)
    # prior_mask must have excluded 2020+, so ratings and HFA must match.
    keys = sorted(set(base.ratings) | set(alt.ratings))
    max_diff = 0.0
    for k in keys:
        max_diff = max(max_diff, abs(base.ratings.get(k, 0) - alt.ratings.get(k, 0)))
    ok = max_diff < 1e-9 and abs(base.hfa - alt.hfa) < 1e-9 and abs(base.sigma - alt.sigma) < 1e-9
    return {
        "ok": bool(ok),
        "max_rating_diff": float(max_diff),
        "hfa_base": base.hfa,
        "hfa_alt": alt.hfa,
        "sigma_base": base.sigma,
        "n_prior": base.n_prior,
        "note": "2020 week-1 ratings must ignore all 2020+ results (same-week and later seasons).",
    }


def load_research_games(sched):
    """2026 weeks 4-11 with captured DK D line/price, joined to nflverse results."""
    sp = pd.read_csv(SPREAD_CSV)
    home = sp[sp["side"] == "home"].copy()
    away = sp[sp["side"] == "away"].copy()
    g = home.merge(away, on="event", suffixes=("_home", "_away"))
    g["espn"] = g["event"].astype(str)
    # Keep one row per game. Prefer the home-row kickoff / D stamp.
    keep = pd.DataFrame({
        "espn": g["espn"],
        "week_cap": g["week_home"],
        "game_cap": g["game_home"],
        "kickoff_utc": g["kickoff_utc_home"],
        "line_D_home": g["line_D_home"],
        "price_D_home": g["price_D_home"],
        "D_captured_utc": g["D_captured_utc_home"],
        "line_D_away": g["line_D_away"],
        "price_D_away": g["price_D_away"],
        "line_close_home": g["line_close_home"],
        "price_close_home": g["price_close_home"],
        "line_close_away": g["line_close_away"],
        "price_close_away": g["price_close_away"],
        "close_captured_utc": g["close_captured_utc_home"],
        "actual_margin_home": g["actual_margin_home"],
    })
    s26 = sched[(sched["season"] == 2026) & (sched["week"].between(4, 11))].copy()
    m = s26.merge(keep, on="espn", how="inner")
    # Stale D: D capture must fall in [kickoff-12h, kickoff-3h].
    kick = pd.to_datetime(m["kickoff_utc"], utc=True)
    dcap = pd.to_datetime(m["D_captured_utc"], utc=True)
    m["d_hours_before"] = (kick - dcap).dt.total_seconds() / 3600.0
    m["d_stale"] = ~((m["d_hours_before"] >= 3.0 - 1e-9) & (m["d_hours_before"] <= 12.0 + 1e-9))
    return m


def _period_summary(picks, label):
    taken = picks[picks["reason"] == "pick"].copy()
    s = summarize_picks(taken, "pick_price", "pick_result", label)
    s["n_games"] = int(len(picks))
    s["n_picks"] = int((picks["reason"] == "pick").sum())
    s["n_below_floor"] = int((picks["reason"] == "below_edge_floor").sum())
    s["n_missing_price"] = int((picks["reason"] == "missing_price").sum())
    s["n_out_of_band"] = int((picks["reason"] == "out_of_band").sum())
    s["n_no_line"] = int(picks["reason"].isin(["no_line", "no_D"]).sum())
    s["n_stale_skipped"] = int(picks["reason"].eq("D_stale").sum()) if "reason" in picks else 0
    return s


def main():
    sched = load_schedules()
    leak = leakage_test(sched)
    if not leak["ok"]:
        raise SystemExit(f"LEAKAGE TEST FAILED: {leak}")

    # Historical REG walk-forward at nflverse closing prices, 2010-2025.
    hist = _rows_for_period(sched, 2010, 2025, "REG")
    hist_picks = predict_games(sched, hist, "nflverse_close")
    hist_picks.to_csv(BACKTEST / "walkforward_2010_2025.csv", index=False)

    periods = {
        "walkforward_2010_2022": hist_picks[hist_picks["season"].between(2010, 2022)],
        "oos_2023_2025": hist_picks[hist_picks["season"].between(2023, 2025)],
        "walkforward_2010_2025": hist_picks,
    }
    summaries = {k: _period_summary(v, k) for k, v in periods.items()}

    seasonal = []
    for yr, g in hist_picks.groupby("season"):
        s = _period_summary(g, f"season_{yr}")
        s["season"] = int(yr)
        seasonal.append(s)
    seasonal_df = pd.DataFrame(seasonal)
    seasonal_df.to_csv(BACKTEST / "seasonal_walkforward.csv", index=False)

    # Research backtest: 2026 weeks 4-11 at captured DK D prices.
    research_games = load_research_games(sched)
    # Official-rule set: drop stale D (do not pick; record the skip).
    research_all = predict_games(sched, research_games, "dk_D")
    research_all["d_stale"] = research_games["d_stale"].to_numpy()
    research_all["d_hours_before"] = research_games["d_hours_before"].to_numpy()
    research_all["event"] = research_games["espn"].to_numpy()
    research_all["kickoff_utc"] = research_games["kickoff_utc"].to_numpy()
    research_all["period"] = "research_2026_wk4_11"
    # Apply stale skip on top of decide_side (official rule).
    official = research_all.copy()
    stale_pick = official["d_stale"] & official["reason"].eq("pick")
    official.loc[official["d_stale"], "reason"] = official.loc[official["d_stale"], "reason"].where(
        official.loc[official["d_stale"], "reason"].isin(["no_D", "missing_price"]), "D_stale"
    )
    official.loc[stale_pick, ["pick_side", "pick_line", "pick_price", "pick_edge", "p_model", "nv", "in_band", "pick_result", "units"]] = [
        None, None, None, None, None, None, False, None, None
    ]
    official.loc[official["d_stale"] & official["reason"].eq("D_stale"), "in_band"] = False

    official.to_csv(BACKTEST / "research_2026_wk4_11.csv", index=False)
    research_all.to_csv(BACKTEST / "research_2026_wk4_11_all_D_diagnostic.csv", index=False)

    summaries["research_2026_wk4_11_official"] = _period_summary(official, "research_2026_wk4_11_official")
    summaries["research_2026_wk4_11_official"]["note"] = (
        "LABELED RESEARCH ONLY. Captured DK D prices, stale-D skipped. "
        "Not a card pick, not a FINAL CALL, does not count toward the 100-side forward bar."
    )
    summaries["research_2026_wk4_11_all_D_diagnostic"] = _period_summary(research_all, "research_2026_wk4_11_all_D_diagnostic")
    summaries["research_2026_wk4_11_all_D_diagnostic"]["note"] = (
        "Diagnostic only (includes stale midweek D files). Not official, not a card record."
    )

    # Hashes of the sidecar source as published today.
    hashes = {name: sha1_file(HERE / name) for name in HASHED_FILES if (HERE / name).exists()}
    frozen = {
        "name": "nfl_spread_power_rating_v1",
        "published_at_pt": "2026-11-24",
        "published_at_label": "Tue Nov 24, 2026 (America/Los_Angeles)",
        "paper_only": True,
        "off_card_until_forward_in_band_decided": BAR,
        "forward_start": {"season": FORWARD_SEASON, "week": FORWARD_WEEK},
        "decision_rules": {
            "snapshot": "D (last capture at or before kickoff-3h)",
            "stale": "skip unless D falls in [kickoff-12h, kickoff-3h]",
            "edge_floor": EDGE_FLOOR,
            "price_band": "enforced only at the -150 end; plus prices are in",
            "one_side_per_game": True,
            "grade": "ATS at the captured D price; push = 0u",
            "clv": "informational only, and only when a real C snapshot exists; never backfill",
            "no_invented_prices": True,
            "no_odds_api": True,
            "same_week_results": False,
        },
        "hyperparameters": params_dict(),
        "data": {
            "history": "nflverse/Lee Sharpe schedules (PFR closes); units only where home_spread_odds and away_spread_odds exist",
            "schedules_file": str(RAW_SCHEDULES),
            "live_prices": "DraftKings via ESPN game-odds snapshots already saved by the pinned capture loop",
        },
        "file_sha1": hashes,
        "leakage_test": leak,
    }
    write_json(MODELS / "frozen_config.json", frozen)

    results = {
        "published_at_pt": frozen["published_at_pt"],
        "leakage_test": leak,
        "hyperparameters": params_dict(),
        "file_sha1": hashes,
        "summaries": summaries,
        "seasonal_walkforward": seasonal,
        "files": {
            "walkforward_picks": str(BACKTEST / "walkforward_2010_2025.csv"),
            "seasonal": str(BACKTEST / "seasonal_walkforward.csv"),
            "research_official": str(BACKTEST / "research_2026_wk4_11.csv"),
            "research_diagnostic": str(BACKTEST / "research_2026_wk4_11_all_D_diagnostic.csv"),
            "frozen_config": str(MODELS / "frozen_config.json"),
        },
    }
    write_json(BACKTEST / "results.json", results)

    def _line(s):
        if s.get("n", 0) == 0:
            return f"{s['label']}: no priced graded sides ({s.get('note','')})"
        be = s.get("avg_breakeven")
        hr = s.get("hit_rate")
        vs = ""
        if hr is not None and be is not None:
            vs = f"  hit {hr:.2%} vs BE {be:.2%}"
        return (f"{s['label']}: {s['record']}  {s['units']:+.2f}u  "
                f"ROI {s['roi']:+.2%} on {s['n']}  n_games={s['n_games']} n_picks={s['n_picks']}{vs}")

    print("LEAKAGE TEST:", "PASS" if leak["ok"] else "FAIL", leak)
    print("=== period summaries ===")
    for k in ["walkforward_2010_2022", "oos_2023_2025", "walkforward_2010_2025",
              "research_2026_wk4_11_official", "research_2026_wk4_11_all_D_diagnostic"]:
        print(_line(summaries[k]))
    print("=== seasonal ===")
    for s in seasonal:
        print(_line(s))
    print("frozen hashes:", hashes)
    print("wrote", BACKTEST / "results.json")


if __name__ == "__main__":
    main()

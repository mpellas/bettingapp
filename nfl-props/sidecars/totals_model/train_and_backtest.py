"""Walk-forward backtest and freeze for the NFL game-totals paper sidecar.

- Fit leak-free points-for / points-against ratings week by week (prior weeks only).
- Shrink toward the line with w / sigma calibrated on PRIOR seasons only.
- Units only where real nflverse closing over_odds and under_odds exist.
  Dev = 2010-2022 (spec chosen here), out-of-sample = 2023-2025 (same split as
  spread_model), with 2025 alone and 2019-2024 also reported.
- Edge-floor sensitivity at 0.03 / 0.05 / 0.07 (0.05 is the frozen rule).
- LABELED RESEARCH replay on 2026 games whose D passed before publish, at captured
  DraftKings D prices. Not card picks, not toward the 100-side forward bar.
- Writes models/frozen_config.json (+ FROZEN.sha1), the prereg yaml, backtest/results.json.

Usage: /workspace/nfl-props/.venv/bin/python sidecars/totals_model/train_and_backtest.py
Paper only. No Odds API. No invented prices. Does not touch the frozen yards track or spread_model.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from common import (BACKTEST, BAR, D_HOURS, EDGE_FLOOR, FORWARD_SEASON, FORWARD_START_UTC,
                    FORWARD_WEEK, MODELS, RAW_SCHEDULES, load_schedules, novig, sha1_file,
                    summarize_picks, units, write_json)
from dlines import load_week_dc
from model import (CAL_SEASONS, PARAMS, add_indoor, calibrate, decide_side, fit_totals,
                   grade_pick, params_dict, raw_total)

NAME = "nfl_totals_points_rating_v1"
PUBLISHED_PT = "2026-11-26"
PUBLISHED_LABEL = "Thu Nov 26, 2026 (America/Los_Angeles)"
PREREG = HERE / "prereg_2026_totals_PUBLISHED_20261126.yaml"
HASHED_FILES = ["common.py", "model.py", "dlines.py", "train_and_backtest.py", "grade_shadow.py"]
RAW_FROM = 2006   # first season of raw predictions (calibration for 2010 needs 2006-2009)
EDGES = (0.03, 0.05, 0.07)


# ---------------------------------------------------------------- leakage tests
def leakage_tests(sched) -> dict:
    out = {}
    # 1) prior seasons: corrupt every 2020+ score; 2020 week-1 fit must not move.
    base = fit_totals(sched, 2020, 1)
    t = sched.copy()
    m = t["season"] >= 2020
    t.loc[m, "home_score"] = 99.0
    t.loc[m, "away_score"] = 0.0
    alt = fit_totals(t, 2020, 1)
    d1 = max(abs(base.off.get(k, 0) - alt.off.get(k, 0)) + abs(base.dfn.get(k, 0) - alt.dfn.get(k, 0))
             for k in set(base.off) | set(alt.off))
    out["future_seasons"] = {"ok": bool(d1 < 1e-9 and abs(base.intercept - alt.intercept) < 1e-9),
                             "max_rating_diff": float(d1), "n_prior": base.n_prior}
    # 2) same week: corrupt 2023 week >= 5 (incl. same-week games); 2023 week-5 fit must not move.
    base = fit_totals(sched, 2023, 5)
    t = sched.copy()
    m = (t["season"] > 2023) | ((t["season"] == 2023) & (t["week"] >= 5))
    t.loc[m, "home_score"] = 0.0
    t.loc[m, "away_score"] = 77.0
    alt = fit_totals(t, 2023, 5)
    d2 = max(abs(base.off.get(k, 0) - alt.off.get(k, 0)) + abs(base.dfn.get(k, 0) - alt.dfn.get(k, 0))
             for k in set(base.off) | set(alt.off))
    out["same_week"] = {"ok": bool(d2 < 1e-9 and abs(base.home - alt.home) < 1e-9 and abs(base.indoor - alt.indoor) < 1e-9),
                        "max_rating_diff": float(d2), "max_prior_key": list(base.max_prior_key)}
    out["ok"] = out["future_seasons"]["ok"] and out["same_week"]["ok"]
    out["note"] = ("Ratings for (S, W) ignore all results from week W of S onward; every backtest fit also "
                   "asserts max (season, week) used < (S, W); calibration for season S uses seasons S-4..S-1 only.")
    return out


# ---------------------------------------------------------------- walk-forward
def raw_predictions(sched, s0, s1):
    G = sched[sched["season"].between(s0, s1) & (sched["game_type"] == "REG")
              & sched["home_score"].notna() & sched["total_line"].notna()]
    rows, n_fits = [], 0
    for (se, wk), g in G.groupby(["season", "week"]):
        fit = fit_totals(sched, int(se), int(wk))
        assert fit.max_prior_key < (int(se), int(wk)), f"LEAK at {se}-{wk}: {fit.max_prior_key}"
        n_fits += 1
        for r in g.itertuples(index=False):
            rows.append({"season": int(se), "week": int(wk), "game_id": r.game_id, "espn": r.espn,
                         "away_team": r.away_team, "home_team": r.home_team, "neutral": bool(r.neutral),
                         "indoor": r.indoor, "home_score": r.home_score, "away_score": r.away_score,
                         "total_pts": r.home_score + r.away_score, "line": float(r.total_line),
                         "over_odds": r.over_odds, "under_odds": r.under_odds,
                         "mu_raw": raw_total(fit, r.home_fran, r.away_fran, bool(r.neutral), r.indoor),
                         "n_prior": fit.n_prior, "max_prior_key": f"{fit.max_prior_key[0]}-{fit.max_prior_key[1]}"})
    return pd.DataFrame(rows), n_fits


def season_calibrations(raw, seasons):
    cals = {}
    for se in seasons:
        prior = raw[(raw["season"] < se) & (raw["season"] >= se - CAL_SEASONS)]
        assert prior["season"].max() < se
        c = calibrate(prior)
        c["cal_seasons"] = [int(prior["season"].min()), int(prior["season"].max())]
        cals[int(se)] = c
    return cals


def apply_rules(raw, cals, edge):
    rows = []
    for r in raw.itertuples(index=False):
        cal = cals[int(r.season)]
        dec = decide_side(r.mu_raw, r.line, cal, r.over_odds, r.under_odds, edge_floor=edge)
        res = tot = u = None
        if dec["pick_side"]:
            res, tot = grade_pick(dec["pick_side"], dec["pick_line"], r.home_score, r.away_score)
            u = units(res, dec["pick_price"])
        rows.append({**r._asdict(), **dec, "pick_result": res, "units": u})
    return pd.DataFrame(rows)


def prob_metrics(d):
    """Calibration and accuracy on all games with a line (pushes dropped for Brier/log-loss)."""
    d = d[d["mu"].notna()]
    out = {"n_games": int(len(d)),
           "mae_model_total": round(float((d["total_pts"] - d["mu"]).abs().mean()), 4),
           "mae_vegas_total": round(float((d["total_pts"] - d["line"]).abs().mean()), 4),
           "mae_raw_rating_total": round(float((d["total_pts"] - d["mu_raw"]).abs().mean()), 4),
           "rmse_model_total": round(float(np.sqrt(((d["total_pts"] - d["mu"]) ** 2).mean())), 4),
           "rmse_vegas_total": round(float(np.sqrt(((d["total_pts"] - d["line"]) ** 2).mean())), 4),
           "mean_abs_model_minus_line": round(float((d["mu"] - d["line"]).abs().mean()), 4)}
    nd = d[d["total_pts"] != d["line"]]
    y = (nd["total_pts"] > nd["line"]).astype(float).to_numpy()
    p = nd["p_over"].clip(1e-6, 1 - 1e-6).to_numpy()
    nv = nd["nv_over"].to_numpy(dtype=float)
    pr = [None if (isinstance(a, float) and math.isnan(a)) else a for a in nd["nv_over"]]
    out["brier_model"] = round(float(np.mean((p - y) ** 2)), 5)
    out["logloss_model"] = round(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 5)
    ok = ~np.isnan(nv)
    out["brier_market_novig"] = round(float(np.mean((nv[ok] - y[ok]) ** 2)), 5) if ok.any() else None
    out["brier_model_same_rows"] = round(float(np.mean((p[ok] - y[ok]) ** 2)), 5) if ok.any() else None
    out["brier_coinflip"] = 0.25
    # uncalibrated raw rating (w = 1, same sigma) as a naive baseline
    from model import p_over as _po
    praw = np.array([_po(m, l, s) for m, l, s in zip(nd["mu_raw"], nd["line"], nd["sigma"])]).clip(1e-6, 1 - 1e-6)
    out["brier_raw_unshrunk"] = round(float(np.mean((praw - y) ** 2)), 5)
    out["logloss_raw_unshrunk"] = round(float(-np.mean(y * np.log(praw) + (1 - y) * np.log(1 - praw))), 5)
    out["over_rate"] = round(float(y.mean()), 4)
    bins = pd.cut(nd["p_over"], [0, 0.44, 0.47, 0.49, 0.51, 0.53, 0.56, 1.0])
    cal = nd.assign(y=y).groupby(bins, observed=True).agg(n=("y", "size"), p_mean=("p_over", "mean"), over_rate=("y", "mean"))
    out["calibration_bins"] = [{"bin": str(k), "n": int(v.n), "p_mean": round(float(v.p_mean), 4),
                                "over_rate": round(float(v.over_rate), 4)} for k, v in cal.iterrows()]
    return out


def period_summary(picks, label):
    taken = picks[picks["reason"] == "pick"]
    s = summarize_picks(taken, "pick_price", "pick_result", label)
    s["n_games"] = int(len(picks))
    s["n_picks"] = int(len(taken))
    s["n_over"] = int((taken["pick_side"] == "over").sum())
    s["n_under"] = int((taken["pick_side"] == "under").sum())
    for k in ("below_edge_floor", "missing_price", "out_of_band", "no_D", "D_stale"):
        s[f"n_{k}"] = int((picks["reason"] == k).sum())
    return s


# ---------------------------------------------------------------- 2026 research replay
def research_2026(sched, cal26):
    rows = []
    fstart = pd.Timestamp(FORWARD_START_UTC)
    for wk in range(1, FORWARD_WEEK + 1):
        dc = load_week_dc(2026, wk)
        if not dc:
            continue
        games = sched[(sched["season"] == 2026) & (sched["week"] == wk) & (sched["game_type"] == "REG")]
        fit = fit_totals(sched, 2026, wk)
        assert fit.max_prior_key < (2026, wk)
        for r in games.itertuples(index=False):
            info = dc.get(str(r.espn))
            if not info or not info.get("D"):
                continue
            if pd.Timestamp(info["kickoff_utc"]) - pd.Timedelta(hours=D_HOURS) >= fstart:
                continue  # forward territory, not research
            D = info["D"]
            mu_raw = raw_total(fit, r.home_fran, r.away_fran, bool(r.neutral), r.indoor)
            dec = decide_side(mu_raw, D["line"], cal26, D["over"], D["under"])
            res = tot = u = None
            if dec["pick_side"]:
                res, tot = grade_pick(dec["pick_side"], dec["pick_line"], r.home_score, r.away_score)
                u = units(res, dec["pick_price"])
                if res is None:
                    res = "PENDING"
            C = info.get("C") or {}
            rows.append({"season": 2026, "week": wk, "event": str(r.espn), "game_id": r.game_id,
                         "game": info.get("game"), "kickoff_utc": info["kickoff_utc"],
                         "D_captured_utc": info["D_captured_utc"], "d_hours_before": info["d_hours_before"],
                         "d_stale": bool(info["d_stale"]), "line_D": D["line"], "over_D": D["over"], "under_D": D["under"],
                         "line_C": C.get("line"), "over_C": C.get("over"), "under_C": C.get("under"),
                         "home_score": r.home_score, "away_score": r.away_score,
                         "total_pts": (r.home_score + r.away_score) if pd.notna(r.home_score) else None,
                         **dec, "pick_result": res, "total_points_graded": tot, "units": u})
    diag = pd.DataFrame(rows)
    off = diag.copy()
    st = off["d_stale"]
    off.loc[st & off["reason"].eq("pick"), ["pick_side", "pick_line", "pick_price", "pick_edge", "p_model",
                                            "nv", "pick_result", "units"]] = None
    off.loc[st, "in_band"] = False
    off.loc[st & ~off["reason"].isin(["missing_price"]), "reason"] = "D_stale"
    return off, diag


def _fmt(s):
    if s.get("n", 0) == 0:
        return f"{s['label']}: no priced graded sides (games={s.get('n_games')})"
    return (f"{s['label']}: {s['record']} {s['units']:+.2f}u ROI {s['roi']:+.2%} on {s['n']} "
            f"(O{s['n_over']}/U{s['n_under']}) hit {s['hit_rate']:.2%} vs BE {s['avg_breakeven']:.2%} games={s['n_games']}")


def main():
    sched = add_indoor(load_schedules())
    leak = leakage_tests(sched)
    if not leak["ok"]:
        raise SystemExit(f"LEAKAGE TEST FAILED: {leak}")
    print("LEAKAGE TESTS: PASS", json.dumps(leak))

    raw, n_fits = raw_predictions(sched, RAW_FROM, 2025)
    cals = season_calibrations(raw, range(2010, 2027))
    cal26 = cals.pop(2026)
    hist = raw[raw["season"].between(2010, 2025)].copy()
    raw.to_csv(BACKTEST / "raw_walkforward_predictions_2006_2025.csv", index=False)

    periods = {"dev_2010_2022": (2010, 2022), "oos_2023_2025": (2023, 2025), "holdout_2025": (2025, 2025),
               "span_2019_2024": (2019, 2024), "all_2010_2025": (2010, 2025)}
    summaries, picks_by_edge = {}, {}
    for e in EDGES:
        pk = apply_rules(hist, cals, e)
        picks_by_edge[e] = pk
        for name, (a, b) in periods.items():
            summaries[f"{name}@{e:.2f}"] = period_summary(pk[pk["season"].between(a, b)], f"{name}@{e:.2f}")
    main_pk = picks_by_edge[EDGE_FLOOR]
    main_pk.to_csv(BACKTEST / "walkforward_2010_2025.csv", index=False)
    metrics = {name: prob_metrics(main_pk[main_pk["season"].between(a, b)]) for name, (a, b) in periods.items()}
    seasonal = []
    for yr, g in main_pk.groupby("season"):
        s = period_summary(g, f"season_{yr}")
        s.update({"season": int(yr), "w": round(cals[int(yr)]["w"], 4), "sigma": round(cals[int(yr)]["sigma"], 3)})
        seasonal.append(s)
    pd.DataFrame(seasonal).to_csv(BACKTEST / "seasonal_walkforward.csv", index=False)

    off, diag = research_2026(sched, cal26)
    off.to_csv(BACKTEST / "research_2026_replay.csv", index=False)
    diag.to_csv(BACKTEST / "research_2026_replay_all_D_diagnostic.csv", index=False)
    summaries["research_2026_official"] = period_summary(off, "research_2026_official")
    summaries["research_2026_official"]["note"] = ("LABELED HISTORICAL REPLAY. Captured DK D prices, stale D skipped, games whose D "
                                                   "passed before publish. Not card picks, not a FINAL CALL, not toward the 100-side bar.")
    summaries["research_2026_all_D_diagnostic"] = period_summary(diag, "research_2026_all_D_diagnostic")
    graded26 = off[off["total_pts"].notna()].copy()
    graded26["sigma"] = cal26["sigma"]
    metrics["research_2026_D"] = prob_metrics(graded26.rename(columns={"line": "line"})) if len(graded26) else {}
    cov = (diag.groupby("week").agg(games_with_D=("event", "size"), fresh_D=("d_stale", lambda x: int((~x).sum())),
                                    final=("total_pts", lambda x: int(x.notna().sum()))).reset_index().to_dict("records"))

    hashes = {n: sha1_file(HERE / n) for n in HASHED_FILES if (HERE / n).exists()}
    frozen = {
        "name": NAME, "published_at_pt": PUBLISHED_PT, "published_at_label": PUBLISHED_LABEL,
        "paper_only": True, "off_card_until_forward_in_band_decided": BAR,
        "forward_start": {"season": FORWARD_SEASON, "week": FORWARD_WEEK, "d_cutoff_at_or_after_utc": FORWARD_START_UTC},
        "decision_rules": {
            "snapshot": "D (last capture at or before kickoff-3h with a DK total)",
            "stale": "skip unless D falls in [kickoff-12h, kickoff-3h]",
            "edge_floor": EDGE_FLOOR,
            "price_band": "enforced only at the -150 end; plus prices are in",
            "one_side_per_game": True,
            "grade": "over/under the captured D total at the captured D price; push = 0u",
            "clv": "informational only, only when a real C snapshot exists; never backfill",
            "no_invented_prices": True, "no_odds_api": True, "same_week_results": False,
        },
        "hyperparameters": params_dict(),
        "calibration_forward": {"2026": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in cal26.items()}},
        "data": {"history": "nflverse/Lee Sharpe schedules (PFR closing total_line, over_odds, under_odds); units only where both odds exist",
                 "schedules_file": str(RAW_SCHEDULES),
                 "live_prices": "DraftKings via ESPN game-odds snapshots already saved by the pinned capture loop"},
        "file_sha1": hashes, "leakage_test": leak,
    }
    write_json(MODELS / "frozen_config.json", frozen)
    cfg_sha = sha1_file(MODELS / "frozen_config.json")
    (MODELS / "FROZEN.sha1").write_text(f"{cfg_sha}  models/frozen_config.json\n")

    results = {"name": NAME, "published_at_pt": PUBLISHED_PT, "leakage_test": leak, "n_weekly_fits": n_fits,
               "hyperparameters": params_dict(), "calibrations": {str(k): v for k, v in cals.items()},
               "calibration_2026": cal26, "summaries": summaries, "metrics": metrics,
               "seasonal_walkforward": seasonal, "snapshot_coverage_2026": cov,
               "file_sha1": hashes, "config_sha1": cfg_sha}
    write_json(BACKTEST / "results.json", results)

    y = [f"# Frozen preregistration for the NFL game-totals (over/under) paper sidecar.",
         f"# Published: {PUBLISHED_LABEL}.",
         "# Paper only. Off the real card until ~100 forward in-band decided sides (wins + losses).",
         f"# Official forward paper: 2026 week {FORWARD_WEEK}+, only games whose D cutoff (kickoff-3h) is at or after",
         f"# {FORWARD_START_UTC} (Thu Nov 26, 2026 4:00 PM PT). Earlier games are a labeled research replay only.",
         "# Does not modify track.py, predict.py, prereg_2026_wk5-18_PUBLISHED_20261005.yaml, sidecars/spread_model,",
         "# or any SOG logic. No --rescore. No Odds API. No Fliff. No invented or backfilled prices.",
         "", f"name: {NAME}", f"published_at_pt: {PUBLISHED_PT}", f'published_at_label: "{PUBLISHED_LABEL}"',
         "paper_only: true", f"off_card_until_forward_in_band_decided: {BAR}",
         "forward_start:", f"  season: {FORWARD_SEASON}", f"  week: {FORWARD_WEEK}", f'  d_cutoff_at_or_after_utc: "{FORWARD_START_UTC}"',
         "", "decision_rules:",
         '  snapshot: "D = last capture at or before that capture\'s reported kickoff minus 3 hours with a DraftKings game total (same window as spread_model / grade_extra_nfl.py)"',
         '  stale: "skip unless that D capture falls in [kickoff-12h, kickoff-3h]"',
         f"  edge_floor: {EDGE_FLOOR}   # p_model - no-vig >= 0.05 on the picked side",
         '  price_band: "enforced only at the -150 end (-155 or worse is out). Plus prices are in."',
         "  one_side_per_game: true",
         '  grade: "over/under the D total at the captured DK D price. Push = 0u. Win = American profit on 1u; loss = -1u."',
         '  clv: "informational only, only when a real C snapshot exists. Never backfill."',
         "  no_invented_prices: true", "  no_odds_api: true", "  same_week_results: false",
         "", "model:",
         '  type: "weighted ridge points-for / points-against team ratings + home + indoor-stadium flag; expected total shrunk toward the market line by w (calibrated on prior seasons only); over probability from a normal residual"',
         "  hyperparameters:"] + [f"    {k}: {json.dumps(v)}" for k, v in params_dict().items()] + [
         "  calibration_2026:"] + [f"    {k}: {json.dumps(round(v, 6) if isinstance(v, float) else v)}" for k, v in cal26.items()] + [
         "", "# sha1 of file bytes. grade_shadow.py refuses to write new picks if common.py, model.py, or dlines.py do not match.",
         "file_sha1:"] + [f"  {k}: {v}" for k, v in hashes.items()] + [f"  models/frozen_config.json: {cfg_sha}", "", f"config_sha1: {cfg_sha}", ""]
    PREREG.write_text("\n".join(y))

    print(f"weekly fits: {n_fits}  calibration 2026: {cal26}")
    for e in EDGES:
        for name in periods:
            print(_fmt(summaries[f"{name}@{e:.2f}"]))
    print(_fmt(summaries["research_2026_official"]))
    print(_fmt(summaries["research_2026_all_D_diagnostic"]))
    print("=== metrics ===")
    for k, v in metrics.items():
        print(k, json.dumps({a: b for a, b in v.items() if a != "calibration_bins"}))
    print("=== seasonal (edge 0.05) ===")
    for s in seasonal:
        print(f"  w={s['w']} sigma={s['sigma']} " + _fmt(s))
    print("2026 coverage:", cov)
    print("config sha1:", cfg_sha)


if __name__ == "__main__":
    main()

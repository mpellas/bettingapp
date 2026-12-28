"""Forward shadow grader for the frozen NFL game-totals paper model.

Official paper starts 2026 week 12, and only for games whose D cutoff
(kickoff - 3h) is at or after FORWARD_START_UTC (the publish time). Earlier games
are research only (see backtest/). No retroactive picks.

Each run:
  1. Verifies common.py / model.py / dlines.py sha1 against models/frozen_config.json.
     If a hash does not match, no new picks are written.
  2. For the requested season/week, reads already-saved DK D total snapshots, fits
     ratings from PRIOR weeks only, applies the frozen 2026 calibration (w, sigma
     from 2022-2025 walk-forward predictions), and appends a pick only when D is
     locked (now >= kickoff-3h), not stale, priced on both sides, in band, and over
     the 5-pt edge floor. At most one side per game.
  3. A pick, once written, is never changed. Only a PENDING result is filled when
     the game is final (nflverse schedules, else a captured ESPN scoreboard
     snapshot marked completed). Never invents scores or prices.
  4. Paper only. No Odds API. Off the real card until ~100 forward in-band decided sides.

Usage:
  .venv/bin/python sidecars/totals_model/grade_shadow.py --season 2026 --week 12
  .venv/bin/python sidecars/totals_model/grade_shadow.py --season 2026 --week 12 --picks-only
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from common import (BAR, D_HOURS, FORWARD_SEASON, FORWARD_START_UTC, FORWARD_WEEK, MODELS,
                    SHADOW, SNAPSHOTS, load_schedules, sha1_file, summarize_picks, units)
from dlines import d_is_usable, load_week_dc
from model import add_indoor, decide_side, fit_totals, grade_pick, raw_total

LEDGER = SHADOW / "forward_picks.csv"
LOG = SHADOW / "forward_log.txt"
CONSIDERED = SHADOW / "forward_considered.csv"
FROZEN = MODELS / "frozen_config.json"

LEDGER_COLS = [
    "period", "season", "week", "event", "game_id", "game", "kickoff_utc",
    "away_team", "home_team", "pick_side", "pick_line", "pick_price", "pick_edge",
    "p_model", "nv", "mu", "mu_raw", "w", "sigma", "D_captured_utc", "d_hours_before",
    "line_close", "price_close", "close_captured_utc",
    "pick_result", "total_points", "units", "in_band",
    "first_written_utc", "first_scored_utc", "updated_utc",
]


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log(msg: str):
    SHADOW.mkdir(parents=True, exist_ok=True)
    print(msg)
    with LOG.open("a") as f:
        f.write(f"{_now_iso()} {msg}\n")


def verify_freeze():
    if not FROZEN.exists():
        return False, f"missing freeze file {FROZEN}", None
    cfg = json.loads(FROZEN.read_text())
    hashes = cfg.get("file_sha1") or {}
    bad = []
    for name in ("common.py", "model.py", "dlines.py"):
        p = HERE / name
        if not p.exists():
            bad.append(f"{name} missing")
            continue
        got, exp = sha1_file(p), hashes.get(name)
        if not exp or got != exp:
            bad.append(f"{name}: got {got} expected {exp}")
    if bad:
        return False, "FROZEN HASH MISMATCH: " + "; ".join(bad), cfg
    return True, "ok", cfg


def _load_ledger():
    if LEDGER.exists():
        return pd.read_csv(LEDGER, dtype={"event": str})
    return pd.DataFrame(columns=LEDGER_COLS)


def _save_ledger(df):
    cols = [c for c in LEDGER_COLS if c in df.columns] + [c for c in df.columns if c not in LEDGER_COLS]
    df[cols].sort_values(["kickoff_utc", "event"], kind="mergesort").to_csv(LEDGER, index=False)


def _append_considered(row: dict):
    df = pd.DataFrame([row])
    if CONSIDERED.exists():
        old = pd.read_csv(CONSIDERED, dtype={"event": str})
        old = old[old["event"].astype(str) != str(row["event"])]
        df = pd.concat([old, df], ignore_index=True)
    df.to_csv(CONSIDERED, index=False)


def _scores_from_sched(sched, espn):
    row = sched[sched["espn"].astype(str) == str(espn)]
    if not len(row):
        return None
    r = row.iloc[0]
    if pd.isna(r["home_score"]) or pd.isna(r["away_score"]):
        return None
    return float(r["home_score"]), float(r["away_score"]), "nflverse"


def _scores_from_scoreboards(season, week, espn):
    """Last captured ESPN scoreboard snapshot that marks this event completed."""
    files = sorted(SNAPSHOTS.glob(f"*/scoreboard_{season}_2_wk{week}_*.json"), key=lambda p: p.name)
    for p in reversed(files):
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        for e in d.get("events") or []:
            if str(e.get("id")) != str(espn):
                continue
            c = (e.get("competitions") or [{}])[0]
            st = ((c.get("status") or {}).get("type") or {})
            if not st.get("completed"):
                return None  # latest snapshot says not final
            sc = {x.get("homeAway"): x.get("score") for x in c.get("competitors") or []}
            try:
                return float(sc["home"]), float(sc["away"]), f"espn_scoreboard:{p.name}"
            except Exception:
                return None
    return None


def run(season: int, week: int | None, picks_only: bool = False) -> dict:
    ok, why, cfg = verify_freeze()
    if not ok:
        _log(why)
        return {"ok": False, "error": why, "new_picks": 0, "scored": 0}
    cal_all = cfg.get("calibration_forward") or {}
    cal = cal_all.get(str(season))
    if not cal:
        _log(f"no frozen calibration for season {season}; nothing written")
        return {"ok": False, "error": "no calibration", "new_picks": 0, "scored": 0}

    sched = add_indoor(load_schedules())
    if week is None:
        weeks = sorted(sched[(sched["season"] == season) & (sched["week"] >= FORWARD_WEEK)
                             & (sched["game_type"] == "REG")]["week"].unique())
    else:
        weeks = [week]

    ledger = _load_ledger()
    existing = set(ledger["event"].astype(str)) if len(ledger) else set()
    new_picks = skipped = scored = 0
    now = _now_iso()
    fstart = pd.Timestamp(FORWARD_START_UTC)
    new_rows = []

    for w in weeks:
        if season < FORWARD_SEASON or (season == FORWARD_SEASON and int(w) < FORWARD_WEEK):
            _log(f"skip {season} week {w}: before official forward start (research only)")
            continue
        games = sched[(sched["season"] == season) & (sched["week"] == int(w)) & (sched["game_type"] == "REG")]
        if not len(games):
            _log(f"no REG games for {season} week {w}")
            continue
        fit = fit_totals(sched, season, int(w))
        assert fit.max_prior_key < (season, int(w)), "leak: same-week or future game in fit"
        dc = load_week_dc(season, int(w))
        for rec in games.itertuples(index=False):
            ev = str(rec.espn)
            info = dc.get(ev)
            considered = {"season": season, "week": int(w), "event": ev, "game_id": rec.game_id,
                          "away_team": rec.away_team, "home_team": rec.home_team, "reason": None,
                          "d_locked": None, "d_stale": None, "updated_utc": now,
                          "D_captured_utc": None if not info else info.get("D_captured_utc"),
                          "kickoff_utc": None if not info else info.get("kickoff_utc")}
            if ev in existing:
                considered["reason"] = "already_on_ledger"
                _append_considered(considered)
                continue
            if info and pd.Timestamp(info["kickoff_utc"]) - pd.Timedelta(hours=D_HOURS) < fstart:
                considered["reason"] = "before_forward_start"
                _append_considered(considered)
                skipped += 1
                continue
            usable, reason = d_is_usable(info) if info else (False, "no_D")
            considered.update({"reason": reason,
                               "d_locked": None if not info else bool(info.get("d_locked")),
                               "d_stale": None if not info else bool(info.get("d_stale"))})
            if not usable:
                _append_considered(considered)
                skipped += 1
                continue
            D = info["D"]
            mu_raw = raw_total(fit, rec.home_fran, rec.away_fran, bool(rec.neutral), rec.indoor)
            dec = decide_side(mu_raw, D["line"], cal, D["over"], D["under"])
            considered.update({"reason": dec["reason"], "pick_side": dec["pick_side"],
                               "line": dec["line"], "mu": dec["mu"], "mu_raw": dec["mu_raw"],
                               "edge_over": dec["edge_over"], "edge_under": dec["edge_under"]})
            _append_considered(considered)
            if dec["reason"] != "pick":
                skipped += 1
                continue
            C = info.get("C") or {}
            new_rows.append({
                "period": "forward", "season": season, "week": int(w), "event": ev,
                "game_id": rec.game_id, "game": info.get("game") or f"{rec.away_team} @ {rec.home_team}",
                "kickoff_utc": info["kickoff_utc"], "away_team": rec.away_team, "home_team": rec.home_team,
                "pick_side": dec["pick_side"], "pick_line": dec["pick_line"], "pick_price": dec["pick_price"],
                "pick_edge": dec["pick_edge"], "p_model": dec["p_model"], "nv": dec["nv"],
                "mu": dec["mu"], "mu_raw": dec["mu_raw"], "w": dec["w"], "sigma": dec["sigma"],
                "D_captured_utc": info.get("D_captured_utc"), "d_hours_before": info.get("d_hours_before"),
                "line_close": C.get("line"), "price_close": C.get(dec["pick_side"]),
                "close_captured_utc": info.get("close_captured_utc"),
                "pick_result": "PENDING", "total_points": None, "units": None, "in_band": True,
                "first_written_utc": now, "first_scored_utc": None, "updated_utc": now,
            })
            existing.add(ev)
            new_picks += 1

    if new_rows:
        ledger = pd.concat([ledger, pd.DataFrame(new_rows)], ignore_index=True) if len(ledger) else pd.DataFrame(new_rows)

    if not picks_only and len(ledger):
        ledger["pick_result"] = ledger["pick_result"].astype(object)
        for i, row in ledger.iterrows():
            if str(row.get("pick_result")) != "PENDING":
                continue
            ev = str(row["event"])
            got = _scores_from_sched(sched, ev) or _scores_from_scoreboards(int(row["season"]), int(row["week"]), ev)
            if got is None:
                continue
            res, tot = grade_pick(row["pick_side"], row["pick_line"], got[0], got[1])
            if res is None:
                continue
            ledger.at[i, "pick_result"] = res
            ledger.at[i, "total_points"] = tot
            ledger.at[i, "units"] = units(res, row["pick_price"])
            ledger.at[i, "first_scored_utc"] = now
            ledger.at[i, "updated_utc"] = now
            scored += 1

    if len(ledger):
        _save_ledger(ledger)

    fwd = ledger[ledger["period"] == "forward"] if len(ledger) else ledger
    n_dec = int(fwd["pick_result"].isin(["win", "loss"]).sum()) if len(fwd) else 0
    summ = summarize_picks(fwd, "pick_price", "pick_result", "forward_in_band") if len(fwd) else {"n": 0}
    _log(f"season={season} weeks={[int(x) for x in weeks]} new_picks={new_picks} skipped={skipped} "
         f"newly_scored={scored} ledger={len(fwd)} decided={n_dec} bar={n_dec}/{BAR} {summ.get('record','')}")
    for r in new_rows:
        _log(f"PICK {r['game']} {r['pick_side'].upper()} {r['pick_line']} @ {int(r['pick_price']):+d} "
             f"(model {r['mu']:.2f}, edge {r['pick_edge']:.3f}) kickoff_utc={r['kickoff_utc']}")
    return {"ok": True, "new_picks": new_picks, "skipped": skipped, "scored": scored,
            "ledger": int(len(fwd)), "decided": n_dec, "summary": summ, "new_rows": new_rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=FORWARD_SEASON)
    ap.add_argument("--week", type=int, default=None)
    ap.add_argument("--picks-only", action="store_true", help="write locked D picks; do not grade results")
    args = ap.parse_args()
    out = run(args.season, args.week, picks_only=args.picks_only)
    if not out.get("ok"):
        sys.exit(0)  # never fail a routine hook; the log has the error
    print(f"totals_model: new_picks={out['new_picks']} scored={out['scored']} "
          f"ledger={out['ledger']} decided={out['decided']}/{BAR}")


if __name__ == "__main__":
    main()

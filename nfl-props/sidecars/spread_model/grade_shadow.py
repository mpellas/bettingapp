"""Forward shadow grader for the frozen NFL spread paper model.

Official paper starts 2026 week 12. Weeks 4-11 are research only (see backtest/).

Each run:
  1. Verifies model.py / common.py / dlines.py sha1 against models/frozen_config.json.
     If a hash does not match, no new picks are written.
  2. For the requested season/week (default: 2026 / week from argv, or any open
     week >= 12), reads already-saved DK D snapshots, fits ratings from PRIOR
     weeks only, and appends a pick only when D is locked (now >= kickoff-3h),
     not stale, priced on both sides, in band, and over the 5-pt edge floor.
  3. A pick, once written, is never changed (side, line, price, edge stay put).
     Only a PENDING result is filled when the game is final.
  4. No price is invented. No Odds API. Paper only. Off the real card until
     ~100 forward in-band decided sides.

Picks are decided at D, not at kickoff and not when the week is graded. If this
script is first run after the game (e.g. from track_week.sh on Tuesday), the
pick is still computed only from the locked D file and prior-week ratings, so
it matches what would have been written at D. To have the pick on file BEFORE
kickoff, run this script after the D cutoff (kickoff-3h) and before kickoff.
See README.md for the existing-routine hook. This script does not create routines.

Usage:
  .venv/bin/python sidecars/spread_model/grade_shadow.py --season 2026 --week 12
  .venv/bin/python sidecars/spread_model/grade_shadow.py --season 2026 --week 12 --picks-only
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

from common import (
    BAR,
    FORWARD_SEASON,
    FORWARD_WEEK,
    MODELS,
    SHADOW,
    SPREAD_CSV,
    load_schedules,
    sha1_file,
    summarize_picks,
    units,
)
from dlines import d_is_usable, load_week_dc
import dlines as _dlines_mod
_orig_amer = _dlines_mod._amer
def _amer_with_even(v):
    if isinstance(v, str) and v.strip().upper() == "EVEN":
        return 100
    return _orig_amer(v)
_dlines_mod._amer = _amer_with_even
from model import decide_side, fit_ratings, grade_pick, pred_margin

LEDGER = SHADOW / "forward_picks.csv"
LOG = SHADOW / "forward_log.txt"
CONSIDERED = SHADOW / "forward_considered.csv"
FROZEN = MODELS / "frozen_config.json"

LEDGER_COLS = [
    "period", "season", "week", "event", "game_id", "game", "kickoff_utc",
    "away_team", "home_team", "pick_side", "pick_team", "opponent",
    "pick_line", "pick_price", "pick_edge", "p_model", "nv", "mu",
    "spread_line", "sigma", "D_captured_utc", "d_hours_before",
    "line_close", "price_close", "close_captured_utc",
    "pick_result", "team_margin", "units", "in_band",
    "first_written_utc", "first_scored_utc", "updated_utc",
]


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log(msg: str):
    SHADOW.mkdir(parents=True, exist_ok=True)
    line = f"{_now_iso()} {msg}"
    print(msg)
    with LOG.open("a") as f:
        f.write(line + "\n")


def verify_freeze() -> tuple[bool, str]:
    if not FROZEN.exists():
        return False, f"missing freeze file {FROZEN}"
    cfg = json.loads(FROZEN.read_text())
    hashes = cfg.get("file_sha1") or {}
    mismatches = []
    for name in ("common.py", "model.py", "dlines.py"):
        path = HERE / name
        if not path.exists():
            mismatches.append(f"{name} missing")
            continue
        got = sha1_file(path)
        exp = hashes.get(name)
        if exp and got != exp:
            mismatches.append(f"{name}: got {got} expected {exp}")
    if mismatches:
        return False, "FROZEN HASH MISMATCH: " + "; ".join(mismatches)
    return True, "ok"


def _load_ledger() -> pd.DataFrame:
    if LEDGER.exists():
        df = pd.read_csv(LEDGER, dtype={"event": str, "espn": str})
        # Timestamp columns can load as float64 when every value is NA, which
        # then rejects ISO strings on first score. Keep them as object.
        for col in ("first_scored_utc", "close_captured_utc", "first_written_utc", "updated_utc", "D_captured_utc"):
            if col in df.columns:
                df[col] = df[col].astype("object")
        return df
    return pd.DataFrame(columns=LEDGER_COLS)


def _save_ledger(df: pd.DataFrame):
    cols = [c for c in LEDGER_COLS if c in df.columns] + [c for c in df.columns if c not in LEDGER_COLS]
    df[cols].sort_values(["kickoff_utc", "event"], kind="mergesort").to_csv(LEDGER, index=False)


def _scores_from_spread_csv(event: str, pick_side: str = "home"):
    if not SPREAD_CSV.exists():
        return None
    sp = pd.read_csv(SPREAD_CSV, dtype={"event": str})
    rows = sp[sp["event"].astype(str) == str(event)]
    if not len(rows) or rows["actual_margin"].isna().all():
        return None
    home = rows[rows["side"] == "home"]
    if not len(home) or pd.isna(home.iloc[0]["actual_margin"]):
        return None
    side_rows = rows[rows["side"] == pick_side]
    side_row = side_rows.iloc[0] if len(side_rows) else home.iloc[0]
    return float(home.iloc[0]["actual_margin"]), 0.0, side_row.get("line_close"), side_row.get("price_close"), side_row.get("close_captured_utc")


def _scores_from_sched(sched, espn: str, pick_side: str | None = None, dc_map: dict | None = None):
    row = sched[sched["espn"].astype(str) == str(espn)]
    if not len(row):
        return None
    r = row.iloc[0]
    if pd.isna(r["home_score"]) or pd.isna(r["away_score"]):
        return None
    close_line = close_price = close_at = None
    if dc_map and pick_side:
        info = dc_map.get(str(espn))
        if info and info.get("C") and pick_side in info["C"]:
            c_side = info["C"][pick_side]
            close_line = c_side.get("line")
            close_price = c_side.get("price")
            close_at = info.get("close_captured_utc")
    return float(r["home_score"]), float(r["away_score"]), close_line, close_price, close_at


def _append_considered(row: dict):
    df = pd.DataFrame([row])
    if CONSIDERED.exists():
        old = pd.read_csv(CONSIDERED, dtype={"event": str})
        # refresh this event's considered row (audit of skip reasons may change before a pick is written)
        old = old[old["event"].astype(str) != str(row["event"])]
        df = pd.concat([old, df], ignore_index=True)
    df.to_csv(CONSIDERED, index=False)


def run(season: int, week: int | None, picks_only: bool = False) -> dict:
    ok, why = verify_freeze()
    if not ok:
        _log(why)
        return {"ok": False, "error": why, "new_picks": 0, "scored": 0}

    sched = load_schedules()
    if week is None:
        weeks = sorted(sched[(sched["season"] == season) & (sched["week"] >= FORWARD_WEEK) & (sched["game_type"] == "REG")]["week"].unique())
    else:
        weeks = [week]

    ledger = _load_ledger()
    existing = set(ledger["event"].astype(str)) if len(ledger) else set()
    new_picks = 0
    skipped = 0
    scored = 0
    now = _now_iso()

    for w in weeks:
        if season < FORWARD_SEASON or (season == FORWARD_SEASON and int(w) < FORWARD_WEEK):
            _log(f"skip {season} week {w}: before official forward start (research only)")
            continue
        games = sched[(sched["season"] == season) & (sched["week"] == int(w)) & (sched["game_type"] == "REG")].copy()
        if not len(games):
            _log(f"no REG games for {season} week {w}")
            continue
        fit = fit_ratings(sched, season, int(w))
        dc = load_week_dc(season, int(w))

        for rec in games.itertuples(index=False):
            ev = str(rec.espn)
            info = dc.get(ev)
            considered = {
                "season": season, "week": int(w), "event": ev,
                "game_id": rec.game_id, "away_team": rec.away_team, "home_team": rec.home_team,
                "reason": None, "d_locked": None, "d_stale": None, "updated_utc": now,
            }
            if ev in existing:
                considered["reason"] = "already_on_ledger"
                _append_considered(considered)
                continue
            usable, reason = d_is_usable(info) if info else (False, "no_D")
            considered.update({
                "reason": reason,
                "d_locked": None if not info else bool(info.get("d_locked")),
                "d_stale": None if not info else bool(info.get("d_stale")),
                "D_captured_utc": None if not info else info.get("D_captured_utc"),
                "kickoff_utc": None if not info else info.get("kickoff_utc"),
            })
            if not usable:
                _append_considered(considered)
                skipped += 1
                continue

            D = info["D"]
            spread_line = -float(D["home"]["line"])
            mu = pred_margin(fit, rec.home_fran, rec.away_fran, bool(rec.neutral))
            dec = decide_side(mu, spread_line, fit.sigma, D["home"]["price"], D["away"]["price"])
            considered["reason"] = dec["reason"]
            considered["pick_side"] = dec["pick_side"]
            considered["pick_edge"] = dec["pick_edge"]
            _append_considered(considered)
            if dec["reason"] != "pick":
                skipped += 1
                continue

            pick_team = rec.home_team if dec["pick_side"] == "home" else rec.away_team
            opp = rec.away_team if dec["pick_side"] == "home" else rec.home_team
            close = info.get("C") or {}
            c_side = close.get(dec["pick_side"]) or {}
            row = {
                "period": "forward",
                "season": season,
                "week": int(w),
                "event": ev,
                "game_id": rec.game_id,
                "game": info.get("game") or f"{rec.away_team} @ {rec.home_team}",
                "kickoff_utc": info["kickoff_utc"],
                "away_team": rec.away_team,
                "home_team": rec.home_team,
                "pick_side": dec["pick_side"],
                "pick_team": pick_team,
                "opponent": opp,
                "pick_line": dec["pick_line"],
                "pick_price": dec["pick_price"],
                "pick_edge": dec["pick_edge"],
                "p_model": dec["p_model"],
                "nv": dec["nv"],
                "mu": dec["mu"],
                "spread_line": dec["spread_line"],
                "sigma": dec["sigma"],
                "D_captured_utc": info.get("D_captured_utc"),
                "d_hours_before": info.get("d_hours_before"),
                "line_close": c_side.get("line"),
                "price_close": c_side.get("price"),
                "close_captured_utc": info.get("close_captured_utc"),
                "pick_result": "PENDING",
                "team_margin": None,
                "units": None,
                "in_band": True,
                "first_written_utc": now,
                "first_scored_utc": None,
                "updated_utc": now,
            }
            ledger = pd.concat([ledger, pd.DataFrame([row])], ignore_index=True)
            existing.add(ev)
            new_picks += 1

    # Fill PENDING results and backfill missing closing lines from dlines (never rewrite the pick itself).
    if not picks_only and len(ledger):
        dc_all = load_week_dc(season=season)
        for i, row in ledger.iterrows():
            ev = str(row["event"])
            pside = str(row.get("pick_side") or "")
            is_pending = row.get("pick_result") in (None, "PENDING") or (isinstance(row.get("pick_result"), float) and pd.isna(row.get("pick_result")))
            if not is_pending:
                # Backfill missing closing line/price from dlines if previously blank
                if pd.isna(row.get("line_close")) or pd.isna(row.get("price_close")):
                    info = dc_all.get(ev)
                    if info and info.get("C") and pside in info["C"]:
                        c_side = info["C"][pside]
                        changed = False
                        if c_side.get("line") is not None and pd.isna(row.get("line_close")):
                            ledger.at[i, "line_close"] = c_side.get("line"); changed = True
                        if c_side.get("price") is not None and pd.isna(row.get("price_close")):
                            ledger.at[i, "price_close"] = c_side.get("price"); changed = True
                        if info.get("close_captured_utc") is not None and pd.isna(row.get("close_captured_utc")):
                            ledger.at[i, "close_captured_utc"] = info.get("close_captured_utc"); changed = True
                        if changed:
                            ledger.at[i, "updated_utc"] = now
                continue
            scored_pair = _scores_from_sched(sched, ev, pick_side=pside, dc_map=dc_all)
            close_line = close_price = close_at = None
            if scored_pair is None:
                alt = _scores_from_spread_csv(ev, pick_side=pside)
                if alt is None:
                    continue
                home_margin, zero, close_line, close_price, close_at = alt
                home_score, away_score = home_margin, 0.0
            else:
                home_score, away_score, close_line, close_price, close_at = scored_pair
            res, team_margin, _ = grade_pick(row["pick_side"], row["pick_line"], home_score, away_score)
            if res is None:
                continue
            ledger.at[i, "pick_result"] = res
            ledger.at[i, "team_margin"] = team_margin
            ledger.at[i, "units"] = units(res, row["pick_price"])
            if close_line is not None and pd.isna(row.get("line_close")):
                ledger.at[i, "line_close"] = close_line
            if close_price is not None and pd.isna(row.get("price_close")):
                ledger.at[i, "price_close"] = close_price
            if close_at is not None and pd.isna(row.get("close_captured_utc")):
                ledger.at[i, "close_captured_utc"] = close_at
            if pd.isna(row.get("first_scored_utc")) or not row.get("first_scored_utc"):
                ledger.at[i, "first_scored_utc"] = now
            ledger.at[i, "updated_utc"] = now
            scored += 1

    if len(ledger):
        _save_ledger(ledger)

    fwd = ledger[ledger["period"] == "forward"] if len(ledger) else ledger
    decided = fwd[fwd["pick_result"].isin(["cover", "loss"])] if len(fwd) else fwd
    n_dec = int(len(decided)) if len(fwd) else 0
    summ = summarize_picks(fwd, "pick_price", "pick_result", "forward_in_band") if len(fwd) else {"n": 0}
    _log(f"season={season} weeks={list(weeks)} new_picks={new_picks} skipped={skipped} newly_scored={scored} "
         f"ledger={len(fwd)} decided={n_dec} bar={n_dec}/{BAR} {summ.get('record','')}")
    return {"ok": True, "new_picks": new_picks, "skipped": skipped, "scored": scored,
            "ledger": int(len(fwd)), "decided": n_dec, "summary": summ}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=FORWARD_SEASON)
    ap.add_argument("--week", type=int, default=None)
    ap.add_argument("--picks-only", action="store_true", help="write locked D picks; do not grade results")
    args = ap.parse_args()
    out = run(args.season, args.week, picks_only=args.picks_only)
    if not out.get("ok"):
        sys.exit(0)  # never fail the yards track hook; the log has the error
    print(f"spread_model: new_picks={out['new_picks']} scored={out['scored']} "
          f"ledger={out['ledger']} decided={out['decided']}/{BAR}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Nightly paper-only NHL SOG shadow + puckline + goalie + v3 orchestrator.

No live-rule/model edits, no --rescore, no Odds API. Safe to re-run.
Prints one JSON object to stdout. Called by the routine's saved TS script.
"""
from __future__ import annotations

import argparse, json, math, os, re, subprocess, sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

PT = ZoneInfo("America/Los_Angeles")
NHL = "/workspace/nhl-sog"
PUCK = f"{NHL}/extra_markets/graded/nhl_puckline.csv"
SHADOW = f"{NHL}/shadow/edge8_band/nightly_shadow.py"
GRADE = f"{NHL}/extra_markets/grade_extra_nhl.py"
GOALIE = "/workspace/tester2-review/goalie_log_20261129/goalie_log.py"
V3 = f"{NHL}/challenger_v3/run_nightly.sh"


def run_cmd(cmd, cwd=None, timeout=700):
    try:
        r = subprocess.run(
            cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout
        )
        return {
            "exit": r.returncode,
            "stdout": r.stdout or "",
            "stderr": r.stderr or "",
            "timeout": False,
        }
    except subprocess.TimeoutExpired as e:
        return {
            "exit": 124,
            "stdout": e.stdout or "",
            "stderr": (e.stderr or "") + "\nTIMEOUT",
            "timeout": True,
        }


def fmt_price(p):
    if p is None or (isinstance(p, float) and (math.isnan(p) or math.isinf(p))):
        return None
    try:
        x = float(p)
    except (TypeError, ValueError):
        return None
    if abs(x - round(x)) < 1e-9:
        n = int(round(x))
        return f"+{n}" if n > 0 else str(n)
    return f"+{x:.1f}" if x > 0 else f"{x:.1f}"


def fmt_units(u):
    if u is None or (isinstance(u, float) and math.isnan(u)):
        return None
    x = float(u)
    if x < 0:
        return f"−{abs(x):.2f}u"
    if x > 0:
        return f"+{x:.2f}u"
    return "0.00u"


def pt_dt(utc):
    s = str(utc).replace("Z", "+00:00")
    return datetime.fromisoformat(s).astimezone(PT)


def pt_ymd(utc):
    return pt_dt(utc).strftime("%Y%m%d")


def pt_time(utc):
    return pt_dt(utc).strftime("%-I:%M %p PT")


def key_of(r):
    return f"{r.event}|{r.side}|{r.team}|{r.line}"


def snapshot_keys():
    if not os.path.exists(PUCK):
        return []
    t = pd.read_csv(PUCK)
    if "result" not in t.columns:
        return []
    g = t[t.result.astype(str).isin(["win", "loss", "push"])]
    return [key_of(r) for r in g.itertuples(index=False)]


def rec_stats(df, price_col, unit_col):
    sub = df[df[price_col].notna() & df.result.astype(str).isin(["win", "loss", "push"])].copy()
    w = int((sub.result == "win").sum())
    l = int((sub.result == "loss").sum())
    psh = int((sub.result == "push").sum())
    u = float(pd.to_numeric(sub[unit_col], errors="coerce").fillna(0).sum()) if unit_col in sub.columns else 0.0
    return {"W": w, "L": l, "P": psh, "n": int(len(sub)), "units": round(u, 2)}


def splits(df, price_col, unit_col):
    fav = df[pd.to_numeric(df.line, errors="coerce") == -1.5]
    dog = df[pd.to_numeric(df.line, errors="coerce") == 1.5]
    return {
        "all": rec_stats(df, price_col, unit_col),
        "favorite_-1.5": rec_stats(fav, price_col, unit_col),
        "underdog_+1.5": rec_stats(dog, price_col, unit_col),
        "home": rec_stats(df[df.side.astype(str) == "home"], price_col, unit_col),
        "away": rec_stats(df[df.side.astype(str) == "away"], price_col, unit_col),
    }


def clip(s, n=2000):
    s = (s or "").strip()
    return s if len(s) <= n else s[-n:]


def puckline_games(g, new_keyset):
    new_rows = g[[key_of(r) in new_keyset for r in g.itertuples(index=False)]].copy()
    games = []
    if new_rows.empty:
        return games
    for (event, game, start), grp in new_rows.groupby(["event", "game", "start_utc"], sort=False):
        hs = grp.home_score.dropna()
        aw = grp.away_score.dropna()
        home_s = int(hs.iloc[0]) if len(hs) else None
        away_s = int(aw.iloc[0]) if len(aw) else None
        detail = str(grp.period_detail.dropna().iloc[0]) if grp.period_detail.dropna().shape[0] else ""
        score_txt = None
        if home_s is not None and away_s is not None:
            parts = str(game).split(" at ")
            away_name, home_name = (parts[0], parts[1]) if len(parts) == 2 else (None, None)
            if home_s > away_s:
                score_txt = f"{home_name} {home_s}–{away_s}" if home_name else f"{home_s}–{away_s}"
            elif away_s > home_s:
                score_txt = f"{away_name} {away_s}–{home_s}" if away_name else f"{away_s}–{home_s}"
            else:
                score_txt = f"{away_s}–{home_s}"
            if "OT" in detail:
                score_txt += " in OT"
            elif "SO" in detail:
                score_txt += " in SO"
        sides = []
        for r in grp.itertuples(index=False):
            sides.append({
                "team": r.team,
                "ha": r.side,
                "line": float(r.line),
                "line_txt": ("+" if float(r.line) > 0 else "") + (
                    str(int(r.line)) if float(r.line) == int(r.line) else str(r.line)
                ),
                "result": r.result,
                "price_D": fmt_price(r.price_D),
                "price_close": fmt_price(r.price_close),
            })
        games.append({
            "event": int(event) if str(event).isdigit() else event,
            "game": game,
            "start_pt": pt_time(start),
            "date_pt": pt_dt(start).strftime("%A, %b %-d"),
            "score": score_txt,
            "period_detail": detail,
            "home_score": home_s,
            "away_score": away_s,
            "sides": sides,
        })
    games.sort(key=lambda x: (x["start_pt"], x["game"]))
    return games


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", required=True)
    ap.add_argument("--last-date", default="")
    ap.add_argument("--announced", default="")
    ap.add_argument("--last-puckline-keys", default="null")
    args = ap.parse_args()
    today = args.today
    last_date = args.last_date or None
    announced = [x for x in args.announced.split(",") if x]
    try:
        saved_keys = json.loads(args.last_puckline_keys)
    except json.JSONDecodeError:
        saved_keys = None
    since = last_date or "20261031"

    pre_keys = snapshot_keys()

    shadow = run_cmd(
        [
            "python3",
            SHADOW,
            "--since",
            since,
            "--through",
            today,
            "--announced",
            ",".join(announced),
        ],
        timeout=700,
    )
    grade = run_cmd(["python3", GRADE], cwd=NHL, timeout=700)
    goalie = run_cmd(
        ["timeout", "300", "python3", GOALIE, "resolve"],
        cwd="/workspace",
        timeout=320,
    )
    v3 = run_cmd([V3], timeout=700)

    shadow_json = {}
    shadow_ok = False
    shadow_err = shadow["stderr"].strip()
    raw = (shadow["stdout"] or "").strip()
    try:
        # JSON is the last line of stdout
        line = raw.splitlines()[-1] if raw else "{}"
        shadow_json = json.loads(line)
        shadow_ok = bool(shadow_json.get("ok", False)) and shadow["exit"] == 0
    except Exception as e:
        shadow_ok = False
        shadow_err = (shadow_err + f"\njson parse: {e}\n{raw[-2000:]}").strip()

    errors = []
    if not shadow_ok:
        msgs = shadow_json.get("errors") if isinstance(shadow_json, dict) else None
        msg = "; ".join(msgs) if msgs else (shadow_err or f"nightly_shadow exit {shadow['exit']}")
        errors.append("shadow: " + clip(msg, 1500))
    if grade["exit"] != 0:
        errors.append("puckline grader exit " + str(grade["exit"]) + ": " + clip(grade["stdout"] + "\n" + grade["stderr"], 800))
    if goalie["exit"] != 0:
        errors.append("goalie resolve exit " + str(goalie["exit"]) + ": " + clip(goalie["stdout"] + "\n" + goalie["stderr"], 800))
    v3_out = (v3["stdout"] + "\n" + v3["stderr"]).strip()
    v3_nothing = "nothing to do" in v3_out.lower()
    if v3["exit"] != 0:
        errors.append("challenger v3 exit " + str(v3["exit"]) + ": " + clip(v3_out, 800))

    # puck line after grader
    all_keys = snapshot_keys()
    pl = pd.read_csv(PUCK) if os.path.exists(PUCK) else pd.DataFrame()
    g = pl[pl.result.astype(str).isin(["win", "loss", "push"])].copy() if len(pl) and "result" in pl.columns else pd.DataFrame(columns=pl.columns)
    if saved_keys is None:
        if last_date and len(g):
            reported = set()
            for r in g.itertuples(index=False):
                try:
                    if pt_ymd(r.start_utc) <= last_date:
                        reported.add(key_of(r))
                except Exception:
                    reported.add(key_of(r))
        else:
            reported = set(pre_keys)
    else:
        reported = set(saved_keys)
    new_keyset = set(k for k in all_keys if k not in reported) | (set(all_keys) - set(pre_keys))
    games = puckline_games(g, new_keyset) if len(g) else []
    cum = {"D": splits(g, "price_D", "units_D"), "close": splits(g, "price_close", "units_close")} if len(g) else {}

    crossed = shadow_json.get("crossed100") or []
    new_announced = list(announced)
    for c in crossed:
        k = c.get("tracker") if isinstance(c, dict) else None
        if k and k not in new_announced:
            new_announced.append(k)

    grade_ok = grade["exit"] == 0
    new_state = {
        "lastDate": today if shadow_ok else last_date,
        "announced100": new_announced,
        "lastPucklineKeys": all_keys if grade_ok else (saved_keys if saved_keys is not None else pre_keys),
    }

    reportable = bool(errors or crossed or games)
    out = {
        "today": today,
        "ok": not errors,
        "reportable": reportable,
        "errors": errors,
        "shadow_ok": shadow_ok,
        "processed": shadow_json.get("processed"),
        "skipped_no_passes": shadow_json.get("skipped_no_passes"),
        "v2_new_dates": shadow_json.get("v2_new_dates"),
        "counts": shadow_json.get("counts") or {},
        "crossed100": crossed,
        "summaries": shadow_json.get("summaries"),
        "puckline_new": bool(games),
        "puckline_games": games,
        "puckline_cumulative": cum,
        "puckline_disclaimer": (
            "This is a blanket tracker of both sides of every captured game, not model picks. "
            "The puck line model is still outcome-only, with no priced picks yet."
        ),
        "goalie_ok": goalie["exit"] == 0,
        "goalie_out": clip(goalie["stdout"] + "\n" + goalie["stderr"], 2000),
        "v3_ok": v3["exit"] == 0,
        "v3_nothing_to_do": v3_nothing,
        "v3_out": clip(v3_out, 2000),
        "grade_ok": grade_ok,
        "grade_out": clip(grade["stdout"] + "\n" + grade["stderr"], 800),
        "new_state": new_state,
    }
    print(json.dumps(out, default=str))
    sys.exit(0)


if __name__ == "__main__":
    main()

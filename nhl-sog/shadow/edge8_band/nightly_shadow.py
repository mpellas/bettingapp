#!/usr/bin/env python3
"""Nightly paper-only NHL SOG shadow trackers (enh1, shrink50, edge8, v2).

No live-rule/model edits, no --rescore, no Odds API. Grades from NHL.com box scores.
Usage: python3 nightly_shadow.py --since YYYYMMDD --through YYYYMMDD [--announced k1,k2]
Prints one JSON object to stdout; diagnostic text to stderr.
"""
from __future__ import annotations

import argparse, json, os, subprocess, sys, glob, traceback
from datetime import datetime, timedelta

import pandas as pd

NHL = "/workspace/nhl-sog"
ENH = os.environ.get("SHADOW_ENH_DIR", "/workspace/tester1-review/enh1_promo_under")  # 2026-11-29: override for a GitHub checkout
CH = os.environ.get("SHADOW_CH_DIR", "/workspace/tester1-review/item4_overbias/challenger")  # 2026-11-29: override for a GitHub checkout
E8 = "/workspace/nhl-sog/shadow/edge8_band"
V2 = "/workspace/nhl-sog/challenger_v2"
sys.path.insert(0, E8)
import nhlbox as nb  # noqa: E402

TRACKERS = (
    "enh1_would_list",
    "enh1_all_promo",
    "shrink_live",
    "shrink_challenger",
    "shrink_ch_only",
    "edge8_candidates",
    "edge8_board",
    "v2_w_only_ev5",
    "v2_w_only_nv5",
    "v2_w_c_ev5",
    "v2_w_c_nv5",
)


def daterange(a: str, b: str):
    cur = datetime.strptime(a, "%Y%m%d")
    end = datetime.strptime(b, "%Y%m%d")
    while cur <= end:
        yield cur.strftime("%Y%m%d")
        cur += timedelta(days=1)


def gate_hours(date: str):
    files = sorted(glob.glob(f"{NHL}/picks/{date}_D_[0-9][0-9][0-9][0-9]_GATE.csv"))
    return [os.path.basename(f).split("_D_")[1][:4] for f in files]


def _bool(s):
    return pd.Series(s).astype(str).str.lower().isin(["true", "1", "yes"])


def _graded_n(path, mask=None):
    if not os.path.exists(path):
        return 0
    t = pd.read_csv(path)
    if mask is not None:
        t = t[mask(t)]
    if "result" in t.columns:
        t = t[t.result.isin(["W", "L", "P"])]
    return int(len(t))


def _v2_n(col_n):
    path = os.path.join(V2, "forward_log.csv")
    if not os.path.exists(path):
        return 0
    t = pd.read_csv(path)
    if col_n not in t.columns or t.empty:
        return 0
    return int(pd.to_numeric(t[col_n], errors="coerce").fillna(0).sum())


def counts():
    enh = f"{ENH}/forward/tally.csv"
    sh = f"{CH}/forward/tally.csv"
    e8 = f"{E8}/tally.csv"
    return {
        "enh1_would_list": _graded_n(enh, lambda t: _bool(t.makes_list)),
        "enh1_all_promo": _graded_n(enh),
        "shrink_live": _graded_n(sh, lambda t: _bool(t.live_list)),
        "shrink_challenger": _graded_n(sh, lambda t: _bool(t.ch_list)),
        "shrink_ch_only": _graded_n(sh, lambda t: _bool(t.ch_list) & ~_bool(t.live_list)),
        "edge8_candidates": _graded_n(e8, lambda t: _bool(t.rule_edge8_band)),
        "edge8_board": _graded_n(e8, lambda t: _bool(t.board_edge8_band)),
        "v2_w_only_ev5": _v2_n("w_only_ev5_n"),
        "v2_w_only_nv5": _v2_n("w_only_nv5_n"),
        "v2_w_c_ev5": _v2_n("w_c_ev5_n"),
        "v2_w_c_nv5": _v2_n("w_c_nv5_n"),
    }


def _run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout or "")[-4000:]
        raise RuntimeError(f"cmd failed ({r.returncode}): {' '.join(cmd)}\n{msg}")
    return r


def process_date(date: str, errors: list):
    hours = gate_hours(date)
    if not hours:
        return "no_passes"
    # Copy today's window passes into the paper copies (not the live tree).
    for dest in (f"{ENH}/nhl-sog_copy/picks", f"{CH}/src/picks"):
        os.makedirs(dest, exist_ok=True)
        for h in hours:
            for suffix in (f"{date}_D_{h}.csv", f"{date}_D_{h}_GATE.csv"):
                src = f"{NHL}/picks/{suffix}"
                if os.path.exists(src):
                    _run(["cp", "-a", src, f"{dest}/{suffix}"])
    missing = []
    for h in hours:
        if not os.path.exists(f"{ENH}/forward/slate_{date}_{h}.csv") or not os.path.exists(
            f"{CH}/forward/slate_{date}_{h}.csv"
        ):
            missing.append(h)
    try:
        for h in missing:
            enh_out = f"{ENH}/forward/slate_{date}_{h}.csv"
            _run(
                [
                    "python3",
                    "shadow_no_promo_under.py",
                    f"picks/{date}_D_{h}.csv",
                    f"picks/{date}_D_{h}_GATE.csv",
                    enh_out,
                ],
                cwd=ENH,
            )
            # shadow_no_promo_under writes nothing when a slate has no promo-vetoed unders
            if not os.path.exists(enh_out) or os.path.getsize(enh_out) == 0:
                with open(enh_out, "w") as f:
                    f.write("pass_id,game,player,line\n")
            _run(
                [
                    "python3",
                    "shadow_shrink50.py",
                    "slate",
                    f"src/picks/{date}_D_{h}.csv",
                    f"src/picks/{date}_D_{h}_GATE.csv",
                    "--out",
                    f"forward/slate_{date}_{h}.csv",
                ],
                cwd=CH,
            )
        _run(["python3", f"{ENH}/forward/tally_forward.py", date])
        _run(["python3", f"{CH}/forward/tally_forward.py", date])
        _run(["python3", f"{E8}/edge8_band.py", date])
    except Exception as e:
        errors.append(f"{date}: {e}")
        return "error"
    return "processed" if missing else "tallied"


def regrade_pending():
    jobs = [
        (f"{ENH}/forward/tally.csv", ("dk_price", "shop_at")),
        (f"{CH}/forward/tally.csv", ("dk_price", "live_shop_at", "ch_shop_at")),
        (f"{E8}/tally.csv", ("dk_price",)),
    ]
    for path, prices in jobs:
        if not os.path.exists(path):
            continue
        T = pd.read_csv(path)
        if "result" not in T.columns:
            continue
        pend = T.result.isin(["PENDING"])
        if not pend.any():
            continue
        drop = [c for c in T.columns if c in ("actual", "result") or str(c).startswith("u_")]
        g = nb.grade(T[pend].drop(columns=drop), prices)
        T = pd.concat([T[~pend], g], ignore_index=True)
        T.to_csv(path, index=False)


def run_v2(errors: list):
    new_dates = []
    log = os.path.join(V2, "forward_log.csv")
    before = set()
    if os.path.exists(log):
        old = pd.read_csv(log, dtype={"date": str})
        if "date" in old.columns and len(old):
            before = set(old["date"].astype(str).tolist())
    try:
        _run(["python3", os.path.join(V2, "forward_daily.py"), "--graded-dir", f"{NHL}/graded/"])
    except Exception as e:
        errors.append(f"v2: {e}")
        return new_dates
    if os.path.exists(log):
        now = pd.read_csv(log, dtype={"date": str})
        if "date" in now.columns and len(now):
            new_dates = sorted(set(now["date"].astype(str)) - before)
    return new_dates


def summaries():
    out = {}
    for path, key in (
        (f"{ENH}/forward/summary.csv", "enh1"),
        (f"{CH}/forward/summary.csv", "shrink50"),
        (f"{E8}/summary.csv", "edge8"),
    ):
        if os.path.exists(path):
            out[key] = pd.read_csv(path).to_dict(orient="records")
    log = os.path.join(V2, "forward_log.csv")
    if os.path.exists(log):
        t = pd.read_csv(log, dtype={"date": str})
        out["v2_forward_days"] = 0 if t.empty or "date" not in t.columns else int(t["date"].nunique())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True, help="first date to consider (YYYYMMDD, inclusive)")
    ap.add_argument("--through", required=True, help="last date to consider (YYYYMMDD, inclusive)")
    ap.add_argument("--announced", default="", help="comma-separated tracker keys already announced at 100")
    args = ap.parse_args()
    announced = {x for x in args.announced.split(",") if x}
    errors: list[str] = []
    before = counts()
    processed, skipped, errored = [], [], []
    try:
        for d in daterange(args.since, args.through):
            st = process_date(d, errors)
            if st == "no_passes":
                skipped.append(d)
            elif st == "error":
                errored.append(d)
            else:
                processed.append(d)
        regrade_pending()
        v2_new = run_v2(errors)
    except Exception:
        errors.append(traceback.format_exc()[-4000:])
        v2_new = []
    after = counts()
    crossed = []
    for k in TRACKERS:
        b, a = before.get(k, 0), after.get(k, 0)
        if b < 100 <= a and k not in announced:
            crossed.append({"tracker": k, "before": b, "after": a})
    result = {
        "ok": not errors,
        "processed": processed,
        "skipped_no_passes": skipped,
        "errored": errored,
        "v2_new_dates": v2_new,
        "errors": errors,
        "counts": after,
        "crossed100": crossed,
        "summaries": summaries(),
    }
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()

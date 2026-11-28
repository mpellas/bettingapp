"""Shared helpers for the NFL game-totals (over/under total points) paper sidecar.

Paper only. Price band is enforced only at the -150 end. No prices are invented.
Mirrors sidecars/spread_model/common.py (that directory is frozen and not imported).
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
RAW_SCHEDULES = DATA / "cache" / "raw" / "schedules.parquet"
SNAPSHOTS = DATA / "snapshots"
CAPTURE_LOG = SNAPSHOTS / "capture_log.jsonl"
MODELS = HERE / "models"
SHADOW = HERE / "shadow"
BACKTEST = HERE / "backtest"
for _p in (MODELS, SHADOW, BACKTEST):
    _p.mkdir(parents=True, exist_ok=True)

# Locked decision rules (also written into the freeze / prereg).
BAND_FLOOR = -150          # -155 or worse is out of band; plus prices are in
EDGE_FLOOR = 0.05          # 5 probability points vs no-vig
STALE_HOURS = 12.0         # D must fall in [kickoff-12h, kickoff-3h]
D_HOURS = 3.0
C_MINUTES = 30.0
FORWARD_SEASON = 2026
FORWARD_WEEK = 12
# No retroactive picks: a game is official forward paper only if its D cutoff
# (kickoff - 3h) is at or after the publish time below. Earlier week-12 games
# (GB@LA, CHI@DET, PHI@DAL, KC@BUF) had passed D before this model existed.
FORWARD_START_UTC = "2026-11-27T00:00:00+00:00"   # Thu Nov 26, 2026 4:00 PM PT
BAR = 100

FRANCHISE = {"OAK": "LV", "SD": "LAC", "STL": "LA"}


def franchise(abbr):
    if abbr is None or (isinstance(abbr, float) and math.isnan(abbr)):
        return None
    a = str(abbr).strip().upper()
    if a in ("LAR", "RAMS"):
        a = "LA"
    if a in ("WSH", "WASHINGTON"):
        a = "WAS"
    return FRANCHISE.get(a, a)


def sha1_file(path: Path) -> str:
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def _isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def am2p(price):
    """American odds -> implied probability (with juice)."""
    if _isnan(price):
        return None
    a = float(price)
    if a == 0:
        return None
    return -a / (-a + 100.0) if a < 0 else 100.0 / (a + 100.0)


def novig(price_over, price_under):
    """Two-sided no-vig probabilities (over, under). None if either price is missing."""
    po, pu = am2p(price_over), am2p(price_under)
    if po is None or pu is None or po + pu <= 0:
        return None, None
    s = po + pu
    return po / s, pu / s


def in_band(price) -> bool:
    if _isnan(price):
        return False
    return float(price) >= BAND_FLOOR


def ou_result(side: str, total_points, line) -> str | None:
    """win / loss / push for an over or under at `line`."""
    if _isnan(total_points) or _isnan(line) or side not in ("over", "under"):
        return None
    t, l = float(total_points), float(line)
    if t == l:
        return "push"
    return "win" if ((t > l) == (side == "over")) else "loss"


def units(result, price):
    """Profit on 1 unit at American odds. Push = 0; missing price or result = None."""
    if result == "push":
        return 0.0
    if result is None or _isnan(price):
        return None
    if result == "loss":
        return -1.0
    if result != "win":
        return None
    p = float(price)
    return round(100.0 / abs(p), 4) if p < 0 else round(p / 100.0, 4)


def summarize_picks(df: pd.DataFrame, price_col="pick_price", result_col="pick_result", label="") -> dict:
    """W-L-P, units, ROI, hit rate vs average break-even at real prices."""
    empty = {"label": label, "n": 0, "wins": 0, "losses": 0, "pushes": 0, "hit_rate": None,
             "units": None, "roi": None, "avg_breakeven": None, "record": "0-0-0",
             "note": "no priced graded sides"}
    if df is None or len(df) == 0:
        return empty
    d = df[df[price_col].notna() & df[result_col].isin(["win", "loss", "push"])].copy()
    if not len(d):
        return empty
    d["u"] = [units(r, p) for r, p in zip(d[result_col], d[price_col])]
    w = int((d[result_col] == "win").sum())
    l = int((d[result_col] == "loss").sum())
    p = int((d[result_col] == "push").sum())
    u = float(pd.Series(d["u"]).sum())
    be = [am2p(x) for x in d[price_col]]
    be = [x for x in be if x is not None]
    return {
        "label": label, "n": int(len(d)), "wins": w, "losses": l, "pushes": p,
        "hit_rate": round(w / (w + l), 4) if (w + l) else None,
        "units": round(u, 2), "roi": round(u / len(d), 4),
        "avg_breakeven": round(sum(be) / len(be), 4) if be else None,
        "record": f"{w}-{l}-{p}",
    }


def load_schedules() -> pd.DataFrame:
    """Fresh/raw nflverse schedules. Refuses the stale processed cache file."""
    if not RAW_SCHEDULES.exists():
        raise FileNotFoundError(f"missing {RAW_SCHEDULES}; run a free nflverse refresh (not the processed cache)")
    s = pd.read_parquet(RAW_SCHEDULES)
    s["home_fran"] = s["home_team"].map(franchise)
    s["away_fran"] = s["away_team"].map(franchise)
    s["neutral"] = s["location"].astype(str).str.lower().eq("neutral")
    s["gameday"] = pd.to_datetime(s["gameday"])
    gt = s["gametime"].fillna("00:00").astype(str)
    s["kick_sort"] = pd.to_datetime(s["gameday"].dt.strftime("%Y-%m-%d") + " " + gt, errors="coerce")
    s["espn"] = s["espn"].astype(str)
    # nflverse `total` = home_score + away_score once final.
    s["total_pts"] = s["home_score"] + s["away_score"]
    return s


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=False, default=str) + "\n")

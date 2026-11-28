"""Shared helpers for the NFL point-spread paper sidecar.

Paper only. Price band is enforced only at the -150 end. No prices are invented.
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
SPREAD_CSV = ROOT / "sidecars" / "extra_markets" / "graded" / "nfl_spread.csv"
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
FORWARD_WEEK = 12          # official paper starts week 12; earlier 2026 is research only
BAR = 100

# nflverse abbreviations that changed with a relocation; keep one franchise key.
FRANCHISE = {"OAK": "LV", "SD": "LAC", "STL": "LA"}


def franchise(abbr: str | None) -> str | None:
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


def sha1_bytes(b: bytes) -> str:
    return hashlib.sha1(b).hexdigest()


def am2p(price) -> float | None:
    """American odds -> implied win probability (with juice)."""
    if price is None or (isinstance(price, float) and math.isnan(price)):
        return None
    a = float(price)
    if a == 0:
        return None
    return -a / (-a + 100.0) if a < 0 else 100.0 / (a + 100.0)


def novig(price_home, price_away) -> tuple[float | None, float | None]:
    """Two-sided no-vig cover probabilities. None if either price is missing."""
    ph, pa = am2p(price_home), am2p(price_away)
    if ph is None or pa is None or ph + pa <= 0:
        return None, None
    s = ph + pa
    return ph / s, pa / s


def in_band(price) -> bool:
    if price is None or (isinstance(price, float) and math.isnan(price)):
        return False
    return float(price) >= BAND_FLOOR


def ats(margin, line) -> str | None:
    """cover / push / loss from (team_score - opp_score) and the team's betting spread."""
    if margin is None or line is None or (isinstance(margin, float) and math.isnan(margin)):
        return None
    if isinstance(line, float) and math.isnan(line):
        return None
    x = float(margin) + float(line)
    if x > 0:
        return "cover"
    if x < 0:
        return "loss"
    return "push"


def units(result, price) -> float | None:
    """Profit on 1 unit at American odds. Push = 0; missing price or result = None."""
    if result == "push":
        return 0.0
    if result is None or price is None or (isinstance(price, float) and math.isnan(price)):
        return None
    if result == "loss":
        return -1.0
    if result != "cover":
        return None
    p = float(price)
    if p < 0:
        return round(100.0 / abs(p), 4)
    return round(p / 100.0, 4)


def summarize_picks(df: pd.DataFrame, price_col="pick_price", result_col="pick_result", label="") -> dict:
    """W-L-P, units, ROI, hit rate vs average break-even at real prices."""
    if df is None or len(df) == 0:
        return {"label": label, "n": 0, "wins": 0, "losses": 0, "pushes": 0,
                "hit_rate": None, "units": None, "roi": None, "avg_breakeven": None,
                "note": "no priced graded sides"}
    d = df[df[price_col].notna() & df[result_col].isin(["cover", "loss", "push"])].copy()
    if not len(d):
        return {"label": label, "n": 0, "wins": 0, "losses": 0, "pushes": 0,
                "hit_rate": None, "units": None, "roi": None, "avg_breakeven": None,
                "note": "no priced graded sides"}
    d["u"] = [units(r, p) for r, p in zip(d[result_col], d[price_col])]
    w = int((d[result_col] == "cover").sum())
    l = int((d[result_col] == "loss").sum())
    p = int((d[result_col] == "push").sum())
    u = float(pd.Series(d["u"]).sum())
    n_dec = w + l
    be_vals = [am2p(x) for x in d[price_col]]
    be_vals = [x for x in be_vals if x is not None]
    return {
        "label": label,
        "n": int(len(d)),
        "wins": w,
        "losses": l,
        "pushes": p,
        "hit_rate": round(w / n_dec, 4) if n_dec else None,
        "units": round(u, 2),
        "roi": round(u / len(d), 4) if len(d) else None,
        "avg_breakeven": round(sum(be_vals) / len(be_vals), 4) if be_vals else None,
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
    # kickoff sort key: gameday + gametime (HH:MM, typically ET). Missing time sorts as 00:00.
    gt = s["gametime"].fillna("00:00").astype(str)
    s["kick_sort"] = pd.to_datetime(s["gameday"].dt.strftime("%Y-%m-%d") + " " + gt, errors="coerce")
    s["espn"] = s["espn"].astype(str)
    return s


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=False) + "\n")

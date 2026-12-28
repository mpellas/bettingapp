"""Read already-saved DraftKings-via-ESPN game-odds snapshots and apply the same
D / C windows as snaplines.py and grade_extra_nfl.py.

D = last capture at or before that capture's reported kickoff minus 3 hours
    that has a parseable spread + prices.
C = last capture in [earliest_reported_kickoff - 30 min, kickoff) that has a spread.

No new feed calls. No Odds API. Missing windows stay missing (no fallback, no invented prices).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd

from common import C_MINUTES, D_HOURS, STALE_HOURS, CAPTURE_LOG, SNAPSHOTS

from zoneinfo import ZoneInfo
PT = ZoneInfo("America/Los_Angeles")


def _amer(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        v = v.strip().replace("−", "-")
        if v in ("", "PK", "even", "EVEN"):
            return None
        try:
            return int(float(v))
        except Exception:
            return None
    try:
        x = float(v)
        return int(x) if x == int(x) else x
    except Exception:
        return None


def _line(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        v = v.strip().replace("−", "-")
        if v in ("", "PK", "pk", "Pick", "PICK"):
            return 0.0
        try:
            return float(v)
        except Exception:
            return None
    try:
        return float(v)
    except Exception:
        return None


def parse_odds(rec: dict):
    """Both sides of the DK game spread from the already-saved _odds_ file. None if missing/empty."""
    day = SNAPSHOTS / pd.Timestamp(rec["captured_at_utc"]).tz_convert(PT).strftime("%Y-%m-%d")
    for f in rec.get("files") or []:
        if "_odds_" not in f.get("file", ""):
            continue
        p = day / f["file"]
        if not p.exists():
            return None
        b = p.read_bytes()
        if f.get("sha256") and hashlib.sha256(b).hexdigest() != f["sha256"]:
            raise ValueError(f'hash mismatch {f["file"]}')
        try:
            d = json.loads(b)
        except Exception:
            return None
        items = d.get("items") or []
        if not items:
            return None
        it = items[0]
        out = {}
        for side in ("away", "home"):
            s = it.get(f"{side}TeamOdds") or {}
            cur = s.get("current") or {}
            line = _line((cur.get("pointSpread") or {}).get("american") or (cur.get("pointSpread") or {}).get("alternateDisplayValue"))
            price = _amer((cur.get("spread") or {}).get("american") or (cur.get("spread") or {}).get("alternateDisplayValue") or s.get("spreadOdds"))
            href = ((s.get("team") or {}).get("$ref")) or ""
            m = re.search(r"/teams/(\d+)", href)
            if line is None:
                return None
            out[side] = {"team_id": m.group(1) if m else None, "line": line, "price": price}
        return out
    return None


def load_capture_recs(season=2026, week=None, season_type=2):
    if not CAPTURE_LOG.exists():
        return []
    recs = [json.loads(l) for l in CAPTURE_LOG.read_text().splitlines() if l.strip()]
    out = []
    for r in recs:
        if r.get("season") != season or r.get("season_type", 2) != season_type:
            continue
        if week is not None and r.get("week") != week:
            continue
        out.append(r)
    return out


def d_and_c_for_event(recs: list[dict]) -> dict | None:
    """Compute D and C for one event from its capture records. Same windows as grade_extra_nfl.py."""
    if not recs:
        return None
    kick = min(pd.Timestamp(r["kickoff_utc"]) for r in recs)
    R = sorted(recs, key=lambda r: r["captured_at_utc"])
    P = [(r, pd.Timestamp(r["captured_at_utc"]), pd.Timestamp(r["kickoff_utc"])) for r in R]
    dcand = [x for x in P if x[1] <= x[2] - pd.Timedelta(hours=D_HOURS)]
    ccand = [x for x in P if kick - pd.Timedelta(minutes=C_MINUTES) <= x[1] < kick]
    Dsp = Csp = None
    dsrc = csrc = None
    for x in dcand:
        s = parse_odds(x[0])
        if s:
            Dsp, dsrc = s, x[0]["captured_at_utc"]
    for x in ccand:
        s = parse_odds(x[0])
        if s:
            Csp, csrc = s, x[0]["captured_at_utc"]
    if not Dsp and not Csp:
        return None
    d_hours = None
    stale = None
    if Dsp and dsrc:
        d_hours = (kick - pd.Timestamp(dsrc)).total_seconds() / 3600.0
        # Official live rule: D must sit in [kickoff-12h, kickoff-3h].
        stale = not (D_HOURS - 1e-9 <= d_hours <= STALE_HOURS + 1e-9)
        # A capture exactly 3h before is valid; one older than 12h is stale.
        # Also treat a D taken *closer* than 3h as invalid for this window (shouldn't happen).
    return {
        "event": str(R[0]["event_id"]),
        "season": R[0].get("season"),
        "week": R[0].get("week"),
        "game": R[0].get("name"),
        "kickoff_utc": kick.isoformat(),
        "D": Dsp,
        "C": Csp,
        "D_captured_utc": dsrc,
        "close_captured_utc": csrc,
        "d_hours_before": d_hours,
        "d_stale": stale,
        "d_locked": pd.Timestamp.now(tz="UTC") >= kick - pd.Timedelta(hours=D_HOURS),
        "kicked_off": pd.Timestamp.now(tz="UTC") >= kick,
    }


def load_week_dc(season=2026, week=None) -> dict:
    """event_id -> D/C dict."""
    recs = load_capture_recs(season, week)
    by = {}
    for r in recs:
        by.setdefault(str(r["event_id"]), []).append(r)
    out = {}
    for ev, R in by.items():
        d = d_and_c_for_event(R)
        if d:
            out[ev] = d
    return out


def d_is_usable(info: dict) -> tuple[bool, str]:
    """Whether a locked, non-stale D with both prices can be used for a pick."""
    if not info or not info.get("D"):
        return False, "no_D"
    if not info.get("d_locked"):
        return False, "D_not_locked"
    if info.get("d_stale"):
        return False, "D_stale"
    D = info["D"]
    for side in ("home", "away"):
        s = D.get(side) or {}
        if s.get("line") is None or s.get("price") is None:
            return False, "missing_price"
    return True, "ok"

"""Read already-saved DraftKings-via-ESPN game-odds snapshots for the game TOTAL
and apply the same D / C windows as spread_model/dlines.py and grade_extra_nfl.py.

D = last capture at or before that capture's reported kickoff minus 3 hours
    that has a parseable total line (prices may still be missing -> missing_price).
C = last capture in [earliest_reported_kickoff - 30 min, kickoff) with a total.

No new feed calls. No Odds API. Missing windows stay missing (no fallback, no invented prices).
"""
from __future__ import annotations

import hashlib
import json
from zoneinfo import ZoneInfo

import pandas as pd

from common import C_MINUTES, CAPTURE_LOG, D_HOURS, SNAPSHOTS, STALE_HOURS

PT = ZoneInfo("America/Los_Angeles")


def _amer(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        v = v.strip().replace("\u2212", "-")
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


def _num(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        v = v.strip().replace("\u2212", "-").lstrip("oOuU")
        try:
            return float(v)
        except Exception:
            return None
    try:
        return float(v)
    except Exception:
        return None


def parse_total(rec: dict):
    """DK game total + over/under prices from the already-saved _odds_ file.

    Prefers the `current` block (same block spread_model reads); falls back to the
    top-level overUnder / overOdds / underOdds that ESPN mirrors from it.
    Returns None if no total line. Prices may be None (never invented).
    """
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
        prov = it.get("provider") or {}
        pname = str(prov.get("name") or "").replace(" ", "").lower()
        if str(prov.get("id") or "") != "100" and pname != "draftkings":
            return None  # only DraftKings (ESPN provider 100; named "DraftKings" or "Draft Kings")
        cur = it.get("current") or {}
        line = _num((cur.get("total") or {}).get("american") or (cur.get("total") or {}).get("alternateDisplayValue"))
        if line is None:
            line = _num(it.get("overUnder"))
        po = _amer((cur.get("over") or {}).get("american") or (cur.get("over") or {}).get("alternateDisplayValue"))
        pu = _amer((cur.get("under") or {}).get("american") or (cur.get("under") or {}).get("alternateDisplayValue"))
        if po is None:
            po = _amer(it.get("overOdds"))
        if pu is None:
            pu = _amer(it.get("underOdds"))
        if line is None:
            return None
        return {"line": float(line), "over": po, "under": pu}
    return None


def load_capture_recs(season=2026, week=None, season_type=2):
    if not CAPTURE_LOG.exists():
        return []
    out = []
    for l in CAPTURE_LOG.read_text().splitlines():
        if not l.strip():
            continue
        r = json.loads(l)
        if r.get("season") != season or r.get("season_type", 2) != season_type:
            continue
        if week is not None and r.get("week") != week:
            continue
        out.append(r)
    return out


def d_and_c_for_event(recs: list[dict], now_utc=None) -> dict | None:
    if not recs:
        return None
    now = pd.Timestamp.now(tz="UTC") if now_utc is None else pd.Timestamp(now_utc)
    kick = min(pd.Timestamp(r["kickoff_utc"]) for r in recs)
    R = sorted(recs, key=lambda r: r["captured_at_utc"])
    P = [(r, pd.Timestamp(r["captured_at_utc"]), pd.Timestamp(r["kickoff_utc"])) for r in R]
    dcand = [x for x in P if x[1] <= x[2] - pd.Timedelta(hours=D_HOURS)]
    ccand = [x for x in P if kick - pd.Timedelta(minutes=C_MINUTES) <= x[1] < kick]
    Dt = Ct = dsrc = csrc = None
    for x in dcand:
        t = parse_total(x[0])
        if t:
            Dt, dsrc = t, x[0]["captured_at_utc"]
    for x in ccand:
        t = parse_total(x[0])
        if t:
            Ct, csrc = t, x[0]["captured_at_utc"]
    if not Dt and not Ct:
        return None
    d_hours = stale = None
    if Dt and dsrc:
        d_hours = (kick - pd.Timestamp(dsrc)).total_seconds() / 3600.0
        stale = not (D_HOURS - 1e-9 <= d_hours <= STALE_HOURS + 1e-9)
    return {
        "event": str(R[0]["event_id"]),
        "season": R[0].get("season"),
        "week": R[0].get("week"),
        "game": R[0].get("name"),
        "kickoff_utc": kick.isoformat(),
        "D": Dt,
        "C": Ct,
        "D_captured_utc": dsrc,
        "close_captured_utc": csrc,
        "d_hours_before": d_hours,
        "d_stale": stale,
        "d_locked": now >= kick - pd.Timedelta(hours=D_HOURS),
        "kicked_off": now >= kick,
    }


def load_week_dc(season=2026, week=None, now_utc=None) -> dict:
    """event_id -> D/C dict for the game total."""
    by = {}
    for r in load_capture_recs(season, week):
        by.setdefault(str(r["event_id"]), []).append(r)
    out = {}
    for ev, R in by.items():
        d = d_and_c_for_event(R, now_utc)
        if d:
            out[ev] = d
    return out


def d_is_usable(info: dict) -> tuple[bool, str]:
    """Locked, non-stale D with a total and both real prices."""
    if not info or not info.get("D"):
        return False, "no_D"
    if not info.get("d_locked"):
        return False, "D_not_locked"
    if info.get("d_stale"):
        return False, "D_stale"
    D = info["D"]
    if D.get("line") is None or D.get("over") is None or D.get("under") is None:
        return False, "missing_price"
    return True, "ok"

#!/usr/bin/env python3
"""Shooter-level loss trends for NHL SOG paper sides.

Read-only on /workspace/nhl-sog. Never writes there, never calls the Odds API
or the NHL API, never runs --rescore, never invents prices or closes.

Rebuild:
  python3 /workspace/yinzer-review/loss_trends_20261129/analyze_loss_trends.py

Inputs (all pre-existing local files):
  (a) official card: nhl-sog/graded/three_records_sides.csv, bucket == card
      (18 sides, through 2026-10-27; no later official card plays found)
  (b) majority 4+ of 7: nhl-sog/majority/graded_sides.csv (authoritative ledger)
  (c) all scored in-band sides: earliest-pass rows from
      nhl-sog/sheets/<date>_D_<hhmm>_picks.xlsx with a listed side, priced at
      captured Fliff (same-line offer on that list) else DK, keeping only
      posted price >= -150, graded from local shots only.

Features are joined from the earliest-pass D / GATE captures and, for team,
from shadow/s2026_live.pkl and majority/shadow_volume.csv. Actuals come from
graded/<YYYYMMDD>.csv and, if missing, s2026_live.pkl. Missing values stay
missing.

Outputs land next to this script. A rebuild writes auto_summary.md and the CSVs;
SUMMARY.md is the curated narrative and is not overwritten.
"""
from __future__ import annotations

import glob
import os
import re
import sys
from collections import defaultdict
from datetime import date
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("NHL_SOG_ROOT", "/workspace/nhl-sog"))
OUT = Path(os.environ.get("LOSS_TRENDS_OUT", str(HERE)))

SHEET_RE = re.compile(r"^(\d{8})_D_(\d{4})_picks\.xlsx$")
D_RE = re.compile(r"^(\d{8})_D_(\d{4})\.csv$")
GATE_RE = re.compile(r"^(\d{8})_D_(\d{4})_GATE\.csv$")

TEAM_ABBR = {
    "Anaheim Ducks": "ANA",
    "Boston Bruins": "BOS",
    "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY",
    "Carolina Hurricanes": "CAR",
    "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL",
    "Columbus Blue Jackets": "CBJ",
    "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET",
    "Edmonton Oilers": "EDM",
    "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK",
    "Minnesota Wild": "MIN",
    "Montreal Canadiens": "MTL",
    "Nashville Predators": "NSH",
    "New Jersey Devils": "NJD",
    "New York Islanders": "NYI",
    "New York Rangers": "NYR",
    "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI",
    "Pittsburgh Penguins": "PIT",
    "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA",
    "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL",
    "Toronto Maple Leafs": "TOR",
    "Utah Mammoth": "UTA",
    "Utah Hockey Club": "UTA",
    "Vancouver Canucks": "VAN",
    "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH",
    "Winnipeg Jets": "WPG",
}
ABBR_OK = set(TEAM_ABBR.values())

# Dimensions reported for every group.
DIMS = [
    "side",
    "position",
    "dfo_line",
    "dfo_pp",
    "slot",
    "toi_bucket",
    "line_bucket",
    "volume_bucket",
    "edge_bucket",
    "agree_bucket",
    "price_bucket",
    "team",
]


def ymd(d) -> str:
    if isinstance(d, date):
        return d.strftime("%Y%m%d")
    return str(int(d)) if not isinstance(d, str) else str(d)


def parse_american(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan
    s = str(v).strip().replace("+", "")
    if s == "" or s.lower() in {"nan", "none", "n/a"}:
        return np.nan
    try:
        return int(float(s))
    except ValueError:
        return np.nan


def am2dec(a) -> float:
    a = float(a)
    return 1 + (a / 100.0 if a > 0 else 100.0 / -a)


def units_from(hit: bool, price) -> float:
    if pd.isna(price):
        return np.nan
    dec = am2dec(price)
    return (dec - 1.0) if hit else -1.0


def in_band(price):
    if pd.isna(price):
        return pd.NA
    return bool(int(price) >= -150)


def wilson(k: int, n: int, z: float = 1.96):
    """95% Wilson score interval for a binomial proportion."""
    if n <= 0:
        return (np.nan, np.nan)
    p = k / n
    z2 = z * z
    den = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / den
    half = z * sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n) / den
    return (center - half, center + half)


def key_of(row) -> tuple:
    gid = row.get("gameId", np.nan)
    if pd.notna(gid):
        game = f"id:{int(gid)}"
    else:
        game = str(row.get("game", "")).strip()
    return (
        str(row["date"]),
        game,
        str(row["player"]).strip(),
        str(row["side"]).strip().upper(),
        float(row["line"]),
    )


def team_to_abbr(val):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return np.nan
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none"}:
        return np.nan
    if s in ABBR_OK:
        return s
    if s in TEAM_ABBR:
        return TEAM_ABBR[s]
    # already an abbreviation variant
    up = s.upper()
    aliases = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "WAS": "WSH",
               "WSHINGTON": "WSH", "UTAH": "UTA"}
    if up in aliases:
        return aliases[up]
    if up in ABBR_OK:
        return up
    return np.nan


def position_from_slot(slot) -> str:
    if slot is None or (isinstance(slot, float) and np.isnan(slot)):
        return "unknown"
    s = str(slot).strip()
    if not s or s.lower() in {"nan", "none", ""}:
        return "unknown"
    if s.startswith("D"):
        return "D"
    if s.startswith("F"):
        return "F"
    return "unknown"


def position_from_box(code) -> str:
    if code is None or (isinstance(code, float) and np.isnan(code)):
        return "unknown"
    s = str(code).strip().upper()
    if s == "D":
        return "D"
    if s in {"C", "L", "R", "W", "F", "LW", "RW"}:
        return "F"
    return "unknown"


def toi_bucket(toi):
    if pd.isna(toi):
        return "unknown"
    x = float(toi)
    if x < 12:
        return "<12 min"
    if x < 15:
        return "12-15 min"
    if x < 18:
        return "15-18 min"
    if x < 21:
        return "18-21 min"
    return "21+ min"


def line_bucket(line):
    if pd.isna(line):
        return "unknown"
    x = float(line)
    if x <= 0.5:
        return "0.5"
    if x <= 1.5:
        return "1.5"
    if x <= 2.5:
        return "2.5"
    return "3.5+"


def volume_bucket(mu):
    """Model projected SOG (mu / model_mu)."""
    if pd.isna(mu):
        return "unknown"
    x = float(mu)
    if x < 1.5:
        return "mu <1.5"
    if x < 2.0:
        return "mu 1.5-2.0"
    if x < 2.5:
        return "mu 2.0-2.5"
    if x < 3.0:
        return "mu 2.5-3.0"
    return "mu 3.0+"


def edge_bucket(pts):
    if pd.isna(pts):
        return "unknown"
    x = float(pts)
    if x < 3:
        return "edge <3 pts"
    if x < 6:
        return "edge 3-6 pts"
    if x < 8:
        return "edge 6-8 pts"
    if x < 12:
        return "edge 8-12 pts"
    return "edge 12+ pts"


def agree_bucket(n):
    if pd.isna(n):
        return "unknown"
    n = int(n)
    if n <= 3:
        return f"agrees {n} of 7"
    if n >= 7:
        return "agrees 7 of 7"
    return f"agrees {n} of 7"


def price_bucket(price):
    if pd.isna(price):
        return "unknown"
    p = int(price)
    if p < -150:
        return "worse than -150"
    if p <= -130:
        return "-150 to -130"
    if p <= -110:
        return "-129 to -110"
    if p <= 100:
        return "-109 to +100"
    if p <= 150:
        return "+101 to +150"
    return "+151 or longer"


def dfo_line_label(ev):
    if ev is None or (isinstance(ev, float) and np.isnan(ev)):
        return "unknown"
    s = str(ev).strip().lower()
    if not s or s in {"nan", "none", ""}:
        return "unknown"
    return s


def dfo_pp_label(pp):
    if pp is None or (isinstance(pp, float) and np.isnan(pp)):
        return "no_pp_or_unknown"
    s = str(pp).strip().lower()
    if not s or s in {"nan", "none", ""}:
        return "no_pp_or_unknown"
    return s


# ---- local file loaders ---------------------------------------------------

def load_fliff(day: str) -> pd.DataFrame:
    files = sorted((ROOT / "fliff_prices").glob(f"{day}_*.csv"))
    if not files:
        return pd.DataFrame()
    F = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    F["line"] = F["line"].astype(float)
    F["side"] = F["side"].astype(str).str.upper()
    F["player_key"] = F["player"].astype(str).str.strip()
    return F


def fliff_for(F: pd.DataFrame, list_id: str, player: str, side: str, line: float):
    empty = (np.nan, "")
    if F is None or F.empty:
        return empty
    side = side.upper()
    player = str(player).strip()
    cand = F[(F.player_key == player) & (F.side == side) & (np.isclose(F.line, float(line)))]
    if cand.empty:
        return empty
    if "list_file" in cand.columns:
        tied = cand[cand.list_file.astype(str).str.replace("_D_", "_", regex=False).str.startswith(list_id)]
        if len(tied):
            cand = tied
    row = cand.iloc[-1]
    status = str(row.get("fliff_status") or "")
    price = parse_american(row.get("fliff_price"))
    offered = status.strip().lower() == "offered" and pd.notna(price)
    if offered:
        fline = row.get("fliff_line")
        if pd.notna(fline) and not np.isclose(float(fline), float(line)):
            return (np.nan, f"offered_different_line_{fline}")
        return (int(price), "offered")
    return (np.nan, status)


def price_side(dk, fliff_price, fliff_status):
    if fliff_status == "offered" and pd.notna(fliff_price):
        return int(fliff_price), "fliff"
    dk = parse_american(dk)
    if pd.notna(dk):
        return int(dk), "dk"
    return np.nan, "none"


def load_local_shots():
    """shots[(nhl_id, gameId)] = actual; finished gameIds; date coverage."""
    shots = {}
    dates = set()
    games = set()
    game_dates = {}
    for f in sorted((ROOT / "graded").glob("20*.csv")):
        if not re.match(r"^20\d{6}\.csv$", f.name):
            continue
        g = pd.read_csv(f)
        if "actual" not in g.columns:
            continue
        dates.add(f.name[:8])
        for _, r in g.iterrows():
            if pd.isna(r.get("nhl_id")) or pd.isna(r.get("gameId")):
                continue
            gid = int(r.gameId)
            nid = int(r.nhl_id)
            games.add(gid)
            game_dates[gid] = f.name[:8]
            if pd.notna(r.actual):
                shots[(nid, gid)] = int(r.actual)
    pkl = ROOT / "shadow" / "s2026_live.pkl"
    box_meta = {}
    if pkl.exists():
        logs = pd.read_pickle(pkl)
        for _, r in logs.iterrows():
            nid = int(r.playerId)
            gid = int(r.gameId)
            k = (nid, gid)
            games.add(gid)
            if k not in shots and pd.notna(r.shots):
                shots[k] = int(r.shots)
            if pd.notna(r.get("gameDate")):
                gd = str(r.gameDate).replace("-", "")[:8]
                dates.add(gd)
                game_dates.setdefault(gid, gd)
            box_meta[k] = {
                "team_box": r.get("teamAbbrev"),
                "position_box": r.get("positionCode"),
                "player_box": r.get("skaterFullName"),
            }
    return shots, dates, games, game_dates, box_meta


def grade_local(sides: pd.DataFrame, shots, dates, games) -> pd.DataFrame:
    """Grade from local actuals only. No live API. Does not invent shots."""
    out = sides.copy()
    actuals, finished, results, units = [], [], [], []
    today = ymd(date.today())
    for _, r in out.iterrows():
        gid = int(r["gameId"]) if pd.notna(r.get("gameId")) else None
        nid = int(r["nhl_id"]) if pd.notna(r.get("nhl_id")) else None
        day = str(int(r["date"])) if not isinstance(r["date"], str) else str(r["date"])
        is_fin = bool(day < today and day in dates and gid is not None and gid in games)
        sog = shots.get((nid, gid)) if (is_fin and nid is not None and gid is not None) else None
        if not is_fin:
            # Date not in local graded/logs, or game not seen: ungraded, not a void.
            actuals.append(np.nan)
            finished.append(False)
            results.append("ungraded")
            units.append(np.nan)
            continue
        finished.append(True)
        if sog is None:
            actuals.append(np.nan)
            results.append("void")
            units.append(np.nan)
            continue
        actuals.append(int(sog))
        line = float(r["line"])
        side = str(r["side"]).upper()
        if sog == line or side not in {"OVER", "UNDER"}:
            results.append("void")
            units.append(np.nan)
            continue
        hit = (sog > line) if side == "OVER" else (sog < line)
        results.append("W" if hit else "L")
        units.append(units_from(hit, r.get("price")))
    out["actual"] = actuals
    out["game_finished"] = finished
    out["result"] = results
    out["units"] = units
    return out


# ---- feature indexes ------------------------------------------------------

FEATURE_COLS = [
    "slot", "toi_r5", "toi_r30", "pptoi_r5", "pptoi_r30", "mu",
    "sog60_r10", "p_model_over", "nv_over", "p_blend_over",
    "ev_over", "ev_under", "team_dfo", "ev_now", "pp_now",
    "role_change", "nhl_id", "gameId", "game",
]


def _read_capture(path: Path) -> pd.DataFrame:
    try:
        df = pd.read_csv(path)
    except Exception:
        return pd.DataFrame()
    if "player" not in df.columns:
        return pd.DataFrame()
    df = df.copy()
    df["player"] = df["player"].astype(str).str.strip()
    if "line" in df.columns:
        df["line"] = pd.to_numeric(df["line"], errors="coerce")
    if "game" in df.columns:
        df["game"] = df["game"].astype(str).str.strip()
    return df


def load_pass_features(day: str, hhmm: str) -> pd.DataFrame:
    """Merge D + GATE for one pass, one row per player-line-game."""
    d_path = ROOT / "picks" / f"{day}_D_{hhmm}.csv"
    g_path = ROOT / "picks" / f"{day}_D_{hhmm}_GATE.csv"
    d = _read_capture(d_path) if d_path.exists() else pd.DataFrame()
    g = _read_capture(g_path) if g_path.exists() else pd.DataFrame()
    if d.empty and g.empty:
        return pd.DataFrame()
    if d.empty:
        out = g
    elif g.empty:
        out = d
    else:
        keys = [c for c in ("player", "line", "game") if c in d.columns and c in g.columns]
        g_extra = [c for c in g.columns if c not in d.columns or c in keys]
        out = d.merge(g[g_extra], on=keys, how="left", suffixes=("", "_g"))
    keep = [c for c in FEATURE_COLS if c in out.columns]
    extra = [c for c in ("player", "line") if c in out.columns]
    cols = list(dict.fromkeys(extra + keep))
    return out[cols].drop_duplicates(subset=[c for c in ("player", "line", "game") if c in out.columns])


def attach_features(sides: pd.DataFrame, cache: dict) -> pd.DataFrame:
    """Join pregame D/GATE features from each row's list_id (earliest pass)."""
    out = sides.copy()
    for col in ["slot", "toi_r5", "toi_r30", "pptoi_r5", "mu", "sog60_r10",
                "p_model_over", "nv_over", "p_blend_over", "team_dfo",
                "ev_now", "pp_now", "role_change", "model_mu_sheet",
                "p_model_sheet", "p_novig_sheet", "sheet_status"]:
        if col not in out.columns:
            out[col] = np.nan

    rows_feat = []
    for _, r in out.iterrows():
        lid = str(r.get("list_id") or "")
        feat = {}
        if "_" in lid:
            day, hhmm = lid.split("_", 1)
            if len(day) == 8 and len(hhmm) >= 4:
                key = (day, hhmm[:4])
                if key not in cache:
                    cache[key] = load_pass_features(day, hhmm[:4])
                feat_df = cache[key]
                if feat_df is not None and not feat_df.empty:
                    cand = feat_df[feat_df.player == str(r.player).strip()]
                    if "line" in cand.columns and pd.notna(r.get("line")):
                        close = cand[np.isclose(cand.line.astype(float), float(r.line))]
                        if len(close):
                            cand = close
                    if "game" in cand.columns and pd.notna(r.get("game")) and str(r.game).strip() not in {"", "nan"}:
                        gmatch = cand[cand.game == str(r.game).strip()]
                        if len(gmatch):
                            cand = gmatch
                    if "gameId" in cand.columns and pd.notna(r.get("gameId")):
                        gmatch = cand[cand.gameId == r.gameId]
                        if len(gmatch):
                            cand = gmatch
                    if len(cand):
                        row = cand.iloc[0]
                        for c in FEATURE_COLS:
                            if c in row.index and pd.notna(row[c]):
                                feat[c] = row[c]
        rows_feat.append(feat)

    feat_df = pd.DataFrame(rows_feat, index=out.index)
    for c in feat_df.columns:
        # Do not overwrite already-present identifiers unless missing
        if c in ("nhl_id", "gameId", "game"):
            missing = out[c].isna() if c in out.columns else pd.Series(True, index=out.index)
            if c not in out.columns:
                out[c] = feat_df[c]
            else:
                out.loc[missing, c] = feat_df.loc[missing, c]
        else:
            out[c] = feat_df[c] if c not in out.columns else out[c].where(out[c].notna(), feat_df[c])
    return out


def derive_fields(df: pd.DataFrame, box_meta: dict, team_fallback: dict) -> pd.DataFrame:
    out = df.copy()

    # Team: GATE team_dfo, then box log, then provided fallback (player, gameId).
    teams = []
    positions = []
    for _, r in out.iterrows():
        t = team_to_abbr(r.get("team_dfo"))
        nid = int(r["nhl_id"]) if pd.notna(r.get("nhl_id")) else None
        gid = int(r["gameId"]) if pd.notna(r.get("gameId")) else None
        meta = box_meta.get((nid, gid), {}) if nid and gid else {}
        if pd.isna(t):
            t = team_to_abbr(meta.get("team_box"))
        if pd.isna(t) and nid and gid:
            t = team_to_abbr(team_fallback.get((nid, gid)))
        if pd.isna(t):
            t = team_to_abbr(team_fallback.get((str(r.get("player", "")).strip(), gid)))
        teams.append(t if pd.notna(t) else "unknown")

        pos = position_from_slot(r.get("slot"))
        if pos == "unknown":
            pos = position_from_box(meta.get("position_box"))
        positions.append(pos)
    out["team"] = teams
    out["position"] = positions
    out["dfo_line"] = out.get("ev_now", pd.Series(np.nan, index=out.index)).map(dfo_line_label)
    out["dfo_pp"] = out.get("pp_now", pd.Series(np.nan, index=out.index)).map(dfo_pp_label)
    out["slot"] = out.get("slot", pd.Series(np.nan, index=out.index)).fillna("unknown").replace({"": "unknown", "nan": "unknown"})
    out["toi_bucket"] = out.get("toi_r5", pd.Series(np.nan, index=out.index)).map(toi_bucket)
    out["line_bucket"] = out["line"].map(line_bucket)

    mu = out["mu"] if "mu" in out.columns else pd.Series(np.nan, index=out.index)
    if "model_mu" in out.columns:
        mu = mu.fillna(out["model_mu"])
    if "model_mu_sheet" in out.columns:
        mu = mu.fillna(out["model_mu_sheet"])
    out["mu_used"] = mu
    out["volume_bucket"] = mu.map(volume_bucket)

    # Model edge in probability points for the taken side.
    edge = []
    for _, r in out.iterrows():
        pts = np.nan
        side = str(r.get("side", "")).upper()
        p_m = r.get("p_model_sheet") if pd.notna(r.get("p_model_sheet")) else r.get("p_model_over")
        p_n = r.get("p_novig_sheet") if pd.notna(r.get("p_novig_sheet")) else r.get("nv_over")
        if pd.notna(p_m) and pd.notna(p_n):
            p_m, p_n = float(p_m), float(p_n)
            if side == "OVER":
                pts = (p_m - p_n) * 100.0
            elif side == "UNDER":
                pts = ((1.0 - p_m) - (1.0 - p_n)) * 100.0
        edge.append(pts)
    out["edge_pts"] = edge
    out["edge_bucket"] = out["edge_pts"].map(edge_bucket)
    out["agree_bucket"] = out["agrees_n"].map(agree_bucket) if "agrees_n" in out.columns else "unknown"
    out["price_bucket"] = out["price"].map(price_bucket)
    out["player_team"] = out.apply(
        lambda r: f"{r.player} ({r.team})" if str(r.team) not in {"unknown", "nan"} else f"{r.player} (team unknown)",
        axis=1,
    )
    return out


def load_team_fallback():
    """(nhl_id, gameId) or (player, gameId) -> team abbr from shadow volume + pkl is handled separately."""
    fb = {}
    p = ROOT / "majority" / "shadow_volume.csv"
    if p.exists():
        sv = pd.read_csv(p, usecols=lambda c: c in {"nhl_id", "gameId", "player", "team"})
        for _, r in sv.iterrows():
            t = team_to_abbr(r.get("team"))
            if pd.isna(t):
                continue
            if pd.notna(r.get("nhl_id")) and pd.notna(r.get("gameId")):
                fb[(int(r.nhl_id), int(r.gameId))] = t
            if pd.notna(r.get("player")) and pd.notna(r.get("gameId")):
                fb[(str(r.player).strip(), int(r.gameId))] = t
    return fb


# ---- official card --------------------------------------------------------

def load_official_card() -> pd.DataFrame:
    path = ROOT / "graded" / "three_records_sides.csv"
    df = pd.read_csv(path)
    card = df[df.bucket == "card"].copy()
    card["date"] = card["date"].apply(ymd)
    card["list_id"] = card["list"]
    card["dk_price"] = card["dk"].map(parse_american)
    # Attach Fliff if a same-list offer exists; units at captured price
    # (Fliff if offered, else DK) as requested. Official three_records
    # ledger units (u_dk) are also kept.
    prices, srcs, fprices, fstatus = [], [], [], []
    by_day = {}
    for _, r in card.iterrows():
        day = r["date"]
        if day not in by_day:
            by_day[day] = load_fliff(day)
        fp, fs = fliff_for(by_day[day], r["list_id"], r["player"], r["side"], r["line"])
        price, src = price_side(r["dk_price"], fp, fs)
        prices.append(price)
        srcs.append(src)
        fprices.append(fp)
        fstatus.append(fs)
    card["fliff_price"] = fprices
    card["fliff_status"] = fstatus
    card["price"] = prices
    card["price_source"] = srcs
    card["in_band"] = [in_band(p) for p in prices]
    # Result from the official ledger (already graded). Recompute units at captured price.
    card["result"] = card["hit"].map(lambda h: "W" if h == 1 else ("L" if h == 0 else "void"))
    card["game_finished"] = card["actual"].notna()
    cap_units = []
    for _, r in card.iterrows():
        if r["result"] not in {"W", "L"} or pd.isna(r["price"]):
            cap_units.append(np.nan)
        else:
            cap_units.append(units_from(r["result"] == "W", r["price"]))
    card["units"] = cap_units
    card["units_dk_ledger"] = card["u_dk"]
    # agrees_n not stored on the three_records ledger; filled from the sheet later.
    if "agrees_n" not in card.columns:
        card["agrees_n"] = np.nan
    return card


def attach_sheet_fields(sides: pd.DataFrame) -> pd.DataFrame:
    """Pull agrees_n, model p, status from the matching sheet when present."""
    out = sides.copy()
    for col in ("agrees_n", "model_mu_sheet", "p_model_sheet", "p_novig_sheet", "sheet_status", "game"):
        if col not in out.columns:
            if col in {"sheet_status", "game"}:
                out[col] = pd.Series([pd.NA] * len(out), index=out.index, dtype="object")
            else:
                out[col] = np.nan
        elif col == "sheet_status":
            out[col] = out[col].astype("object")
    cache = {}
    for idx, r in out.iterrows():
        lid = str(r.get("list_id") or "")
        if "_" not in lid:
            continue
        day, hhmm = lid.split("_", 1)
        sheet = ROOT / "sheets" / f"{day}_D_{hhmm[:4]}_picks.xlsx"
        if not sheet.exists():
            continue
        if str(sheet) not in cache:
            try:
                cache[str(sheet)] = pd.read_excel(sheet)
            except Exception:
                cache[str(sheet)] = pd.DataFrame()
        sdf = cache[str(sheet)]
        if sdf.empty or "player" not in sdf.columns:
            continue
        cand = sdf[sdf.player.astype(str).str.strip() == str(r.player).strip()]
        if "side" in cand.columns:
            cand = cand[cand.side.astype(str).str.upper() == str(r.side).upper()]
        if "line" in cand.columns and pd.notna(r.get("line")):
            cand = cand[np.isclose(cand.line.astype(float), float(r.line))]
        if cand.empty:
            continue
        row = cand.iloc[0]
        if "agrees_n" in row.index and pd.notna(row["agrees_n"]):
            out.at[idx, "agrees_n"] = int(row["agrees_n"])
        if "model_mu" in row.index:
            out.at[idx, "model_mu_sheet"] = row["model_mu"]
        if "p_model" in row.index:
            out.at[idx, "p_model_sheet"] = row["p_model"]
        if "p_novig" in row.index:
            out.at[idx, "p_novig_sheet"] = row["p_novig"]
        if "status" in row.index:
            out.at[idx, "sheet_status"] = row["status"]
        if (pd.isna(out.at[idx, "game"]) if "game" in out.columns else True) and "game" in row.index:
            out.at[idx, "game"] = row["game"]
    return out


# ---- in-band universe from sheets -----------------------------------------

def collect_all_sheet_sides():
    """Earliest-pass sheet sides (any agrees_n) with captured prices. No API."""
    sheets = sorted((ROOT / "sheets").glob("2026????_D_????_picks.xlsx"))
    chunks = []
    skipped_sheets = []
    for path in sheets:
        m = SHEET_RE.match(path.name)
        if not m:
            continue
        day, hhmm = m.group(1), m.group(2)
        try:
            df = pd.read_excel(path)
        except Exception as e:
            skipped_sheets.append(f"{path.name}: {e}")
            continue
        if "side" not in df.columns or "player" not in df.columns or "line" not in df.columns:
            skipped_sheets.append(f"{path.name}: missing side/player/line")
            continue
        df = df.copy()
        df["date"] = day
        df["list_id"] = f"{day}_{hhmm}"
        df["side"] = df["side"].astype(str).str.upper()
        df = df[df.side.isin(["OVER", "UNDER"])]
        df["line"] = pd.to_numeric(df["line"], errors="coerce")
        df = df[df.line.notna()]
        df["player"] = df["player"].astype(str).str.strip()
        if "game" in df.columns:
            df["game"] = df["game"].astype(str).str.strip()
        if "agrees_n" in df.columns:
            df["agrees_n"] = pd.to_numeric(df["agrees_n"], errors="coerce")
        else:
            df["agrees_n"] = np.nan
        F = load_fliff(day)
        # nhl_id / gameId from the same-day D index (union, then this pass).
        d_pass = ROOT / "picks" / f"{day}_D_{hhmm}.csv"
        d_index = _read_capture(d_pass) if d_pass.exists() else pd.DataFrame()
        rows = []
        for _, r in df.iterrows():
            fprice, fstatus = fliff_for(F, r["list_id"], r["player"], r["side"], r["line"])
            dk = r.get("dk_price")
            price, src = price_side(dk, fprice, fstatus)
            nid = np.nan
            gid = np.nan
            game = str(r.get("game", "")).strip()
            if d_index is not None and not d_index.empty:
                cand = d_index[d_index.player == r["player"]]
                if "line" in cand.columns:
                    cl = cand[np.isclose(cand.line.astype(float), float(r.line))]
                    if len(cl):
                        cand = cl
                if "game" in cand.columns and game and game != "nan":
                    gm = cand[cand.game == game]
                    if len(gm):
                        cand = gm
                if len(cand):
                    rr = cand.iloc[0]
                    if "nhl_id" in rr.index and pd.notna(rr["nhl_id"]):
                        nid = int(rr["nhl_id"])
                    if "gameId" in rr.index and pd.notna(rr["gameId"]):
                        gid = int(rr["gameId"])
                    if (not game or game == "nan") and "game" in rr.index:
                        game = str(rr["game"]).strip()
            rows.append({
                "date": day,
                "list_id": r["list_id"],
                "appeared_on": r["list_id"],
                "game": game,
                "gameId": gid,
                "nhl_id": nid,
                "player": r["player"],
                "side": r["side"],
                "line": float(r["line"]),
                "agrees_n": r["agrees_n"] if pd.notna(r["agrees_n"]) else np.nan,
                "dk_price": parse_american(dk),
                "fliff_price": fprice if pd.notna(fprice) else np.nan,
                "fliff_status": fstatus,
                "price": price if pd.notna(price) else np.nan,
                "price_source": src,
                "in_band": in_band(price),
                "model_mu_sheet": r.get("model_mu"),
                "p_model_sheet": r.get("p_model"),
                "p_novig_sheet": r.get("p_novig"),
                "sheet_status": r.get("status"),
            })
        if rows:
            chunks.append(pd.DataFrame(rows))
    if not chunks:
        return pd.DataFrame(), skipped_sheets
    all_sides = pd.concat(chunks, ignore_index=True)
    all_sides = all_sides.sort_values(["date", "list_id"]).reset_index(drop=True)
    keys = all_sides.apply(key_of, axis=1)
    all_sides["_k"] = keys
    appeared = all_sides.groupby("_k", sort=False)["list_id"].agg(lambda s: ",".join(dict.fromkeys(s)))
    first = all_sides.drop_duplicates("_k", keep="first").copy()
    first["appeared_on"] = first["_k"].map(appeared)
    first = first.drop(columns=["_k"])
    return first, skipped_sheets



def load_day_d_index(day: str) -> pd.DataFrame:
    """Union of that day's D CSVs (not GATE/recent/verify), for nhl_id / gameId."""
    files = []
    for f in (ROOT / "picks").glob(f"{day}_D*.csv"):
        base = f.name
        if "GATE" in base or "recent" in base or "verify" in base:
            continue
        files.append(f)
    if not files:
        return pd.DataFrame()
    frames = []
    for f in files:
        df = _read_capture(f)
        if df.empty:
            continue
        keep = [c for c in ("player", "nhl_id", "gameId", "game", "line") if c in df.columns]
        frames.append(df[keep])
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    if "line" in out.columns:
        out["line"] = pd.to_numeric(out["line"], errors="coerce")
    subset = [c for c in ("player", "line", "game") if c in out.columns]
    return out.drop_duplicates(subset)


def fill_missing_ids(sides: pd.DataFrame) -> pd.DataFrame:
    """Fill nhl_id / gameId from the day's D union when the exact-pass D file was missing."""
    out = sides.copy()
    need = out["nhl_id"].isna() | out["gameId"].isna()
    if not need.any():
        return out
    cache = {}
    for idx in out.index[need]:
        r = out.loc[idx]
        day = str(int(r["date"])) if not isinstance(r["date"], str) else str(r["date"])
        if day not in cache:
            cache[day] = load_day_d_index(day)
        idxn = cache[day]
        if idxn is None or idxn.empty:
            continue
        cand = idxn[idxn.player == str(r.player).strip()] if "player" in idxn.columns else idxn.iloc[0:0]
        if "line" in cand.columns and pd.notna(r.get("line")):
            cl = cand[np.isclose(cand.line.astype(float), float(r.line))]
            if len(cl):
                cand = cl
        if "game" in cand.columns and pd.notna(r.get("game")) and str(r.game).strip() not in {"", "nan"}:
            gm = cand[cand.game == str(r.game).strip()]
            if len(gm):
                cand = gm
        if cand.empty:
            continue
        row = cand.iloc[0]
        if pd.isna(out.at[idx, "nhl_id"]) and "nhl_id" in row.index and pd.notna(row["nhl_id"]):
            out.at[idx, "nhl_id"] = int(row["nhl_id"])
        if pd.isna(out.at[idx, "gameId"]) and "gameId" in row.index and pd.notna(row["gameId"]):
            out.at[idx, "gameId"] = int(row["gameId"])
        if (pd.isna(out.at[idx, "game"]) or str(out.at[idx, "game"]) in {"", "nan"}) and "game" in row.index:
            out.at[idx, "game"] = row["game"]
    return out


LISTED_STATUS = {"Fliff check", "DK bet"}


def choose_model_side(df: pd.DataFrame) -> pd.DataFrame:
    """One side per player-game-line.

    Sheets list both OVER and UNDER for each line. Betting both (when both
    prices are in band) only pays the juice and is not a model test.
    Prefer a listed Fliff-check / DK-bet row; otherwise the side with the
    larger model-minus-no-vig edge, then agrees_n, then mu vs line.
    """
    if df.empty:
        return df.copy()
    out = df.copy()

    def line_key(r):
        gid = r.get("gameId", np.nan)
        game = f"id:{int(gid)}" if pd.notna(gid) else str(r.get("game", "")).strip()
        return (str(r["date"]), game, str(r["player"]).strip(), float(r["line"]))

    out["_lk"] = out.apply(line_key, axis=1)
    def edge_row(r):
        pm, pn = r.get("p_model_sheet"), r.get("p_novig_sheet")
        if pd.notna(pm) and pd.notna(pn):
            return float(pm) - float(pn)
        return np.nan
    out["_edge"] = out.apply(edge_row, axis=1)
    out["_listed"] = out.get("sheet_status", pd.Series("", index=out.index)).isin(LISTED_STATUS).astype(int)
    mu = out["model_mu_sheet"] if "model_mu_sheet" in out.columns else pd.Series(np.nan, index=out.index)
    # +1 if the side agrees with mu vs line (OVER when mu>line, UNDER when mu<line)
    def mu_agree(r):
        if pd.isna(r.get("model_mu_sheet")) or pd.isna(r.get("line")):
            return 0
        over_lean = float(r.model_mu_sheet) > float(r.line)
        return 1 if ((str(r.side).upper() == "OVER") == over_lean) else 0
    out["_mu_agree"] = out.apply(mu_agree, axis=1)
    out["_ag"] = pd.to_numeric(out.get("agrees_n"), errors="coerce")
    out = out.sort_values(
        ["_listed", "_edge", "_ag", "_mu_agree"],
        ascending=[False, False, False, False],
        na_position="last",
    )
    first = out.drop_duplicates("_lk", keep="first").copy()
    first["side_pick_reason"] = np.where(first["_listed"] == 1, "listed_status", "model_edge_or_agree")
    return first.drop(columns=["_lk", "_edge", "_listed", "_mu_agree", "_ag"])


# ---- summaries ------------------------------------------------------------


def wl_frame(df: pd.DataFrame) -> pd.DataFrame:
    return df[df.result.isin(["W", "L"])].copy()


def group_summary(df: pd.DataFrame, group: str) -> dict:
    g = wl_frame(df)
    w = int((g.result == "W").sum())
    l = int((g.result == "L").sum())
    n = w + l
    units = float(g["units"].sum()) if n and g["units"].notna().any() else np.nan
    wp = w / n if n else np.nan
    lo, hi = wilson(w, n)
    voids = int((df.result == "void").sum()) if "result" in df.columns else 0
    ungraded = int((df.result == "ungraded").sum()) if "result" in df.columns else 0
    return {
        "group": group,
        "n_rows": int(len(df)),
        "n": n,
        "W": w,
        "L": l,
        "voids": voids,
        "ungraded": ungraded,
        "win_pct": wp,
        "wilson_lo": lo,
        "wilson_hi": hi,
        "units": units,
        "roi": (units / n) if n and pd.notna(units) else np.nan,
        "too_small": n < 20,
    }


def bucket_table(df: pd.DataFrame, group: str, baseline: dict) -> pd.DataFrame:
    g = wl_frame(df)
    rows = []
    for dim in DIMS:
        if dim not in g.columns:
            continue
        for val, part in g.groupby(dim, dropna=False):
            w = int((part.result == "W").sum())
            l = int((part.result == "L").sum())
            n = w + l
            units = float(part["units"].sum()) if n and part["units"].notna().any() else np.nan
            wp = w / n if n else np.nan
            lo, hi = wilson(w, n)
            val_s = "unknown" if (pd.isna(val) if not isinstance(val, str) else val == "") else str(val)
            roi = (units / n) if n and pd.notna(units) else np.nan
            base_wp = baseline.get("win_pct", np.nan)
            base_roi = baseline.get("roi", np.nan)
            rows.append({
                "group": group,
                "dimension": dim,
                "bucket": val_s,
                "n": n,
                "W": w,
                "L": l,
                "win_pct": wp,
                "wilson_lo": lo,
                "wilson_hi": hi,
                "units": units,
                "roi": roi,
                "baseline_n": baseline.get("n"),
                "baseline_win_pct": base_wp,
                "baseline_units": baseline.get("units"),
                "baseline_roi": base_roi,
                "win_pct_minus_baseline": (wp - base_wp) if n and pd.notna(wp) and pd.notna(base_wp) else np.nan,
                "roi_minus_baseline": (roi - base_roi) if n and pd.notna(roi) and pd.notna(base_roi) else np.nan,
                "too_small": n < 20,
                "wilson_ub_below_baseline": bool(n >= 20 and pd.notna(hi) and pd.notna(base_wp) and hi < base_wp),
            })
    return pd.DataFrame(rows)


def pick_highlights(buckets: pd.DataFrame, max_n: int = 5) -> pd.DataFrame:
    """Buckets genuinely worse than the group baseline.

    Require n >= 20. Prefer cases where the Wilson upper bound on win% is
    below the group baseline (not explainable as luck at 95%). Among those,
    or if none, among n>=20 buckets whose ROI is at least 0.10 u/bet worse
    than the group, take the worst ROI, at most one bucket per dimension,
    skipping 'unknown' buckets.
    """
    if buckets is None or buckets.empty:
        return pd.DataFrame()
    df = buckets.copy()
    df = df[~df.bucket.isin(["unknown", "no_pp_or_unknown"])]
    df = df[df.n >= 20]
    if df.empty:
        return df
    # Do not flag price buckets on win% alone (favorites/dogs have different
    # break-evens). ROI can still flag them.
    hard = df[df.wilson_ub_below_baseline].copy()
    # For price dimension, require ROI worse, not just win%.
    if not hard.empty:
        price_ok = ~hard.dimension.eq("price_bucket") | (hard.roi_minus_baseline <= -0.05)
        hard = hard[price_ok]
    roi_hard = df[df.roi_minus_baseline <= -0.10].copy()
    picked = hard if not hard.empty else roi_hard
    if picked.empty:
        return picked
    picked = picked.sort_values(["roi_minus_baseline", "win_pct_minus_baseline", "n"])
    # At most one per dimension, up to max_n
    out = []
    seen = set()
    for _, r in picked.iterrows():
        if r.dimension in seen:
            continue
        seen.add(r.dimension)
        out.append(r)
        if len(out) >= max_n:
            break
    return pd.DataFrame(out)


def repeat_losers(df: pd.DataFrame, group: str) -> pd.DataFrame:
    g = wl_frame(df)
    if g.empty:
        return pd.DataFrame()
    rows = []
    for (player, team), part in g.groupby(["player", "team"]):
        w = int((part.result == "W").sum())
        l = int((part.result == "L").sum())
        if l < 2:
            continue
        units = float(part["units"].sum())
        games = "; ".join(
            f"{r.side} {r.line} vs {r.game} ({r.date}, {r.result})"
            for _, r in part.sort_values("date").iterrows()
        )
        rows.append({
            "group": group,
            "player": player,
            "team": team,
            "player_team": f"{player} ({team})",
            "n": w + l,
            "W": w,
            "L": l,
            "units": units,
            "sides": games,
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(["L", "units", "player"], ascending=[False, True, True])


def pct(x):
    return "n/a" if pd.isna(x) else f"{100.0 * x:.1f}%"


def ufmt(x):
    return "n/a" if pd.isna(x) else f"{x:+.2f}u"


def wp_ci(s):
    if s["too_small"]:
        return f"{pct(s['win_pct'])} (n={s['n']}<20, too small to tell from luck)"
    return f"{pct(s['win_pct'])} (Wilson 95% {pct(s['wilson_lo'])}–{pct(s['wilson_hi'])})"


def write_summary(path: Path, summaries, buckets, highlights, losers, gaps, official_losses):
    L = []
    L.append("# Shooter-level loss trends (NHL SOG paper sides)")
    L.append("")
    L.append("Paper only. Built 2026-11-29 PT from local nhl-sog ledgers. No live API calls,")
    L.append("no invented prices or closes, no edits to live or frozen files.")
    L.append("")
    L.append("## Groups and baselines")
    L.append("")
    for s in summaries:
        L.append(
            f"- **{s['label']}**: {s['W']}-{s['L']} ({s['n']} graded) , {ufmt(s['units'])} "
            f"at captured price (ROI {pct(s['roi'])}), win% {wp_ci(s)}. "
            f"Rows {s['n_rows']}, voids {s['voids']}, ungraded {s['ungraded']}."
        )
    L.append("")
    L.append("## What stands out (vs each group's own baseline)")
    L.append("")
    if highlights is None or highlights.empty:
        L.append("No shooter-level bucket with n ≥ 20 had a Wilson 95% upper bound below its group")
        L.append("baseline win rate, and none lost an extra 0.10 u/bet or more with n ≥ 20.")
        L.append("At this sample, losses do not concentrate in a reliable shooter-level slice.")
    else:
        for group, part in highlights.groupby("group", sort=False):
            L.append(f"### {group}")
            L.append("")
            for _, r in part.iterrows():
                note = []
                if r.wilson_ub_below_baseline:
                    note.append("Wilson 95% upper bound is below the group baseline win%")
                if pd.notna(r.roi_minus_baseline) and r.roi_minus_baseline <= -0.10:
                    note.append(f"ROI {r.roi_minus_baseline:+.2f} u/bet vs group")
                why = "; ".join(note) if note else "weaker than baseline"
                L.append(
                    f"- **{r.dimension} = {r.bucket}**: {int(r.W)}-{int(r.L)} (n={int(r.n)}), "
                    f"win% {pct(r.win_pct)} (Wilson {pct(r.wilson_lo)}–{pct(r.wilson_hi)}), "
                    f"{ufmt(r.units)} (ROI {pct(r.roi)}). Group baseline {pct(r.baseline_win_pct)}, "
                    f"{ufmt(r.baseline_units)}. {why}."
                )
            L.append("")
    L.append("## Official-card losses (all of them; n is small)")
    L.append("")
    if official_losses is None or official_losses.empty:
        L.append("None.")
    else:
        for _, r in official_losses.iterrows():
            L.append(
                f"- {r.player_team}: {r.side} {r.line} SOG, {r.game}, list {r.list_id}, "
                f"actual {r.actual} shots, captured price {r.price} ({r.price_source}), {ufmt(r.units)}."
            )
    L.append("")
    L.append("## Repeat losers (2 or more losses in that group)")
    L.append("")
    if losers is None or losers.empty:
        L.append("None with 2+ losses, or the group is too small.")
    else:
        for group, part in losers.groupby("group", sort=False):
            L.append(f"### {group}")
            L.append("")
            notable = part[(part.L >= 4) | ((part.W == 0) & (part.L >= 3))].copy()
            if notable.empty:
                notable = part.head(8)
            for _, r in notable.head(12).iterrows():
                L.append(
                    f"- {r.player_team}: {int(r.W)}-{int(r.L)} in {int(r.n)} graded sides, "
                    f"{ufmt(r.units)}. {r.sides}"
                )
            extra = len(part) - min(len(notable), 12)
            L.append(f"- Full list ({len(part)} players with 2+ losses) is in repeat_losers.csv"
                     + (f"; {extra} not shown here." if extra > 0 else "."))
            L.append("")
    L.append("## Data gaps")
    L.append("")
    for g in gaps:
        L.append(f"- {g}")
    L.append("")
    L.append("## Definitions and caveats")
    L.append("")
    L.append("- Official card = `graded/three_records_sides.csv` bucket `card` (FINAL CALL marker or explicit card/hold row, not list-level NO BETS). Confirmed no official card sides after 2026-10-27.")
    L.append("- Majority = `majority/graded_sides.csv` as already graded (agrees_n ≥ 4 of 7, first posted from 2026-11-05). Units are the ledger's captured-price units (Fliff if offered at the line, else DK).")
    L.append("- All in-band = one side per unique earliest-pass player-game-line from the sheets, kept when that side's captured price is no worse than -150 (Fliff offer on that list if the line matches, else DK). Sheets list both market sides; the chosen side is a Fliff-check/DK-bet row when one exists, otherwise the side with the larger model-minus-no-vig edge. Graded from local `graded/*.csv` and `shadow/s2026_live.pkl` only; rows still missing a game id stay ungraded.")
    L.append("- Units are flat 1u at that captured price. Shop-at and later re-pulls are never used. Win% is not comparable across price buckets because juice differs; ROI is.")
    L.append("- Buckets with n < 20 are reported but marked too small to separate from luck. Even n ≥ 20 slices are observational and can share the same games (Tester2 owns game-level).")
    L.append("- Position is the pregame D-capture `slot` (F vs D). Daily Faceoff line/PP are `ev_now` / `pp_now` from the same-pass GATE file. TOI is pregame `toi_r5`. Volume is model mu. Edge is model minus no-vig, in probability points, on the taken side.")
    L.append("- Every player mention includes their team abbreviation when a local source has it.")
    L.append("")
    path.write_text("\n".join(L) + "\n")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    os.chdir(ROOT)  # relative globs inside helpers use ROOT paths explicitly

    print("Loading local shots and team fallbacks…")
    shots, dates, games, game_dates, box_meta = load_local_shots()
    team_fb = load_team_fallback()
    feat_cache = {}

    # ---- (a) official card
    print("Official card…")
    official = load_official_card()
    official = attach_sheet_fields(official)
    official = attach_features(official, feat_cache)
    official = derive_fields(official, box_meta, team_fb)
    official["group"] = "official_card"

    # ---- (b) majority ledger
    print("Majority ledger…")
    maj = pd.read_csv(ROOT / "majority" / "graded_sides.csv")
    maj["date"] = maj["date"].apply(ymd)
    maj["side"] = maj["side"].astype(str).str.upper()
    maj = attach_sheet_fields(maj)
    maj = attach_features(maj, feat_cache)
    maj = derive_fields(maj, box_meta, team_fb)
    maj["group"] = "majority_4plus"

    # ---- (c) all in-band from sheets
    print("Collecting all sheet sides (in-band filter after)…")
    all_sides, skipped_sheets = collect_all_sheet_sides()
    print(f"  collected {len(all_sides)} unique earliest-pass sheet rows (both market sides); skipped sheets {len(skipped_sheets)}")
    all_sides = fill_missing_ids(all_sides)
    all_sides = attach_features(all_sides, feat_cache)
    all_sides = fill_missing_ids(all_sides)
    chosen = choose_model_side(all_sides)
    print(f"  chose one side per player-line: {len(chosen)} (listed {int((chosen.side_pick_reason=='listed_status').sum())})")
    chosen = grade_local(chosen, shots, dates, games)
    inband = chosen[chosen.in_band == True].copy()  # noqa: E712
    inband = derive_fields(inband, box_meta, team_fb)
    inband["group"] = "inband_all"
    # keep both-sides file for audit; analysis uses chosen/in-band only
    all_sides = chosen

    # Save side-level files
    keep_cols = [
        "group", "date", "list_id", "appeared_on", "game", "gameId", "nhl_id",
        "player", "team", "player_team", "side", "line", "agrees_n",
        "dk_price", "fliff_price", "fliff_status", "price", "price_source",
        "in_band", "actual", "game_finished", "result", "units",
        "slot", "position", "ev_now", "pp_now", "dfo_line", "dfo_pp",
        "toi_r5", "toi_bucket", "line_bucket", "mu_used", "volume_bucket",
        "edge_pts", "edge_bucket", "agree_bucket", "price_bucket",
        "sheet_status", "side_pick_reason", "role_change",
    ]
    if "units_dk_ledger" in official.columns:
        official_out_cols = keep_cols + ["units_dk_ledger"]
    else:
        official_out_cols = keep_cols

    def emit(df, name, cols=keep_cols):
        cols = [c for c in cols if c in df.columns]
        p = OUT / name
        df[cols].sort_values(["date", "player", "side"]).to_csv(p, index=False)
        print(f"  wrote {p} ({len(df)} rows)")
        return p

    emit(official, "sides_official_card.csv", official_out_cols)
    emit(maj, "sides_majority.csv")
    emit(inband, "sides_inband.csv")
    emit(all_sides.assign(group="sheet_all") if "group" not in all_sides.columns else all_sides, "sides_all_sheets_unfiltered.csv",
         [c for c in keep_cols + ["group"] if True])

    # Summaries / buckets
    labels = {
        "official_card": "Official card / FINAL CALL",
        "majority_4plus": "Majority-of-tests list (4+ of 7)",
        "inband_all": "All scored in-band sides (price no worse than -150)",
    }
    summaries = []
    bucket_frames = []
    highlight_frames = []
    loser_frames = []
    for df, key in (
        (official, "official_card"),
        (maj, "majority_4plus"),
        (inband, "inband_all"),
    ):
        s = group_summary(df, key)
        s["label"] = labels[key]
        summaries.append(s)
        bt = bucket_table(df, key, s)
        bucket_frames.append(bt)
        hl = pick_highlights(bt)
        if hl is not None and not hl.empty:
            hl = hl.copy()
            hl["label"] = labels[key]
            highlight_frames.append(hl)
        rl = repeat_losers(df, key)
        if rl is not None and not rl.empty:
            loser_frames.append(rl)

    buckets = pd.concat(bucket_frames, ignore_index=True) if bucket_frames else pd.DataFrame()
    buckets.to_csv(OUT / "bucket_stats.csv", index=False)
    highlights = pd.concat(highlight_frames, ignore_index=True) if highlight_frames else pd.DataFrame()
    if not highlights.empty:
        highlights.to_csv(OUT / "highlights.csv", index=False)
    losers = pd.concat(loser_frames, ignore_index=True) if loser_frames else pd.DataFrame()
    if not losers.empty:
        losers.to_csv(OUT / "repeat_losers.csv", index=False)

    official_losses = official[official.result == "L"].copy().sort_values(["date", "player"])

    # Gaps
    gaps = []
    gaps.append(
        f"Official card n={summaries[0]['n']} graded (18 ledger rows, {summaries[0]['W']}-{summaries[0]['L']}). "
        "The whole group is below the n<20 rule; no shooter-level split of the official card can be told from luck. "
        "Ledger is `graded/three_records_sides.csv` through 2026-10-29; card_decisions.csv and FINAL CALL markers "
        "show no official card plays after 2026-10-27 (NOTES: no official card sides from Nov 5 on)."
    )
    # feature missingness
    def miss(df, col, label):
        g = wl_frame(df)
        if col not in g.columns or g.empty:
            return
        if col in {"dfo_line", "dfo_pp", "position", "team", "toi_bucket", "slot"}:
            unknown = g[col].isin(["unknown", "no_pp_or_unknown"]) | g[col].isna()
        else:
            unknown = g[col].isna()
        n_u = int(unknown.sum())
        if n_u:
            gaps.append(f"{label}: {n_u} of {len(g)} graded sides missing/unknown {col}.")

    miss(official, "dfo_line", "Official card")
    miss(official, "toi_bucket", "Official card")
    miss(official, "team", "Official card")
    miss(maj, "dfo_line", "Majority")
    miss(maj, "dfo_pp", "Majority")
    miss(maj, "toi_bucket", "Majority")
    miss(maj, "team", "Majority")
    miss(inband, "dfo_line", "In-band")
    miss(inband, "toi_bucket", "In-band")
    miss(inband, "team", "In-band")
    miss(inband, "agrees_n", "In-band")

    maj_pending = int((maj.result == "pending").sum()) if "result" in maj.columns else 0
    if maj_pending:
        gaps.append(f"Majority ledger has {maj_pending} pending rows (not in the W-L totals).")
    ib_ung = int((inband.result == "ungraded").sum())
    ib_void = int((inband.result == "void").sum())
    gaps.append(
        f"In-band universe: {len(all_sides)} unique earliest-pass sheet sides, "
        f"{int((all_sides.in_band==True).sum())} in band, "
        f"{int((all_sides.in_band==False).sum())} outside the -150 end, "
        f"{int(all_sides.in_band.isna().sum())} with no captured price. "
        f"In-band graded {summaries[2]['n']} W/L, voids {ib_void}, ungraded {ib_ung}."
    )
    if skipped_sheets:
        gaps.append("Sheets skipped: " + "; ".join(skipped_sheets[:8]))
    # majority vs in-band overlap note
    gaps.append(
        "Majority ledger starts 2026-11-05 (first day 4-of-7 lists were posted). "
        "The in-band sheet universe starts 2026-10-17 (first scored sheets). "
        "They are not the same date window."
    )
    # Nov 29
    if "20261129" not in dates:
        gaps.append("No graded/20261129.csv (no NHL slate tonight); any Nov 29 sheet rows stay ungraded.")

    write_summary(OUT / "auto_summary.md", summaries, buckets, highlights, losers, gaps, official_losses)

    # sources / rebuild note
    (OUT / "README.md").write_text(
        """# Shooter-level loss trends (2026-11-29)

Rebuild from the same local files (no API, no writes under nhl-sog):

```
python3 /workspace/yinzer-review/loss_trends_20261129/analyze_loss_trends.py
```

Optional: `NHL_SOG_ROOT=/path/to/nhl-sog LOSS_TRENDS_OUT=/path/to/out` to point elsewhere.

## Outputs

- `SUMMARY.md` — short findings
- `sides_official_card.csv` — 18 official FINAL CALL / card sides, with features
- `sides_majority.csv` — majority 4+ ledger plus joined shooter features
- `sides_inband.csv` — all earliest-pass in-band sheet sides, locally graded
- `sides_all_sheets_unfiltered.csv` — same collect before the in-band filter (includes out-of-band and unpriced)
- `bucket_stats.csv` — W-L, win%, Wilson 95% interval, units, ROI for every bucket
- `highlights.csv` — buckets flagged as worse than the group baseline (may be empty)
- `repeat_losers.csv` — players with 2+ losses in a group, with W-L and sides

## Sources

- `/workspace/nhl-sog/graded/three_records_sides.csv`
- `/workspace/nhl-sog/majority/graded_sides.csv`
- `/workspace/nhl-sog/majority/shadow_volume.csv` (team fallback)
- `/workspace/nhl-sog/sheets/*_D_*_picks.xlsx`
- `/workspace/nhl-sog/picks/*_D_*.csv` and `*_GATE.csv` (features only; GATE/recent/verify skipped in D-index style reads)
- `/workspace/nhl-sog/fliff_prices/*.csv`
- `/workspace/nhl-sog/graded/YYYYMMDD.csv` and `/workspace/nhl-sog/shadow/s2026_live.pkl` (actuals / team)

Tester1 can rebuild from these raw files with the command above.
"""
    )
    print("Wrote", OUT / "auto_summary.md")
    print("Baselines:")
    for s in summaries:
        print(f"  {s['label']}: {s['W']}-{s['L']} {s['units']:+.2f}u n={s['n']} win={s['win_pct']}")
    if highlights is not None and not highlights.empty:
        print("Highlights:")
        print(highlights[["group", "dimension", "bucket", "n", "W", "L", "win_pct", "units", "roi"]].to_string(index=False))
    else:
        print("No highlights flagged.")


if __name__ == "__main__":
    sys.exit(main() or 0)

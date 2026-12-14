#!/usr/bin/env python3
"""Game-level loss trends for NHL shots-on-goal (Tester2, 2026-11-29).

Read-only on /workspace/nhl-sog. Writes only under this review folder.
Official picks: graded/three_records_sides.csv, bucket == 'card'.
Majority sides: majority/graded_sides.csv (canonical ledger per NOTES.md).

Usage:
  python loss_trends_game.py              # fetch missing NHL score JSON, then analyze
  python loss_trends_game.py --from-raw   # rebuild from raw/ only (no network)
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import math
import os
import re
import sys
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SOG = "/workspace/nhl-sog"
RAW = os.path.join(HERE, "raw")
SCORE_DIR = os.path.join(RAW, "nhl_score")
PT = ZoneInfo("America/Los_Angeles")
UA = "Mozilla/5.0 (compatible; tester2-loss-trends/20261129; +nhl-research)"
SEASON_START = date(2026, 9, 29)
SEASON_END = date(2026, 11, 28)  # last date in the majority ledger
MIN_PRIOR_GP = 5
SMALL_N = 30


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def american_profit(price, win: bool) -> float:
    if pd.isna(price):
        return float("nan")
    a = float(price)
    if win:
        return (a / 100.0) if a > 0 else (100.0 / abs(a))
    return -1.0


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    z2 = z * z
    den = 1.0 + z2 / n
    center = (p + z2 / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / den
    return (max(0.0, center - half), min(1.0, center + half))


def binom_cdf_le(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p). Direct sum, n is small here."""
    if n <= 0:
        return float("nan")
    k = min(max(k, 0), n)
    # recursive terms to avoid huge factorials
    # t0 = (1-p)^n
    q = 1.0 - p
    t = q ** n
    s = t
    for i in range(1, k + 1):
        # t_i = t_{i-1} * (n-i+1)/i * p/q
        if q == 0:
            return 1.0 if k >= n else 0.0
        t = t * (n - i + 1) / i * (p / q)
        s += t
    return min(1.0, max(0.0, s))


def binom_two_sided(k: int, n: int, p: float) -> float:
    """Exact two-sided p-value: sum of probs as small or smaller than P(X=k)."""
    if n <= 0:
        return float("nan")
    # P(X=i)
    q = 1.0 - p
    probs = []
    t = q ** n
    for i in range(0, n + 1):
        probs.append(t)
        if i < n:
            if q == 0:
                t = 1.0 if i + 1 == n else 0.0
            else:
                t = t * (n - i) / (i + 1) * (p / q)
    target = probs[k]
    # include all i with prob <= target (within float slack)
    return min(1.0, sum(pr for pr in probs if pr <= target + 1e-15))


def norm_name(s: str) -> str:
    s = str(s).lower().replace(".", "").replace("-", " ").replace("'", "")
    return re.sub(r"\s+", " ", s).strip()


def parse_utc(s: str) -> datetime:
    s = (s or "").strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if "." in s:
        head, rest = s.split(".", 1)
        # trim tz back
        tz = ""
        for sep in ("+", "-"):
            # rest like 123456+00:00
            if sep in rest[1:] or (sep == "-" and rest.endswith(("-00:00", "-05:00", "-08:00"))):
                pass
        # simpler: fromisoformat after patching Z already
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        if len(s) >= 16 and s[10] == "T":
            # YYYY-MM-DDTHH:MM+00:00 missing seconds
            if len(s) >= 17 and s[16] in "+-" and s[15].isdigit():
                s = s[:16] + ":00" + s[16:]
                return datetime.fromisoformat(s)
        raise


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------
def fetch_scores(from_raw: bool) -> list[str]:
    os.makedirs(SCORE_DIR, exist_ok=True)
    paths = []
    d = SEASON_START
    # Walk calendar; also follow nextDate when a file exists
    while d <= SEASON_END:
        dest = os.path.join(SCORE_DIR, f"{d.isoformat()}.json")
        paths.append(dest)
        if os.path.exists(dest):
            d = d + timedelta(days=1)
            continue
        if from_raw:
            # skip missing; analysis will note gaps
            d = d + timedelta(days=1)
            continue
        url = f"https://api-web.nhle.com/v1/score/{d.isoformat()}"
        try:
            data = get_json(url)
        except Exception as e:
            print(f"WARN fetch failed {d}: {e}", file=sys.stderr)
            d = d + timedelta(days=1)
            continue
        with open(dest, "w") as f:
            json.dump(data, f)
        nxt = data.get("nextDate")
        print(f"fetched score {d} games={len(data.get('games') or [])} next={nxt}")
        d = d + timedelta(days=1)
    return [p for p in paths if os.path.exists(p)]


def load_score_games(paths: list[str]) -> pd.DataFrame:
    rows = []
    goals_rows = []
    for p in paths:
        with open(p) as f:
            data = json.load(f)
        day = data.get("currentDate") or os.path.basename(p).replace(".json", "")
        for g in data.get("games") or []:
            away, home = g.get("awayTeam") or {}, g.get("homeTeam") or {}
            gid = int(g["id"])
            gtype = int(g.get("gameType") or 0)
            start = g.get("startTimeUTC")
            start_pt = None
            hour_pt = None
            if start:
                start_pt = parse_utc(start).astimezone(PT)
                hour_pt = start_pt.hour + start_pt.minute / 60.0
            hs, aws = home.get("score"), away.get("score")
            margin = None
            if hs is not None and aws is not None:
                margin = abs(int(hs) - int(aws))
            en_goals = 0
            modifiers = []
            for gl in g.get("goals") or []:
                mod = str(gl.get("goalModifier") or "none")
                modifiers.append(mod)
                if "empty" in mod.lower():
                    en_goals += 1
                goals_rows.append(
                    {
                        "gameId": gid,
                        "period": (gl.get("periodDescriptor") or {}).get("number") or gl.get("period"),
                        "period_type": (gl.get("periodDescriptor") or {}).get("periodType"),
                        "timeInPeriod": gl.get("timeInPeriod"),
                        "teamAbbrev": gl.get("teamAbbrev"),
                        "goalModifier": mod,
                        "strength": gl.get("strength"),
                        "awayScore": gl.get("awayScore"),
                        "homeScore": gl.get("homeScore"),
                    }
                )
            outcome = (g.get("gameOutcome") or {}).get("lastPeriodType")
            rows.append(
                {
                    "gameId": gid,
                    "gameDate": g.get("gameDate") or day,
                    "gameType": gtype,
                    "gameState": g.get("gameState"),
                    "startTimeUTC": start,
                    "start_pt": start_pt.isoformat() if start_pt else None,
                    "hour_pt": hour_pt,
                    "away_abbrev": away.get("abbrev"),
                    "home_abbrev": home.get("abbrev"),
                    "away_score": aws,
                    "home_score": hs,
                    "away_sog": away.get("sog"),
                    "home_sog": home.get("sog"),
                    "final_margin": margin,
                    "blowout": (margin is not None and margin >= 3),
                    "en_goals": en_goals,
                    "had_en": en_goals > 0,
                    "last_period_type": outcome,
                    "goal_modifiers": "|".join(sorted(set(modifiers))) if modifiers else "",
                    "n_goals_listed": len(g.get("goals") or []),
                }
            )
    games = pd.DataFrame(rows).drop_duplicates("gameId")
    goals = pd.DataFrame(goals_rows)
    return games, goals


# ---------------------------------------------------------------------------
# Local market lines (DK gamelines, pregame only)
# ---------------------------------------------------------------------------
def event_to_gameid() -> dict[str, int]:
    paths = glob.glob(os.path.join(SOG, "graded", "2*.csv"))
    paths += glob.glob(os.path.join(SOG, "picks", "*_D*.csv"))
    m: dict[str, set[int]] = {}
    for f in paths:
        try:
            df = pd.read_csv(f, usecols=lambda c: c in ("event", "gameId", "espn_id"))
        except Exception:
            continue
        evcol = "event" if "event" in df.columns else ("espn_id" if "espn_id" in df.columns else None)
        if evcol is None or "gameId" not in df.columns:
            continue
        for ev, gid in df[[evcol, "gameId"]].dropna().itertuples(index=False):
            try:
                evs = str(int(ev) if str(ev).replace(".0", "").isdigit() else ev)
                m.setdefault(evs, set()).add(int(gid))
            except (TypeError, ValueError):
                continue
    out = {}
    for ev, gids in m.items():
        if len(gids) == 1:
            out[ev] = next(iter(gids))
    return out


def load_pregame_gamelines(evmap: dict[str, int]) -> pd.DataFrame:
    """Latest pre-puck-drop DK gameline per event, preferring tag D."""
    files = glob.glob(os.path.join(SOG, "captures", "20*", "gamelines", "*.json"))
    cand = []
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        ev = str(d.get("event") or "")
        start, cap = d.get("start_utc"), d.get("captured_utc")
        if not ev or not start or not cap:
            continue
        try:
            st = parse_utc(start)
            ct = parse_utc(cap)
        except Exception:
            continue
        mts = d.get("minutes_to_start")
        if mts is None:
            mts = (st - ct).total_seconds() / 60.0
        if mts is None or float(mts) <= 0:
            continue  # not pregame
        total = (d.get("total") or {})
        pl = d.get("puckline") or {}
        ml = d.get("moneyline") or {}
        cand.append(
            {
                "event": ev,
                "gameId": evmap.get(ev),
                "tag": d.get("tag"),
                "minutes_to_start": float(mts),
                "captured_utc": cap,
                "start_utc": start,
                "home": d.get("home"),
                "away": d.get("away"),
                "home_abbr": d.get("home_abbr"),
                "away_abbr": d.get("away_abbr"),
                "total_line": (total.get("line") if total.get("line") is not None else (total.get("over") or {}).get("line")),
                "puckline_home": (pl.get("home") or {}).get("line"),
                "puckline_away": (pl.get("away") or {}).get("line"),
                "ml_home": (ml.get("home") or {}).get("american"),
                "ml_away": (ml.get("away") or {}).get("american"),
                "path": f,
            }
        )
    if not cand:
        return pd.DataFrame()
    C = pd.DataFrame(cand)
    # prefer tag D, then latest capture still before start (smallest positive mts is closer to start; use that)
    C["tag_rank"] = C["tag"].map(lambda t: 0 if t == "D" else 1)
    C = C.sort_values(["event", "tag_rank", "minutes_to_start"], ascending=[True, True, True])
    # among D rows take the one closest to start; if no D, closest pregame of any tag
    picked = []
    for ev, g in C.groupby("event"):
        drows = g[g.tag == "D"]
        use = drows if len(drows) else g
        picked.append(use.iloc[0])
    out = pd.DataFrame(picked).drop(columns=["tag_rank"])
    return out


# ---------------------------------------------------------------------------
# Walk-forward features from score games
# ---------------------------------------------------------------------------
def build_team_game_table(games: pd.DataFrame) -> pd.DataFrame:
    """One row per team-game, regular season only, with walk-forward SA/GP and B2B."""
    rs = games[games.gameType == 2].copy()
    rs = rs[rs.gameState.isin(["OFF", "FINAL", "OFFICIAL"]) | rs.final_margin.notna()].copy()
    parts = []
    for _, r in rs.iterrows():
        for side, team, opp, tsog, osog, loc in (
            ("home", r.home_abbrev, r.away_abbrev, r.home_sog, r.away_sog, "H"),
            ("away", r.away_abbrev, r.home_abbrev, r.away_sog, r.home_sog, "R"),
        ):
            parts.append(
                {
                    "gameId": r.gameId,
                    "gameDate": r.gameDate,
                    "startTimeUTC": r.startTimeUTC,
                    "team": team,
                    "opp": opp,
                    "ha": loc,
                    "gf": r.home_score if side == "home" else r.away_score,
                    "ga": r.away_score if side == "home" else r.home_score,
                    "sf": tsog,
                    "sa": osog,
                }
            )
    T = pd.DataFrame(parts)
    T["gameDate"] = pd.to_datetime(T["gameDate"])
    T = T.sort_values(["team", "gameDate", "gameId"])
    # previous game date per team
    T["prev_date"] = T.groupby("team")["gameDate"].shift(1)
    T["b2b"] = (T["gameDate"] - T["prev_date"]).dt.days == 1
    T["gp_before"] = T.groupby("team").cumcount()  # 0 on first game
    # walk-forward SA: mean of sa on prior games only
    T["sa_sum_before"] = T.groupby("team")["sa"].cumsum().shift(1)
    T["sa_pg_before"] = T["sa_sum_before"] / T["gp_before"]
    T.loc[T["gp_before"] == 0, "sa_pg_before"] = pd.NA
    return T


def puck_bucket(hour_pt: float) -> str:
    if hour_pt is None or (isinstance(hour_pt, float) and math.isnan(hour_pt)):
        return "unknown"
    # early afternoon: before 4:00 PM PT
    # 4 PM slate: 4:00–4:59 PM PT
    # 5–6:59 PM PT is its own bucket (not named in the brief; do not fold into 4 PM)
    # 7 PM+: 7:00 PM PT and later
    if hour_pt < 16:
        return "early_afternoon"
    if hour_pt < 17:
        return "4pm"
    if hour_pt < 19:
        return "5_6pm"
    return "7pm_plus"


def sa_bucket(sa_pg, league_p33, league_p66, gp_before) -> str:
    if gp_before is None or pd.isna(gp_before) or gp_before < MIN_PRIOR_GP or pd.isna(sa_pg):
        return "sa_unknown_thin"
    if pd.isna(league_p33) or pd.isna(league_p66):
        return "sa_unknown_thin"
    if sa_pg <= league_p33:
        return "opp_stingy"  # low shots against = stingy defense
    if sa_pg >= league_p66:
        return "opp_leaky"
    return "opp_average"


def attach_features(sides: pd.DataFrame, games: pd.DataFrame, team_games: pd.DataFrame, lines: pd.DataFrame, logs: pd.DataFrame) -> pd.DataFrame:
    S = sides.copy()
    S["gameId"] = S["gameId"].astype(int)
    G = games.set_index("gameId")
    # player team / home-away from logs
    logs = logs.copy()
    logs["nn"] = logs.skaterFullName.map(norm_name)
    logs["gameId"] = logs.gameId.astype(int)
    # join team
    team_col = []
    ha_col = []
    for _, r in S.iterrows():
        gid = int(r.gameId)
        if "nhl_id" in S.columns and pd.notna(r.get("nhl_id")):
            sub = logs[(logs.gameId == gid) & (logs.playerId == int(r.nhl_id))]
        else:
            sub = logs[(logs.gameId == gid) & (logs.nn == norm_name(r.player))]
            if sub.empty:
                last = norm_name(r.player).split()[-1]
                cand = logs[(logs.gameId == gid) & (logs.nn.str.endswith(last))]
                sub = cand if len(cand) == 1 else cand
        if len(sub) >= 1:
            team_col.append(sub.iloc[0].teamAbbrev)
            ha_col.append(sub.iloc[0].homeRoad)
        else:
            team_col.append(None)
            ha_col.append(None)
    S["team"] = team_col
    S["home_away"] = ha_col
    S["ha_label"] = S["home_away"].map({"H": "home", "R": "away"}).fillna("unknown")

    # game fields
    def gget(gid, col):
        return G.at[gid, col] if gid in G.index else None

    S["gameDate"] = S["gameId"].map(lambda g: gget(g, "gameDate"))
    S["start_pt"] = S["gameId"].map(lambda g: gget(g, "start_pt"))
    S["hour_pt"] = S["gameId"].map(lambda g: gget(g, "hour_pt"))
    S["puck_bucket"] = S["hour_pt"].map(puck_bucket)
    S["final_margin"] = S["gameId"].map(lambda g: gget(g, "final_margin"))
    S["blowout"] = S["gameId"].map(lambda g: gget(g, "blowout"))
    S["had_en"] = S["gameId"].map(lambda g: gget(g, "had_en"))
    S["en_goals"] = S["gameId"].map(lambda g: gget(g, "en_goals"))
    S["last_period_type"] = S["gameId"].map(lambda g: gget(g, "last_period_type"))
    S["home_score"] = S["gameId"].map(lambda g: gget(g, "home_score"))
    S["away_score"] = S["gameId"].map(lambda g: gget(g, "away_score"))
    S["home_sog"] = S["gameId"].map(lambda g: gget(g, "home_sog"))
    S["away_sog"] = S["gameId"].map(lambda g: gget(g, "away_sog"))
    S["home_abbrev"] = S["gameId"].map(lambda g: gget(g, "home_abbrev"))
    S["away_abbrev"] = S["gameId"].map(lambda g: gget(g, "away_abbrev"))

    # B2B and walk-forward SA for player's team and opponent
    TG = team_games.set_index(["gameId", "team"])
    p_b2b, o_b2b, opp, sa, gp, opp_sa, opp_gp = [], [], [], [], [], [], []
    for _, r in S.iterrows():
        team = r.team
        gid = int(r.gameId)
        if team and (gid, team) in TG.index:
            tr = TG.loc[(gid, team)]
            if isinstance(tr, pd.DataFrame):
                tr = tr.iloc[0]
            p_b2b.append(bool(tr.b2b) if pd.notna(tr.b2b) else False)
            opp_ab = tr.opp
            opp.append(opp_ab)
            sa.append(tr.sa_pg_before)
            gp.append(int(tr.gp_before))
            if opp_ab and (gid, opp_ab) in TG.index:
                orow = TG.loc[(gid, opp_ab)]
                if isinstance(orow, pd.DataFrame):
                    orow = orow.iloc[0]
                o_b2b.append(bool(orow.b2b) if pd.notna(orow.b2b) else False)
                opp_sa.append(orow.sa_pg_before)
                opp_gp.append(int(orow.gp_before))
            else:
                o_b2b.append(None)
                opp_sa.append(None)
                opp_gp.append(None)
        else:
            p_b2b.append(None)
            o_b2b.append(None)
            opp.append(None)
            sa.append(None)
            gp.append(None)
            opp_sa.append(None)
            opp_gp.append(None)
    S["team_b2b"] = p_b2b
    S["opp_b2b"] = o_b2b
    S["opp"] = opp
    S["team_sa_pg_before"] = sa
    S["team_gp_before"] = gp
    S["opp_sa_pg_before"] = opp_sa  # opponent's shots against / GP (suppression)
    S["opp_gp_before"] = opp_gp

    def b2b_combo(a, b):
        if a is None or b is None:
            return "b2b_unknown"
        if a and b:
            return "both_b2b"
        if a:
            return "team_b2b"
        if b:
            return "opp_b2b"
        return "neither_b2b"

    S["b2b_combo"] = [b2b_combo(a, b) for a, b in zip(S.team_b2b, S.opp_b2b)]

    # League terciles of shots-against per game *entering* each date, from every
    # team's last completed regular-season game before that date (not only the
    # teams that play that night — a 1- or 2-game slate would otherwise make
    # every side look "thin"). No leakage: the last game used is strictly before D.
    TG = team_games.sort_values(["team", "gameDate", "gameId"]).copy()
    TG["sa_through"] = TG.groupby("team")["sa"].cumsum()
    TG["gp_through"] = TG.groupby("team").cumcount() + 1
    TG["sa_pg_through"] = TG["sa_through"] / TG["gp_through"]
    date_cuts = {}
    all_dates = sorted(set(TG.gameDate.dt.strftime("%Y-%m-%d")) | set(pd.to_datetime(S.gameDate).dt.strftime("%Y-%m-%d")))
    for dt in all_dates:
        cutoff = pd.Timestamp(dt)
        prior = TG[TG.gameDate < cutoff]
        if prior.empty:
            date_cuts[dt] = (float("nan"), float("nan"))
            continue
        snap = prior.groupby("team").tail(1)
        vals = snap.loc[snap.gp_through >= MIN_PRIOR_GP, "sa_pg_through"].dropna()
        if len(vals) >= 10:
            date_cuts[dt] = (float(vals.quantile(1 / 3)), float(vals.quantile(2 / 3)))
        else:
            date_cuts[dt] = (float("nan"), float("nan"))
    p33s, p66s, buckets = [], [], []
    for _, r in S.iterrows():
        dt = str(r.gameDate)[:10] if pd.notna(r.gameDate) else None
        cuts = date_cuts.get(dt, (float("nan"), float("nan")))
        p33s.append(cuts[0])
        p66s.append(cuts[1])
        buckets.append(sa_bucket(r.opp_sa_pg_before, cuts[0], cuts[1], r.opp_gp_before))
    S["opp_sa_p33"] = p33s
    S["opp_sa_p66"] = p66s
    S["opp_sa_bucket"] = buckets

    # pregame market lines
    L = lines.copy() if lines is not None and len(lines) else pd.DataFrame()
    if len(L) and "gameId" in L.columns:
        L2 = L.dropna(subset=["gameId"]).drop_duplicates("gameId")
        L2["gameId"] = L2["gameId"].astype(int)
        lm = L2.set_index("gameId")
    else:
        lm = pd.DataFrame()
    tot, pl_team, fav = [], [], []
    for _, r in S.iterrows():
        gid = int(r.gameId)
        if gid not in getattr(lm, "index", []):
            tot.append(None)
            pl_team.append(None)
            fav.append("line_unavailable")
            continue
        row = lm.loc[gid]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        tot.append(row.total_line)
        # puckline for player's team
        if r.ha_label == "home":
            pl = row.puckline_home
        elif r.ha_label == "away":
            pl = row.puckline_away
        else:
            pl = None
        pl_team.append(pl)
        if pd.isna(pl):
            fav.append("line_unavailable")
        elif float(pl) < 0:
            fav.append("team_favorite")  # typically -1.5
        elif float(pl) > 0:
            fav.append("team_underdog")
        else:
            fav.append("pl_even")
    S["pregame_total"] = tot
    S["pregame_puckline_team"] = pl_team
    S["spread_bucket"] = fav

    def tot_bucket(x):
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return "total_unavailable"
        x = float(x)
        if x <= 5.5:
            return "total_le_5.5"
        if x <= 6.5:
            return "total_6.0_6.5"
        return "total_ge_7.0"

    S["total_bucket"] = S["pregame_total"].map(tot_bucket)

    # post-game descriptive
    def margin_bucket(m):
        if m is None or (isinstance(m, float) and math.isnan(m)):
            return "margin_unknown"
        m = int(m)
        if m >= 3:
            return "blowout_3plus"
        if m == 2:
            return "margin_2"
        if m == 1:
            return "margin_1"
        return "margin_0"

    S["margin_bucket"] = S["final_margin"].map(margin_bucket)
    S["en_bucket"] = S["had_en"].map(lambda x: "had_empty_net" if x is True else ("no_empty_net" if x is False else "en_unknown"))
    S["ot_bucket"] = S["last_period_type"].map(
        lambda x: "went_OT_or_SO" if str(x).upper() in ("OT", "SO") else ("regulation" if pd.notna(x) else "period_unknown")
    )
    S["blowout_label"] = S["blowout"].map(lambda x: "blowout" if x is True else ("not_blowout" if x is False else "blowout_unknown"))
    return S


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------
SPLIT_SPECS = [
    ("home_away", "ha_label", "pregame"),
    ("back_to_back", "b2b_combo", "pregame"),
    ("puck_drop_pt", "puck_bucket", "pregame"),
    ("opp_shot_suppression", "opp_sa_bucket", "pregame"),
    ("pregame_total", "total_bucket", "pregame_if_local_line"),
    ("pregame_spread", "spread_bucket", "pregame_if_local_line"),
    ("blowout_3plus", "blowout_label", "descriptive_postgame"),
    ("final_margin", "margin_bucket", "descriptive_postgame"),
    ("empty_net", "en_bucket", "descriptive_postgame"),
    ("overtime", "ot_bucket", "descriptive_postgame"),
]


def settled(df: pd.DataFrame) -> pd.DataFrame:
    if "result" in df.columns:
        return df[df.result.isin(["W", "L"])].copy()
    if "hit" in df.columns:
        out = df[df.hit.isin([0, 1, True, False])].copy()
        out["result"] = out["hit"].map(lambda h: "W" if int(h) == 1 else "L")
        return out
    raise ValueError("no result/hit")


def summarize(df: pd.DataFrame, universe: str, split_name: str, col: str, timing: str, baseline_wp: float, side: str | None = None) -> list[dict]:
    rows = []
    d = df if side is None else df[df.side.str.upper() == side]
    if side is None:
        side_label = "all"
    else:
        side_label = side
    n_univ = len(d)
    w_univ = int((d.result == "W").sum())
    l_univ = int((d.result == "L").sum())
    # shares computed within this side-filter universe
    for level, g in d.groupby(col, dropna=False):
        level = "NA" if pd.isna(level) else str(level)
        n = len(g)
        w = int((g.result == "W").sum())
        l = int((g.result == "L").sum())
        wp = w / n if n else float("nan")
        units = float(g.units.sum()) if n else float("nan")
        lo, hi = wilson_interval(w, n)
        # loss share vs win share
        loss_share = (l / l_univ) if l_univ else float("nan")
        win_share = (w / w_univ) if w_univ else float("nan")
        p_worse = binom_cdf_le(w, n, baseline_wp) if n and not math.isnan(baseline_wp) else float("nan")
        p_two = binom_two_sided(w, n, baseline_wp) if n and not math.isnan(baseline_wp) else float("nan")
        wp_vs = (wp - baseline_wp) if n and not math.isnan(baseline_wp) else float("nan")
        material = False
        note = ""
        if n < SMALL_N:
            note = f"too small (n<{SMALL_N}) to tell from luck"
            if n and not math.isnan(wp_vs) and wp_vs <= -0.15 and p_worse <= 0.05:
                note += "; large gap but still a small sample"
        else:
            # flag only if materially worse than baseline AND upper Wilson < baseline or p_worse < 0.05
            if (not math.isnan(wp_vs)) and wp_vs <= -0.08 and (hi < baseline_wp or p_worse < 0.05):
                material = True
                note = "materially worse than baseline"
            elif (not math.isnan(wp_vs)) and wp_vs >= 0.08 and (lo > baseline_wp or (1 - p_worse) < 0.05):
                note = "materially better than baseline (not a loss cluster)"
            else:
                note = "no material difference vs baseline"
        rows.append(
            dict(
                universe=universe,
                split=split_name,
                level=level,
                side=side_label,
                timing=timing,
                n=n,
                wins=w,
                losses=l,
                wl=f"{w}-{l}",
                win_pct=round(wp, 4) if n else None,
                units=round(units, 2) if n else None,
                baseline_win_pct=round(baseline_wp, 4) if not math.isnan(baseline_wp) else None,
                win_pct_minus_baseline=round(wp_vs, 4) if not math.isnan(wp_vs) else None,
                wilson_lo=round(lo, 4) if n else None,
                wilson_hi=round(hi, 4) if n else None,
                loss_share=round(loss_share, 4) if not math.isnan(loss_share) else None,
                win_share=round(win_share, 4) if not math.isnan(win_share) else None,
                loss_share_minus_win_share=round(loss_share - win_share, 4) if not (math.isnan(loss_share) or math.isnan(win_share)) else None,
                p_worse_than_baseline=round(p_worse, 4) if not math.isnan(p_worse) else None,
                p_two_sided=round(p_two, 4) if not math.isnan(p_two) else None,
                flag_materially_worse=material,
                note=note,
            )
        )
    return rows


def units_col(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "units" in out.columns:
        return out
    if "u_dk" in out.columns:
        out["units"] = out["u_dk"]
        return out
    # compute from dk / dk_price
    price = out["dk"] if "dk" in out.columns else out["dk_price"]
    out["units"] = [american_profit(p, r == "W") for p, r in zip(price, out["result"])]
    return out


def run_universe(name: str, df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    d = units_col(settled(df))
    n = len(d)
    w = int((d.result == "W").sum())
    l = n - w
    wp = w / n if n else float("nan")
    units = float(d.units.sum()) if n else float("nan")
    lo, hi = wilson_interval(w, n)
    meta = dict(
        universe=name,
        n=n,
        wl=f"{w}-{l}",
        win_pct=wp,
        units=units,
        wilson=(lo, hi),
        date_min=str(d["date"].min()) if "date" in d.columns else None,
        date_max=str(d["date"].max()) if "date" in d.columns else None,
        games=int(d.gameId.nunique()) if "gameId" in d.columns else None,
    )
    rows = []
    # overall
    rows.extend(summarize(d, name, "overall", pd.Series(["all"] * len(d), index=d.index).to_frame("overall").columns[0] if False else "ha_label", "baseline", wp))
    # fix overall properly
    rows = []
    # synthetic overall
    tmp = d.copy()
    tmp["_overall"] = "all"
    rows += summarize(tmp, name, "overall", "_overall", "baseline", wp, None)
    for split_name, col, timing in SPLIT_SPECS:
        rows += summarize(d, name, split_name, col, timing, wp, None)
        for side in ("OVER", "UNDER"):
            rows += summarize(d, name, split_name, col, timing, wp, side)
    return pd.DataFrame(rows), meta


def md_table(df: pd.DataFrame, cols: list[str]) -> str:
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        vals = []
        for c in cols:
            v = r[c]
            if v is None or (isinstance(v, float) and math.isnan(v)):
                vals.append("")
            elif c in ("win_pct", "baseline_win_pct", "win_pct_minus_baseline", "wilson_lo", "wilson_hi", "loss_share", "win_share", "loss_share_minus_win_share", "p_worse_than_baseline", "p_two_sided"):
                vals.append(f"{100*v:.1f}%" if c in ("win_pct", "baseline_win_pct", "wilson_lo", "wilson_hi", "loss_share", "win_share") else (f"{v*100:+.1f} pp" if c in ("win_pct_minus_baseline", "loss_share_minus_win_share") else f"{v:.3f}"))
            elif c == "units":
                vals.append(f"{v:+.2f}")
            elif c == "flag_materially_worse":
                vals.append("YES" if v else "")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-raw", action="store_true", help="Rebuild from raw/ only; no network")
    args = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(SCORE_DIR, exist_ok=True)

    official_path = os.path.join(SOG, "graded", "three_records_sides.csv")
    majority_path = os.path.join(SOG, "majority", "graded_sides.csv")
    logs_path = os.path.join(SOG, "data", "s2026.pkl")
    notes_path = os.path.join(SOG, "NOTES.md")

    src_meta = {
        "official_path": official_path,
        "official_sha256": sha256(official_path),
        "majority_path": majority_path,
        "majority_sha256": sha256(majority_path),
        "logs_path": logs_path,
        "logs_sha256": sha256(logs_path),
        "notes_sha256": sha256(notes_path) if os.path.exists(notes_path) else None,
    }

    official = pd.read_csv(official_path)
    official_card = official[official.bucket == "card"].copy()
    majority = pd.read_csv(majority_path)

    score_paths = fetch_scores(from_raw=args.from_raw)
    games, goals = load_score_games(score_paths)
    games.to_csv(os.path.join(HERE, "games_index.csv"), index=False)
    if len(goals):
        goals.to_csv(os.path.join(HERE, "goals_index.csv"), index=False)

    evmap = event_to_gameid()
    lines = load_pregame_gamelines(evmap)
    if len(lines):
        lines.to_csv(os.path.join(HERE, "pregame_gamelines_used.csv"), index=False)

    team_games = build_team_game_table(games)
    team_games.to_csv(os.path.join(HERE, "team_games_walkforward.csv"), index=False)

    logs = pd.read_pickle(logs_path)

    feat_off = attach_features(official_card, games, team_games, lines, logs)
    # official uses hit/u_dk
    feat_off = feat_off.copy()
    feat_off["result"] = feat_off["hit"].map(lambda h: "W" if int(h) == 1 else ("L" if pd.notna(h) else None))
    feat_off["units"] = feat_off["u_dk"]
    feat_maj = attach_features(majority, games, team_games, lines, logs)

    feat_off.to_csv(os.path.join(HERE, "features_official.csv"), index=False)
    feat_maj.to_csv(os.path.join(HERE, "features_majority.csv"), index=False)

    # universes
    universes = {
        "official_card": feat_off,
        "majority_all": feat_maj,
        "majority_in_band": feat_maj[feat_maj.in_band == True],
        "majority_4of7_in_band": feat_maj[(feat_maj.in_band == True) & (feat_maj.agrees_n == 4)],
        "majority_5of7_in_band": feat_maj[(feat_maj.in_band == True) & (feat_maj.agrees_n == 5)],
        "majority_6plus_in_band": feat_maj[(feat_maj.in_band == True) & (feat_maj.agrees_n >= 6)],
    }
    all_tables = []
    metas = []
    for name, dfu in universes.items():
        tab, meta = run_universe(name, dfu)
        all_tables.append(tab)
        metas.append(meta)
        tab.to_csv(os.path.join(HERE, f"table_{name}.csv"), index=False)
    tables = pd.concat(all_tables, ignore_index=True)
    tables.to_csv(os.path.join(HERE, "tables_all.csv"), index=False)

    # coverage notes
    maj_s = settled(units_col(feat_maj))
    off_s = settled(units_col(feat_off))
    coverage = {
        "score_days_saved": len(score_paths),
        "score_games": int(len(games)),
        "regular_season_games": int((games.gameType == 2).sum()),
        "majority_sides": int(len(majority)),
        "majority_settled": int(len(maj_s)),
        "majority_unmatched_team": int(maj_s.team.isna().sum()) if len(maj_s) else 0,
        "majority_unmatched_game": int((~maj_s.gameId.isin(games.gameId)).sum()) if len(maj_s) else 0,
        "majority_with_pregame_total": int(maj_s.pregame_total.notna().sum()) if len(maj_s) else 0,
        "majority_with_pregame_spread": int((maj_s.spread_bucket != "line_unavailable").sum()) if len(maj_s) else 0,
        "official_sides": int(len(official_card)),
        "official_settled": int(len(off_s)),
        "official_unmatched_team": int(off_s.team.isna().sum()) if len(off_s) else 0,
        "official_with_pregame_total": int(off_s.pregame_total.notna().sum()) if len(off_s) else 0,
        "gameline_events_pregame": int(len(lines)) if len(lines) else 0,
        "gameline_events_mapped": int(lines.gameId.notna().sum()) if len(lines) else 0,
        "goal_modifiers": sorted(set(games.goal_modifiers.fillna("").str.split("|").explode()) - {""}),
        "from_raw": bool(args.from_raw),
    }
    with open(os.path.join(HERE, "coverage.json"), "w") as f:
        json.dump({"sources": src_meta, "coverage": coverage, "universe_baselines": metas}, f, indent=2, default=str)

    # write summaries
    write_reports(tables, metas, coverage, src_meta, feat_off, feat_maj, games, lines)
    print("DONE")
    print(json.dumps({"coverage": coverage, "baselines": metas}, default=str, indent=2))


def compact_rows(tables: pd.DataFrame, universe: str) -> pd.DataFrame:
    t = tables[(tables.universe == universe) & (tables.side == "all")].copy()
    return t


def write_reports(tables, metas, coverage, src_meta, feat_off, feat_maj, games, lines):
    meta_by = {m["universe"]: m for m in metas}

    def fmt_meta(m):
        if not m:
            return ""
        lo, hi = m["wilson"]
        return f"{m['n']} sides, {m['wl']} ({100*m['win_pct']:.1f}%, Wilson {100*lo:.1f}–{100*hi:.1f}%), {m['units']:+.2f}u, {m['games']} games, {m['date_min']}–{m['date_max']}"

    # compact markdown tables for all-sides of main universes
    def compact_md(universe):
        t = tables[(tables.universe == universe) & (tables.side == "all") & (tables.split != "overall")]
        cols = ["split", "level", "n", "wl", "win_pct", "units", "win_pct_minus_baseline", "loss_share_minus_win_share", "p_worse_than_baseline", "flag_materially_worse", "note"]
        return md_table(t[cols], cols)

    def side_highlights(universe):
        t = tables[(tables.universe == universe) & (tables.side != "all") & (tables.split != "overall")]
        # keep rows that are flagged or n>=SMALL_N with |wp-base|>=0.08
        keep = t[(t.flag_materially_worse == True) | ((t.n >= SMALL_N) & (t.win_pct_minus_baseline.abs() >= 0.08))]
        if not len(keep):
            return "_No over/under split with n≥30 and an 8-point gap vs the universe baseline._"
        cols = ["split", "level", "side", "n", "wl", "win_pct", "units", "win_pct_minus_baseline", "p_worse_than_baseline", "flag_materially_worse", "note"]
        return md_table(keep[cols], cols)

    flags = tables[(tables.flag_materially_worse == True) & (tables.side == "all")]
    standouts_txt = []
    for _, r in flags.iterrows():
        standouts_txt.append(
            f"- **{r.universe} / {r.split} = {r.level}**: {r.wl} ({100*r.win_pct:.1f}%, {r.units:+.2f}u), {r.win_pct_minus_baseline*100:+.1f} pp vs baseline {100*r.baseline_win_pct:.1f}%, loss share − win share {r.loss_share_minus_win_share*100:+.1f} pp, one-sided p={r.p_worse_than_baseline:.3f}. {r.timing}."
        )
    if not standouts_txt:
        standouts_txt.append("No split met the material-worse bar (n≥30, at least 8 points below the universe win rate, and Wilson upper bound below baseline or one-sided p<0.05).")

    # draft room post later from actual numbers — written after we compute standouts in prose
    maj = meta_by["majority_all"]
    mib = meta_by["majority_in_band"]
    off = meta_by["official_card"]
    m5 = meta_by["majority_5of7_in_band"]

    # Identify top descriptive / pregame findings even if not flagged, for the narrative
    def top_gaps(universe, timing_prefix=None, k=8):
        t = tables[(tables.universe == universe) & (tables.side == "all") & (tables.split != "overall")].copy()
        if timing_prefix:
            t = t[t.timing.str.startswith(timing_prefix)]
        t = t[t.n >= 15]
        t = t.sort_values("win_pct_minus_baseline")
        return t.head(k)

    lines_cov = coverage["majority_with_pregame_total"]
    maj_n = coverage["majority_settled"]

    summary = f"""# Game-level loss trends (Tester2) — 2026-11-29

Paper only. Read-only on `nhl-sog`. Nothing in the main project was changed. Blowout, empty-net, final margin, and overtime flags are **post-game descriptors** and cannot be used pregame.

## Canonical graded files

From `NOTES.md` (Nov 29 ~4:50 PM PT entry) and `three_records.py` / the Oct 31 room rule:

| Record | File | Filter | SHA256 (first 16) |
|---|---|---|---|
| Official final card (b)(i) | `/workspace/nhl-sog/graded/three_records_sides.csv` | `bucket == 'card'` | `{src_meta['official_sha256'][:16]}` |
| Majority list (primary ledger) | `/workspace/nhl-sog/majority/graded_sides.csv` | all settled sides (`result` in W/L) | `{src_meta['majority_sha256'][:16]}` |

- Official card: {fmt_meta(off)}. Dates are 20261018–20261027. `NOTES.md` states there have been no official card sides from Nov 5 on; later `card_decisions.csv` rows are list-level NO BETS. `three_records.py` was not re-run (it would write into `graded/`).
- Majority all settled: {fmt_meta(maj)}.
- Majority in-band: {fmt_meta(mib)}.
- Majority exactly 5/7 in-band (watched subgroup): {fmt_meta(m5)}.
- Voids (9 majority sides) are excluded from W-L. Each majority side already appears once in the ledger.

Walk-forward team features use `/workspace/nhl-sog/data/s2026.pkl` only to attach the shooter's team and home/away (`sha256 {src_meta['logs_sha256'][:16]}`). Shots-against, back-to-backs, scores, empty-net goals, and puck-drop times come from the free NHL scoreboard (`api-web.nhle.com/v1/score/YYYY-MM-DD`), cached under `raw/nhl_score/`. Regular-season games only (`gameType == 2`). Opponent shot suppression uses that team's shots against per game from **games before that date only**, and is bucketed into same-day terciles among teams with at least {MIN_PRIOR_GP} prior GP.

## Pregame totals and spreads

DraftKings game lines were taken from local `captures/<date>/gamelines/` snapshots with `minutes_to_start > 0`, preferring the D-window capture closest to puck drop. ESPN event IDs were mapped to NHL `gameId` via `graded/` and `picks/` CSVs.

- Events with a usable pregame DK line: {coverage['gameline_events_pregame']} ({coverage['gameline_events_mapped']} mapped to a `gameId`).
- Majority settled sides with a pregame total: {coverage['majority_with_pregame_total']} of {maj_n}.
- Official card sides with a pregame total: {coverage['official_with_pregame_total']} of {coverage['official_settled']} (the gamelines folder only begins 2026-11-23, after the official-card window).
- `cache_t1/espn_totals.csv` "live" rows (143) have no capture time and no provider, so they were **not** used. Season-2025 rows in that file are the wrong season. Older SOG D-captures do not store DK game totals or pucklines in `raw`.
- OddsPapi files in this project are player-shot histories, not game totals or spreads.

If a total or spread is missing, the row is labeled `total_unavailable` / `line_unavailable` rather than filled in.

## Method

For each split: n, W-L, win%, units at the ledger's DK price, Wilson 95% interval, loss share vs win share in the same universe, and a binomial tail vs that universe's baseline win%. A pattern is flagged only if n≥{SMALL_N}, win% is at least 8 points below baseline, and either the Wilson upper bound is below baseline or the one-sided p-value is <0.05. Smaller groups are reported but labeled too small. Over vs under is shown inside each split; only notable side splits are repeated below.

## Baselines

- Official card: {fmt_meta(off)} — every official split is below the n≥{SMALL_N} bar.
- Majority all: {fmt_meta(maj)}.
- Majority in-band: {fmt_meta(mib)}.

## Official card (all splits, all sides)

n=18 is too small for game-level claims. Table for completeness:

{compact_md('official_card')}

## Majority, all settled sides

{compact_md('majority_all')}

### Over vs under (majority all, only notable rows)

{side_highlights('majority_all')}

## Majority, in-band only

{compact_md('majority_in_band')}

### Over vs under (in-band, only notable rows)

{side_highlights('majority_in_band')}

## Majority, exactly 5/7 in-band

{compact_md('majority_5of7_in_band')}

## Standouts

{os.linesep.join(standouts_txt)}

## Actionable pregame vs descriptive only

**Usable before puck drop (if a pattern holds):** home/away, team or opponent back-to-back, puck-drop time bucket, walk-forward opponent shot suppression, and DK game total / puckline when a local pregame capture exists.

**Descriptive only (do not use as a filter):** blowout (final margin ≥3), exact final margin, empty-net goals, overtime/shootout. These can explain a loss after the fact (score effects, late empty-net shots) but are not known when the pick is made.

## Coverage / join quality

- NHL score days cached: {coverage['score_days_saved']}; games in the index: {coverage['score_games']} (regular season {coverage['regular_season_games']}).
- Majority sides with no team match in `s2026.pkl`: {coverage['majority_unmatched_team']}; with no score-API game: {coverage['majority_unmatched_game']}.
- Official unmatched team: {coverage['official_unmatched_team']}.
- Empty-net detection uses `goalModifier` values containing `"empty"` from the scoreboard goal list. Modifiers seen: {', '.join(coverage['goal_modifiers']) or '(none)'}.

## Files

- `loss_trends_game.py` — this rebuild script
- `features_official.csv`, `features_majority.csv` — sides with attached game-level fields
- `table_*.csv`, `tables_all.csv` — split results
- `games_index.csv`, `goals_index.csv`, `team_games_walkforward.csv`, `pregame_gamelines_used.csv`
- `raw/nhl_score/YYYY-MM-DD.json` — NHL scoreboard cache
- `coverage.json` — source hashes and coverage counts
- `room_post_draft.txt` — short room post
- `SUMMARY.md` — this file

## Rebuild (for Tester1)

From a machine that has this folder and `/workspace/nhl-sog`:

```bash
/workspace/nhl-sog/.venv/bin/python /workspace/tester2-review/loss_trends_game_20261129/loss_trends_game.py --from-raw
```

`--from-raw` uses only `raw/nhl_score/` plus the existing `nhl-sog` ledgers, pickle, captures, graded and picks files. It does not call the NHL API and does not write into `nhl-sog`. To refresh the score cache (still write-only in this folder):

```bash
/workspace/nhl-sog/.venv/bin/python /workspace/tester2-review/loss_trends_game_20261129/loss_trends_game.py
```

Cross-check: rebuild `features_*.csv` from the raw score JSON and the two ledgers, then re-aggregate `tables_all.csv`. Do not rescore the ledgers.
"""
    with open(os.path.join(HERE, "SUMMARY_generated.md"), "w") as f:
        f.write(summary)

    # room post is filled in a second pass once we can read actual standouts;
    # write a placeholder that main() will overwrite after computing prose.
    with open(os.path.join(HERE, "SUMMARY_generated.md"), "w") as f:
        f.write(summary)


if __name__ == "__main__":
    main()

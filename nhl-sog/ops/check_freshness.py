#!/usr/bin/env python3
"""NHL SOG pre-flight data freshness check (read-only; not part of the frozen pick code).

Run right before an NHL SOG pass. It never writes any file.

Checks
  1. NHL schedule (api-web.nhle.com/v1/schedule/<date>, weekly; same completed-game definition as
     check_gaps.py / fetch_blocks.py: gameType == 2 and gameState in OFF/FINAL and gameScheduleState == OK)
     for completed regular-season games dated in [today_PT - lookback_days, today_PT).
     Every such game ID must be present in data/s2026.pkl with both teams and >= 30 skater rows
     (same completeness rule as check_gaps.py). If the NHL API is unreachable, the check fails loud.
  2. shadow/s2026_live.pkl exists and is synced with data/s2026.pkl: same max gameDate and
     row count >= data/s2026.pkl.
  3. data/team_blocks_2026.csv (columns gameId,gameDate,team,blocks) exists, is non-empty, and covers the
     latest completed game date in data/s2026.pkl: every s2026 game on that date has both team rows in blocks.

Exit 0: one line  OK: ...
Exit 1: one line  STALE: <failed check>; <failed check> ...

Usage
  python3 ops/check_freshness.py [--lookback-days 7]
        [--s2026-path PATH] [--live-path PATH] [--blocks-path PATH]   # overrides for testing
        [--today YYYY-MM-DD]                                          # override "today" (PT) for testing
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PT = ZoneInfo("America/Los_Angeles")
WEB = "https://api-web.nhle.com/v1"
UA = {"User-Agent": "Mozilla/5.0"}


class ApiError(Exception):
    pass


def get_json(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status != 200:
                    raise ApiError(f"HTTP {r.status}")
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # network, HTTP, JSON
            last = e
            if i < tries - 1:
                time.sleep(2 * (i + 1))
    raise ApiError(f"{url}: {type(last).__name__}: {last}")


def completed_games(start, today):
    """Completed regular-season games with start <= game date < today. Returns {game_id: date}."""
    out = {}
    d = start
    while d < today:
        j = get_json(f"{WEB}/schedule/{d.isoformat()}")
        if "gameWeek" not in j:
            raise ApiError(f"{WEB}/schedule/{d.isoformat()}: response has no gameWeek")
        for wk in j.get("gameWeek", []):
            wd = wk.get("date", "")
            if not (start.isoformat() <= wd < today.isoformat()):
                continue
            for g in wk.get("games", []):
                if (g.get("gameType") == 2 and g.get("gameState") in ("OFF", "FINAL")
                        and g.get("gameScheduleState") == "OK"):
                    out[int(g["id"])] = wd
        d += dt.timedelta(days=7)
    return out


def load_pickle(path, label, fails):
    import pandas as pd
    if not os.path.exists(path):
        fails.append(f"{label} missing ({path})")
        return None
    try:
        df = pd.read_pickle(path)
    except Exception as e:
        fails.append(f"{label} unreadable ({path}): {type(e).__name__}: {e}")
        return None
    if len(df) == 0:
        fails.append(f"{label} empty ({path})")
        return None
    need = {"gameId", "gameDate", "teamAbbrev"}
    miss = need - set(df.columns)
    if miss:
        fails.append(f"{label} missing columns {sorted(miss)} ({path})")
        return None
    return df


def main():
    ap = argparse.ArgumentParser(description="NHL SOG pre-flight freshness check (read-only)")
    ap.add_argument("--lookback-days", type=int, default=7)
    ap.add_argument("--s2026-path", default=os.path.join(ROOT, "data", "s2026.pkl"))
    ap.add_argument("--live-path", default=os.path.join(ROOT, "shadow", "s2026_live.pkl"))
    ap.add_argument("--blocks-path", default=os.path.join(ROOT, "data", "team_blocks_2026.csv"))
    ap.add_argument("--today", default=None, help="override today's PT date (YYYY-MM-DD), testing only")
    a = ap.parse_args()

    fails = []
    today = dt.date.fromisoformat(a.today) if a.today else dt.datetime.now(PT).date()
    if a.lookback_days < 1:
        print("STALE: --lookback-days must be >= 1")
        return 1
    start = today - dt.timedelta(days=a.lookback_days)

    # 1. schedule vs s2026.pkl
    sched = None
    try:
        sched = completed_games(start, today)
    except ApiError as e:
        fails.append(f"NHL schedule API unreachable, cannot verify completed games ({e})")

    s = load_pickle(a.s2026_path, "data/s2026.pkl", fails)
    s_max = None
    if s is not None:
        s = s.copy()
        s["gameDate"] = s["gameDate"].astype(str).str[:10]
        s["gameId"] = s["gameId"].astype("int64")
        s_max = s["gameDate"].max()
        if sched is not None:
            cov = s.groupby("gameId").agg(n=("teamAbbrev", "size"), teams=("teamAbbrev", "nunique"))
            missing, partial = [], []
            for gid, gd in sorted(sched.items(), key=lambda kv: (kv[1], kv[0])):
                if gid not in cov.index:
                    missing.append(f"{gd} {gid}")
                elif cov.loc[gid, "teams"] < 2 or cov.loc[gid, "n"] < 30:
                    partial.append(f"{gd} {gid} ({cov.loc[gid, 'n']} rows/{cov.loc[gid, 'teams']} teams)")
            if missing:
                fails.append(f"data/s2026.pkl missing {len(missing)} completed game(s) from NHL schedule "
                             f"{start}..{today} (excl.): {', '.join(missing)}")
            if partial:
                fails.append(f"data/s2026.pkl incomplete rows for {len(partial)} completed game(s): {', '.join(partial)}")

    # 2. shadow live sync
    live = load_pickle(a.live_path, "shadow/s2026_live.pkl", fails)
    live_desc = "n/a"
    if live is not None:
        live_max = live["gameDate"].astype(str).str[:10].max()
        live_desc = f"{len(live)} rows thru {live_max}"
        if s is not None:
            if live_max != s_max:
                fails.append(f"shadow/s2026_live.pkl out of sync: max gameDate {live_max} vs data/s2026.pkl {s_max}")
            if len(live) < len(s):
                fails.append(f"shadow/s2026_live.pkl out of sync: {len(live)} rows < data/s2026.pkl {len(s)} rows")

    # 3. team blocks
    blocks_desc = "n/a"
    bp = a.blocks_path
    if not os.path.exists(bp):
        fails.append(f"data/team_blocks_2026.csv missing ({bp})")
    elif os.path.getsize(bp) == 0:
        fails.append(f"data/team_blocks_2026.csv empty ({bp})")
    else:
        import pandas as pd
        try:
            b = pd.read_csv(bp, dtype={"gameDate": str})
        except Exception as e:
            b = None
            fails.append(f"data/team_blocks_2026.csv unreadable ({bp}): {type(e).__name__}: {e}")
        if b is not None:
            miss = {"gameId", "gameDate", "team"} - set(b.columns)
            if miss:
                fails.append(f"data/team_blocks_2026.csv missing columns {sorted(miss)} ({bp})")
            elif len(b) == 0:
                fails.append(f"data/team_blocks_2026.csv has no rows ({bp})")
            else:
                b["gameDate"] = b["gameDate"].astype(str).str[:10]
                b["gameId"] = b["gameId"].astype("int64")
                b_max = b["gameDate"].max()
                blocks_desc = f"{b['gameId'].nunique()} games thru {b_max}"
                if s is not None:
                    if b_max < s_max:
                        fails.append(f"data/team_blocks_2026.csv stale: max gameDate {b_max} < latest completed "
                                     f"game date in data/s2026.pkl {s_max}")
                    latest_ids = set(s.loc[s["gameDate"] == s_max, "gameId"])
                    per = b[b["gameId"].isin(latest_ids)].groupby("gameId")["team"].nunique()
                    uncovered = sorted(g for g in latest_ids if per.get(g, 0) < 2)
                    if uncovered:
                        fails.append(f"data/team_blocks_2026.csv missing team rows for {len(uncovered)} game(s) on "
                                     f"{s_max}: {', '.join(map(str, uncovered))}")

    if fails:
        print("STALE: " + "; ".join(fails))
        return 1
    nsched = "unverified" if sched is None else str(len(sched))
    print(f"OK: NHL SOG inputs fresh for {today} PT: {nsched} completed regular-season games "
          f"{start}..{today} (excl.) all in data/s2026.pkl ({len(s)} rows thru {s_max}); "
          f"shadow/s2026_live.pkl synced ({live_desc}); team_blocks_2026.csv covers {s_max} ({blocks_desc})")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        print(f"STALE: freshness check crashed: {type(e).__name__}: {e}")
        sys.exit(1)

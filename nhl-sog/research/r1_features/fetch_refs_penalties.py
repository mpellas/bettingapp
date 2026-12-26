#!/usr/bin/env python3
"""Incremental NHL referee + penalty collector for Feb 1, 2027 R1 retrain prep (read-only, non-frozen)."""
import argparse
import os
import time
import pandas as pd
import requests

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "refs_penalties_2026.csv")
PKL = os.path.join(BASE, "data", "s2026.pkl")


def fetch_game(gid: int) -> dict:
    rr = requests.get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail", timeout=15)
    rr.raise_for_status()
    gi = rr.json().get("gameInfo", {})
    refs = [r.get("fullName", {}).get("default", "") for r in gi.get("referees", [])]

    ld = requests.get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/landing", timeout=15)
    ld.raise_for_status()
    lj = ld.json()
    home = lj.get("homeTeam", {}).get("abbrev", "")
    away = lj.get("awayTeam", {}).get("abbrev", "")
    gdate = lj.get("gameDate", "")
    pen_home = pen_away = pim_home = pim_away = 0
    for per in lj.get("summary", {}).get("penalties", []):
        for p in per.get("penalties", []):
            tm = p.get("teamAbbrev", {})
            if isinstance(tm, dict):
                tm = tm.get("default", "")
            dur = int(p.get("duration") or 0)
            if tm == home:
                pen_home += 1
                pim_home += dur
            elif tm == away:
                pen_away += 1
                pim_away += dur
    return {
        "gameId": gid,
        "gameDate": gdate,
        "homeTeam": home,
        "awayTeam": away,
        "ref1": refs[0] if len(refs) > 0 else "",
        "ref2": refs[1] if len(refs) > 1 else "",
        "pen_home": pen_home,
        "pen_away": pen_away,
        "pim_home": pim_home,
        "pim_away": pim_away,
        "total_pens": pen_home + pen_away,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Max new games to fetch (0 = all)")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()

    df = pd.read_pickle(PKL)
    gids = sorted(df["gameId"].dropna().astype(int).unique().tolist())
    existing = pd.read_csv(args.out) if os.path.exists(args.out) else pd.DataFrame()
    done = set(existing["gameId"].astype(int).tolist()) if not existing.empty else set()
    todo = [g for g in gids if g not in done]
    if args.limit > 0:
        todo = todo[-args.limit:]

    rows = []
    for gid in todo:
        try:
            rows.append(fetch_game(gid))
        except Exception as e:
            print(f"WARN game {gid}: {e}")
        time.sleep(0.15)

    if rows:
        out_df = pd.concat([existing, pd.DataFrame(rows)], ignore_index=True)
        out_df = out_df.drop_duplicates(subset=["gameId"]).sort_values(["gameDate", "gameId"])
        out_df.to_csv(args.out, index=False)
        print(f"OK: added {len(rows)} games, total {len(out_df)} -> {args.out}")
    else:
        print(f"OK: 0 new games (total {len(existing)})")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Point-in-time NHL EDGE skater zone-time snapshotter for Feb 1, 2027 R1 retrain prep (non-frozen)."""
import argparse
import datetime as dt
import os
import time
import pandas as pd
import requests

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "edge_zones_snapshots.csv")
PKL = os.path.join(BASE, "data", "s2026.pkl")


def fetch_player(pid: int, season: str = "20262027") -> dict | None:
    r = requests.get(f"https://api-web.nhle.com/v1/edge/skater-detail/{pid}/{season}/2", timeout=15)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    j = r.json()
    zt = j.get("zoneTimeDetails") or {}
    if not zt:
        return None
    return {
        "snapshot_date": dt.date.today().isoformat(),
        "playerId": pid,
        "season": season,
        "oz_pct": zt.get("offensiveZonePctg"),
        "oz_ev_pct": zt.get("offensiveZoneEvPctg"),
        "nz_pct": zt.get("neutralZonePctg"),
        "dz_pct": zt.get("defensiveZonePctg"),
        "oz_percentile": zt.get("offensiveZonePercentile"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Max skaters to fetch (0 = all)")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()

    df = pd.read_pickle(PKL)
    pids = sorted(df["playerId"].dropna().astype(int).unique().tolist())
    today = dt.date.today().isoformat()
    existing = pd.read_csv(args.out) if os.path.exists(args.out) else pd.DataFrame()
    done_today = set(
        existing.loc[existing["snapshot_date"] == today, "playerId"].astype(int).tolist()
    ) if not existing.empty else set()
    todo = [p for p in pids if p not in done_today]
    if args.limit > 0:
        todo = todo[:args.limit]

    rows = []
    for pid in todo:
        try:
            row = fetch_player(pid)
            if row:
                rows.append(row)
        except Exception as e:
            print(f"WARN player {pid}: {e}")
        time.sleep(0.15)

    if rows:
        out_df = pd.concat([existing, pd.DataFrame(rows)], ignore_index=True)
        out_df = out_df.drop_duplicates(subset=["snapshot_date", "playerId"])
        out_df.to_csv(args.out, index=False)
        print(f"OK: snapshotted {len(rows)} skaters for {today}, total {len(out_df)} -> {args.out}")
    else:
        print(f"OK: 0 new skaters for {today}")


if __name__ == "__main__":
    main()

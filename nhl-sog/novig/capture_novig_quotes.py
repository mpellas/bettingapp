#!/usr/bin/env python3
"""Read-only live quote capture from Novig's free v3 public catalog API (no keys, no credits, no orders).
Logs live resting bids and take prices (implied probability, American odds, resting liquidity, volume, OI)
to /workspace/nhl-sog/novig/quotes_log.csv without touching post_log.csv or any frozen file.

Usage:
  python3 novig/capture_novig_quotes.py                 # default: NHL SHOTS_ON_GOAL (+ game lines with --gamelines)
  python3 novig/capture_novig_quotes.py --league NFL    # NFL player props + spreads/totals
  python3 novig/capture_novig_quotes.py --league BOTH   # NHL + NFL
  python3 novig/capture_novig_quotes.py --include-live  # include OPEN_INGAME events
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import time
import urllib.request
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "quotes_log.csv")
BASE = "https://api.novig.com/v3/public/catalog"
UA = {"User-Agent": "Mozilla/5.0 (read-only quote capture)", "Accept": "application/json"}

COLS = [
    "captured_utc", "captured_pt", "league", "event_id", "game", "start_pt",
    "event_status", "market_id", "market_type", "player", "line", "side",
    "bid_prob", "bid_qty", "take_prob", "take_american", "take_qty",
    "volume", "open_interest",
]

NFL_PROP_TYPES = {
    "PASSING_YARDS", "RUSHING_YARDS", "RECEIVING_YARDS",
    "PLAYER_PASSING_YARDS", "PLAYER_RUSHING_YARDS", "PLAYER_RECEIVING_YARDS",
    "PASS_YDS", "RUSH_YDS", "REC_YDS",
}


def get_json(url: str, tries: int = 3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def prob_to_american(p):
    if p is None or p <= 0 or p >= 1:
        return ""
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def r4(x):
    return "" if x is None else round(float(x), 4)


def parse_market_rows(m: dict, base: dict, league: str, include_gamelines: bool) -> list[dict]:
    mt = str(m.get("marketType") or "").upper()
    is_nhl_sog = (league == "NHL" and mt == "SHOTS_ON_GOAL")
    is_nfl_prop = (league == "NFL" and (mt in NFL_PROP_TYPES or ("YARD" in mt and "PLAYER" in str(m.get("category", "")).upper()) or mt.endswith("_YARDS")))
    is_gameline = include_gamelines and mt in ("SPREAD", "TOTAL", "MONEY")
    if not (is_nhl_sog or is_nfl_prop or is_gameline):
        return []

    outs = m.get("outcomes") or []
    if len(outs) < 2:
        return []

    # Extract player name for player props
    desc = str(m.get("description") or "")
    strike = m.get("strike")
    player = ""
    if is_nhl_sog or is_nfl_prop:
        player = re.sub(rf"\s+{re.escape(str(strike))}\s+{re.escape(mt)}.*$", "", desc, flags=re.I).strip()
        if player == desc:
            player = desc.split(" - ")[0].strip()

    rows = []
    for i, o in enumerate(outs[:2]):
        other = outs[1 - i]
        side = str(o.get("side") or o.get("name") or "").upper()
        bid = o.get("bid") or {}
        obid = other.get("bid") or {}
        bid_p = float(bid["price"]) if bid.get("price") is not None else None
        bid_q = bid.get("qty")
        # Taking this side fills against the opposite side's best bid: take_p = 1 - opposite_bid_p
        take_p = (1.0 - float(obid["price"])) if obid.get("price") is not None else None
        take_q = obid.get("qty")
        if bid_p is None and take_p is None:
            continue
        rows.append({
            **base,
            "market_id": m.get("marketId", ""),
            "market_type": mt,
            "player": player,
            "line": strike if strike is not None else "",
            "side": side,
            "bid_prob": r4(bid_p),
            "bid_qty": bid_q if bid_q is not None else "",
            "take_prob": r4(take_p),
            "take_american": prob_to_american(take_p),
            "take_qty": take_q if take_q is not None else "",
            "volume": m.get("volume", ""),
            "open_interest": m.get("openInterest", ""),
        })
    return rows


def capture_league(league: str, include_live: bool, include_gamelines: bool, max_events: int = 0) -> tuple[int, list[dict], dict]:
    now_utc = dt.datetime.now(dt.timezone.utc)
    now_pt = now_utc.astimezone(PT)
    ok_status = {"OPEN_PREGAME"} | ({"OPEN_INGAME"} if include_live else set())
    ev_resp = get_json(f"{BASE}/events?league={league}&limit=100")
    events = [
        e for e in (ev_resp.get("items") or [])
        if e.get("status") in ok_status and " @ " in str(e.get("description") or "")
    ]
    if max_events > 0:
        events = events[:max_events]

    all_rows = []
    type_counts = {}
    for e in events:
        eid = e["eventId"]
        start_pt = dt.datetime.fromtimestamp(e["startsTs"] / 1000, PT).isoformat(timespec="minutes") if e.get("startsTs") else ""
        base = {
            "captured_utc": now_utc.isoformat(timespec="seconds"),
            "captured_pt": now_pt.isoformat(timespec="seconds"),
            "league": league,
            "event_id": eid,
            "game": e.get("description", ""),
            "start_pt": start_pt,
            "event_status": e.get("status", ""),
        }
        mkts = get_json(f"{BASE}/markets?event={eid}&limit=5000").get("items") or []
        for m in mkts:
            mt = str(m.get("marketType") or "")
            type_counts[mt] = type_counts.get(mt, 0) + 1
            all_rows.extend(parse_market_rows(m, base, league, include_gamelines))
        time.sleep(0.15)
    return len(events), all_rows, type_counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--league", choices=["NHL", "NFL", "BOTH"], default="NHL")
    ap.add_argument("--include-live", action="store_true")
    ap.add_argument("--gamelines", action="store_true", help="Also log SPREAD/TOTAL/MONEY game lines")
    ap.add_argument("--max-events", type=int, default=0, help="Limit events per league (0 = all)")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    leagues = ["NHL", "NFL"] if args.league == "BOTH" else [args.league]
    total_rows = []
    for lg in leagues:
        n_ev, rows, tcounts = capture_league(lg, args.include_live, args.gamelines, args.max_events)
        print(f"[{lg}] events={n_ev}, captured_quote_rows={len(rows)}, market_types={dict(sorted(tcounts.items(), key=lambda kv: -kv[1])[:10])}")
        total_rows.extend(rows)

    if total_rows:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        write_header = not os.path.exists(args.out) or os.path.getsize(args.out) == 0
        with open(args.out, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            if write_header:
                w.writeheader()
            w.writerows(total_rows)
        print(f"Appended {len(total_rows)} quote rows -> {args.out}")
    else:
        print("No matching live quote rows available right now.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Independent Tester2 rebuild of the Nov 30, 2026 BetProps vs OddsPapi vs DK check.

Reads BetProps raw JSON (not Tester1's compare.py), OddsPapi tick history,
DK D-window captures, OddsPapi fixtures, and the NHL.com schedule saved
beside this script. Writes CSVs and prints the claim-by-claim result.

Paper only. No Odds API / OddsPapi / Fliff calls.
"""
from __future__ import annotations

import csv
import json
import math
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

PT = ZoneInfo("America/Los_Angeles")
OUT = Path("/workspace/tester2-review/betprops_xcheck_20261201")
BP_ROOT = Path("/workspace/tester1-review/betprops_20261129/raw")
PIN_DIR = Path("/workspace/nhl-sog/oddspapi_test/betprops_xcheck_20261130")
TICKS = PIN_DIR / "pinnacle_sog_ticks.csv"
SNAP = PIN_DIR / "pinnacle_sog_snapshots_1245_and_1545_pt.csv"
FIXTURES = Path("/workspace/nhl-sog/oddspapi_test/03_fixtures_nov25-dec1.json")
NHL_SCHED = OUT / "nhl_schedule_2026-11-30.json"
DK_GLOB = "/workspace/nhl-sog/picks/20261130_D_[0-9][0-9][0-9][0-9].csv"
SNAPS = ("20261130_1246", "20261130_1550")


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    t = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return t.lower().replace(".", "").replace("'", "").strip()


def dec_to_amer(d):
    if d is None or (isinstance(d, float) and math.isnan(d)):
        return None
    d = float(d)
    if d <= 1.0:
        return None
    if d >= 2.0:
        return int(round((d - 1.0) * 100))
    return int(round(-100.0 / (d - 1.0)))


def parse_pt(s):
    """Parse '2026-11-30 12:46:36 PT' or ISO / 'YYYY-MM-DD HH:MM:SS PT'."""
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    s = str(s).strip().replace(" PT", "")
    if s.endswith("Z"):
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(PT)
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT)


def from_unix(ts):
    return datetime.fromtimestamp(float(ts), PT)


def amer_eq(a, b):
    if a is None or b is None:
        return False
    return int(a) == int(b)


# ---------------------------------------------------------------------------
# BetProps raw JSON -> shot rows (skott only)
# ---------------------------------------------------------------------------
def load_betprops(snap):
    rows = []
    dk_priced = 0
    dk_slots = 0
    books_priced = Counter()
    for path in sorted((BP_ROOT / snap).glob("*.json")):
        raw = json.loads(path.read_text())
        md = raw["match_data"][0]
        source_at = from_unix(raw["source_at"])
        game = f"{md['away_name']} @ {md['home_name']}"
        for pl in md.get("players") or []:
            skott = (pl.get("props") or {}).get("skott") or {}
            for line_obj in skott.get("all_lines") or []:
                line = float(line_obj["line"])
                by = line_obj.get("by_bookie") or {}
                for book, odds in by.items():
                    over = odds.get("over")
                    under = odds.get("under")
                    if book.lower() == "draftkings":
                        dk_slots += 1
                        if over or under:
                            dk_priced += 1
                    if not over and not under:
                        continue
                    over_f = float(over) if over else None
                    under_f = float(under) if under else None
                    # treat placeholder 1.0 as missing
                    if over_f is not None and over_f <= 1.0:
                        over_f = None
                    if under_f is not None and under_f <= 1.0:
                        under_f = None
                    if over_f is None and under_f is None:
                        continue
                    books_priced[book] += 1
                    rows.append(
                        {
                            "snap": snap,
                            "source_at_pt": source_at.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + " PT",
                            "source_at": source_at,
                            "game_file": path.name,
                            "game": game,
                            "home": md["home_name"],
                            "away": md["away_name"],
                            "player": pl["name"],
                            "team": pl.get("team_acronym"),
                            "line": line,
                            "book": book,
                            "over_dec": over_f,
                            "under_dec": under_f,
                            "over_amer": dec_to_amer(over_f),
                            "under_amer": dec_to_amer(under_f),
                            "k": norm_name(pl["name"]),
                        }
                    )
    return pd.DataFrame(rows), {"dk_slots": dk_slots, "dk_priced": dk_priced, "books_priced": dict(books_priced)}


bp = {}
bp_meta = {}
for snap in SNAPS:
    bp[snap], bp_meta[snap] = load_betprops(snap)

# ---------------------------------------------------------------------------
# OddsPapi ticks: last active price at or before a PT instant
# ---------------------------------------------------------------------------
ticks = pd.read_csv(TICKS)
ticks["k"] = ticks["player"].map(norm_name)
ticks["line"] = ticks["line"].astype(float)
ticks["ts"] = ticks["timestamp_pt"].map(parse_pt)
ticks.loc[ticks["player"].isna() | (ticks["player"].astype(str).str.strip() == ""), "k"] = ""


def pin_price_at(k, line, side, when):
    """Last *active* tick at or before `when` for (player-key, line, side)."""
    sub = ticks[
        (ticks["k"] == k)
        & (ticks["line"] == float(line))
        & (ticks["side"].str.lower() == side)
        & (ticks["ts"] <= when)
        & (ticks["active"] == True)  # noqa: E712
    ]
    if sub.empty:
        return None
    row = sub.sort_values("ts").iloc[-1]
    return {
        "price_dec": float(row["price_dec"]),
        "price_amer": int(row["price_amer"]) if pd.notna(row["price_amer"]) else dec_to_amer(row["price_dec"]),
        "timestamp_pt": row["timestamp_pt"],
        "player": row["player"],
        "team_abbr": row["team_abbr"],
    }


def next_tick_after(k, line, side, when):
    sub = ticks[
        (ticks["k"] == k)
        & (ticks["line"] == float(line))
        & (ticks["side"].str.lower() == side)
        & (ticks["ts"] > when)
        & (ticks["active"] == True)  # noqa: E712
    ]
    if sub.empty:
        return None
    row = sub.sort_values("ts").iloc[0]
    return {
        "price_dec": float(row["price_dec"]),
        "price_amer": int(row["price_amer"]) if pd.notna(row["price_amer"]) else dec_to_amer(row["price_dec"]),
        "timestamp_pt": row["timestamp_pt"],
    }


# ---------------------------------------------------------------------------
# Claim 1: Pinnacle price accuracy at each BetProps source_at
# ---------------------------------------------------------------------------
pin_cmp = []
for snap in SNAPS:
    pin_rows = bp[snap][bp[snap]["book"].str.lower() == "pinnacle"].copy()
    # one row per player-line (already is)
    for _, r in pin_rows.iterrows():
        when = r["source_at"]
        rec = {
            "snap": snap,
            "source_at_pt": r["source_at_pt"],
            "game": r["game"],
            "player": r["player"],
            "team": r["team"],
            "line": r["line"],
            "bp_over_dec": r["over_dec"],
            "bp_under_dec": r["under_dec"],
            "bp_over_amer": r["over_amer"],
            "bp_under_amer": r["under_amer"],
        }
        for side in ("over", "under"):
            hit = pin_price_at(r["k"], r["line"], side, when)
            nxt = next_tick_after(r["k"], r["line"], side, when)
            rec[f"pin_{side}_dec"] = hit["price_dec"] if hit else None
            rec[f"pin_{side}_amer"] = hit["price_amer"] if hit else None
            rec[f"pin_{side}_ts_pt"] = hit["timestamp_pt"] if hit else None
            rec[f"next_{side}_dec"] = nxt["price_dec"] if nxt else None
            rec[f"next_{side}_amer"] = nxt["price_amer"] if nxt else None
            rec[f"next_{side}_ts_pt"] = nxt["timestamp_pt"] if nxt else None
        rec["over_amer_match"] = amer_eq(rec["bp_over_amer"], rec["pin_over_amer"])
        rec["under_amer_match"] = amer_eq(rec["bp_under_amer"], rec["pin_under_amer"])
        rec["amer_match"] = rec["over_amer_match"] and rec["under_amer_match"]
        rec["over_dec_diff"] = (
            None
            if rec["bp_over_dec"] is None or rec["pin_over_dec"] is None
            else round(float(rec["bp_over_dec"]) - float(rec["pin_over_dec"]), 4)
        )
        rec["under_dec_diff"] = (
            None
            if rec["bp_under_dec"] is None or rec["pin_under_dec"] is None
            else round(float(rec["bp_under_dec"]) - float(rec["pin_under_dec"]), 4)
        )
        rec["stale"] = not rec["amer_match"]
        pin_cmp.append(rec)

pin_df = pd.DataFrame(pin_cmp)
pin_out = pin_df.drop(columns=["source_at"] if "source_at" in pin_df.columns else [])
pin_out.to_csv(OUT / "pinnacle_price_xcheck.csv", index=False)

# ---------------------------------------------------------------------------
# Claim 2: coverage
# ---------------------------------------------------------------------------
dk_files = sorted(Path("/workspace/nhl-sog/picks").glob("20261130_D_[0-9][0-9][0-9][0-9].csv"))
dk = pd.concat([pd.read_csv(f).assign(pass_=f.stem.split("_")[-1]) for f in dk_files], ignore_index=True)
dk["k"] = dk["player"].map(norm_name)
dk["line"] = dk["line"].astype(float)
dk_u = dk.drop_duplicates(["k", "line"]).copy()

snap_csv = pd.read_csv(SNAP)
snap_csv["k"] = snap_csv["player"].map(norm_name)
snap_csv["line"] = snap_csv["line"].astype(float)
snap_csv.loc[
    snap_csv["player"].isna() | (snap_csv["player"].astype(str).str.strip() == ""),
    "k",
] = ""
pin_named = snap_csv[snap_csv["k"] != ""].drop_duplicates(["k", "line"])

coverage_rows = []
for _, r in dk_u.iterrows():
    rec = {
        "player": r["player"],
        "line": r["line"],
        "game": r["game"],
        "pass_": r["pass_"],
        "dk_over": r["over"],
        "dk_under": r["under"],
    }
    pin_hit = pin_named[(pin_named["k"] == r["k"]) & (pin_named["line"] == r["line"])]
    rec["on_oddspapi_pinnacle"] = len(pin_hit) > 0
    rec["oddspapi_had_1245_price"] = bool(pin_hit["has_1245pm_over"].any()) if len(pin_hit) else False
    for snap in SNAPS:
        b = bp[snap]
        hit = b[(b["k"] == r["k"]) & (b["line"] == r["line"])]
        rec[f"on_betprops_{snap}"] = len(hit) > 0
        rec[f"betprops_has_pinnacle_{snap}"] = bool(
            (hit["book"].str.lower() == "pinnacle").any()
        ) if len(hit) else False
    coverage_rows.append(rec)

cov = pd.DataFrame(coverage_rows)
cov.to_csv(OUT / "dk_coverage_xcheck.csv", index=False)

# ---------------------------------------------------------------------------
# Claim 3: label bug
# ---------------------------------------------------------------------------
nhl = json.loads(NHL_SCHED.read_text())
nhl_games = []
for gw in nhl["gameWeek"]:
    if gw["date"] != "2026-11-30":
        continue
    for g in gw["games"]:
        away, home = g["awayTeam"], g["homeTeam"]
        def nm(t):
            common = t.get("commonName", {})
            if isinstance(common, dict):
                common = common.get("default")
            place = t.get("placeName", {})
            if isinstance(place, dict):
                place = place.get("default")
            return f"{place} {common}".strip()

        nhl_games.append(
            {
                "start_utc": g["startTimeUTC"],
                "venue": g.get("venue", {}).get("default") if isinstance(g.get("venue"), dict) else g.get("venue"),
                "nhl_away_abbr": away["abbrev"],
                "nhl_home_abbr": home["abbrev"],
                "nhl_away": nm(away),
                "nhl_home": nm(home),
            }
        )

fix_body = json.loads(FIXTURES.read_text())["body"]
fix_ids = [
    "id1500023472909712",
    "id1500023472909702",
    "id1500023472909704",
    "id1500023472909706",
    "id1500023472909708",
    "id1500023472909710",
]
fix_by = {x["fixtureId"]: x for x in fix_body}

# CSV labels
csv_games = (
    pd.read_csv(SNAP)[
        ["fixture_id", "game", "away", "home", "away_abbr", "home_abbr", "start_time_utc"]
    ]
    .drop_duplicates()
)

# hist JSON has no participant/home/away — confirm
hist_has_labels = []
for p in sorted((PIN_DIR / "raw").glob("hist_*.json")):
    raw = json.loads(p.read_text())
    body = raw.get("body") or {}
    keys = set(body.keys()) if isinstance(body, dict) else set()
    blob = json.dumps(body)
    hist_has_labels.append(
        {
            "file": p.name,
            "body_keys": ",".join(sorted(keys)),
            "has_participant1": "participant1" in blob,
            "has_home_field": '"home"' in blob or "homeTeam" in blob or "home_abbr" in blob,
        }
    )

label_rows = []
for fid in fix_ids:
    fx = fix_by[fid]
    csv_row = csv_games[csv_games["fixture_id"] == fid].iloc[0]
    # join NHL by start time (exact UTC match, Z vs +00:00)
    start = fx["startTime"].replace(".000Z", "+00:00").replace("Z", "+00:00")
    # nhl start is 2026-11-30T18:00:00Z
    nhl_match = None
    for ng in nhl_games:
        a = ng["start_utc"].replace("Z", "+00:00")
        b = fx["startTime"].replace(".000Z", "+00:00").replace("Z", "+00:00")
        # also match by p1 being nhl home (we'll report both)
        if a == b or a.replace("+00:00", "Z") == fx["startTime"].replace(".000Z", "Z"):
            # start times can collide (two 00:00Z, two 00:30Z). also match abbr.
            if fx["participant1Abbr"] in (ng["nhl_home_abbr"], ng["nhl_away_abbr"]) or fx[
                "participant2Abbr"
            ] in (ng["nhl_home_abbr"], ng["nhl_away_abbr"]):
                # prefer exact team pair
                pair = {fx["participant1Abbr"].replace("TB", "TBL").replace("SJ", "SJS").replace("NJ", "NJD"),
                        fx["participant2Abbr"].replace("TB", "TBL").replace("SJ", "SJS").replace("NJ", "NJD")}
                nhl_pair = {ng["nhl_home_abbr"], ng["nhl_away_abbr"]}
                # NSH/OTT etc should match directly
                if fx["participant1Abbr"] in nhl_pair and fx["participant2Abbr"] in nhl_pair:
                    nhl_match = ng
                    break
                if nhl_match is None:
                    nhl_match = ng
    p1, p2 = fx["participant1Abbr"], fx["participant2Abbr"]
    reversed_vs_nhl = None
    p1_is_nhl_home = None
    if nhl_match:
        p1_is_nhl_home = p1 == nhl_match["nhl_home_abbr"]
        p2_is_nhl_away = p2 == nhl_match["nhl_away_abbr"]
        # CSV wrote participant1 as away, participant2 as home
        csv_treats_p1_as_away = csv_row["away_abbr"] == p1 and csv_row["home_abbr"] == p2
        reversed_vs_nhl = csv_row["away_abbr"] == nhl_match["nhl_home_abbr"] and csv_row[
            "home_abbr"
        ] == nhl_match["nhl_away_abbr"]
    label_rows.append(
        {
            "fixture_id": fid,
            "csv_game": csv_row["game"],
            "csv_away_abbr": csv_row["away_abbr"],
            "csv_home_abbr": csv_row["home_abbr"],
            "oddspapi_participant1_abbr": p1,
            "oddspapi_participant2_abbr": p2,
            "oddspapi_participant1_name": fx["participant1Name"],
            "oddspapi_participant2_name": fx["participant2Name"],
            "nhl_away_abbr": nhl_match["nhl_away_abbr"] if nhl_match else None,
            "nhl_home_abbr": nhl_match["nhl_home_abbr"] if nhl_match else None,
            "nhl_venue": nhl_match["venue"] if nhl_match else None,
            "nhl_start_utc": nhl_match["start_utc"] if nhl_match else None,
            "participant1_is_nhl_home": p1_is_nhl_home,
            "csv_labels_reversed_vs_nhl": reversed_vs_nhl,
        }
    )

lab = pd.DataFrame(label_rows)
lab.to_csv(OUT / "label_bug_xcheck.csv", index=False)

# player team vs game home/away: sample that team fields still look right
# (player team is not swapped just because game label is)
team_ok_examples = snap_csv[snap_csv["k"] != ""][
    ["player", "team", "team_abbr", "game", "away_abbr", "home_abbr"]
].drop_duplicates(["player", "team_abbr", "game"])

# ---------------------------------------------------------------------------
# Print report
# ---------------------------------------------------------------------------
lines = []
def p(s=""):
    lines.append(s)
    print(s)

p("=== Tester2 independent BetProps xcheck (Nov 30, 2026) ===")
p("Paper only. Times are Pacific.")
p()

p("CLAIM 1 — Pinnacle prices at BetProps source_at (from tick history)")
for snap in SNAPS:
    sub = pin_df[pin_df["snap"] == snap]
    n = len(sub)
    n_match = int(sub["amer_match"].sum())
    p(f"  {snap}: {n_match} of {n} American-odds exact vs last active Pinnacle tick at or before source_at")
    for _, r in sub.iterrows():
        flag = "MATCH" if r["amer_match"] else "STALE/MISMATCH"
        dec_note = ""
        diffs = []
        if r["over_dec_diff"] not in (0, 0.0, None) and not (isinstance(r["over_dec_diff"], float) and math.isnan(r["over_dec_diff"])):
            diffs.append(f"over dec {r['bp_over_dec']} vs {r['pin_over_dec']} (diff {r['over_dec_diff']})")
        if r["under_dec_diff"] not in (0, 0.0, None) and not (isinstance(r["under_dec_diff"], float) and math.isnan(r["under_dec_diff"])):
            diffs.append(f"under dec {r['bp_under_dec']} vs {r['pin_under_dec']} (diff {r['under_dec_diff']})")
        if diffs and r["amer_match"]:
            dec_note = " (American still exact; " + "; ".join(diffs) + ")"
        p(
            f"    {flag} {r['player']} {r['line']}: BP {r['bp_over_amer']}/{r['bp_under_amer']} "
            f"vs Pin {r['pin_over_amer']}/{r['pin_under_amer']} "
            f"(pin tick {r['pin_over_ts_pt']}){dec_note}"
        )
        if not r["amer_match"]:
            p(
                f"      last move before snap already in pin tick above; "
                f"BP still showed the prior price. next pin tick after fetch: "
                f"{r['next_over_ts_pt']} {r['next_over_amer']}/{r['next_under_amer']}"
            )
p()

p("CLAIM 2 — coverage")
for snap in SNAPS:
    b = bp[snap]
    pl = b.drop_duplicates(["k", "line"])
    pin_pl = b[b["book"].str.lower() == "pinnacle"].drop_duplicates(["k", "line"])
    p(
        f"  BetProps {snap}: {len(pl)} player-lines, {len(pin_pl)} with a priced Pinnacle line; "
        f"priced books={bp_meta[snap]['books_priced']}; "
        f"draftkings key present on {bp_meta[snap]['dk_slots']} skott slots, priced DK lines={bp_meta[snap]['dk_priced']}"
    )
p(f"  DK D-window captures ({', '.join(f.stem for f in dk_files)}): {len(dk_u)} unique player-lines")
n_bp_1246 = int(cov["on_betprops_20261130_1246"].sum())
n_bp_1550 = int(cov["on_betprops_20261130_1550"].sum())
n_bp_either = int((cov["on_betprops_20261130_1246"] | cov["on_betprops_20261130_1550"]).sum())
n_pin = int(cov["on_oddspapi_pinnacle"].sum())
n_pin_1245 = int(cov["oddspapi_had_1245_price"].sum())
p(f"  DK player-lines also on BetProps 12:46: {n_bp_1246} of {len(dk_u)}")
p(f"  DK player-lines also on BetProps 15:50: {n_bp_1550} of {len(dk_u)}")
p(f"  DK player-lines also on BetProps either snapshot: {n_bp_either} of {len(dk_u)}")
p(f"  DK player-lines on OddsPapi Pinnacle (same player+line): {n_pin} of {len(dk_u)}")
p(f"  ... of those, had a 12:45 PM PT Pinnacle price: {n_pin_1245}")
p("  DK on BetProps:")
for _, r in cov[cov["on_betprops_20261130_1246"] | cov["on_betprops_20261130_1550"]].iterrows():
    p(f"    {r['player']} {r['line']} ({r['game']}) pinnacle_on_BP={r['betprops_has_pinnacle_20261130_1246']}")
p()

p("CLAIM 3 — OddsPapi home/away labels")
p("  Historical-odds raw JSON body keys are only fixtureId + bookmakers (no participant/home/away).")
p("  Game labels in the CSV come from 03_fixtures_nov25-dec1.json via Yinzer's build step,")
p("  which wrote 'participant1 at participant2' and called that 'away at home'.")
p("  NHL.com 2026-11-30 schedule (venues confirm home):")
for _, r in lab.iterrows():
    p(
        f"    CSV '{r['csv_game']}' ({r['csv_away_abbr']} at {r['csv_home_abbr']}) | "
        f"OddsPapi p1={r['oddspapi_participant1_abbr']} p2={r['oddspapi_participant2_abbr']} | "
        f"NHL {r['nhl_away_abbr']} at {r['nhl_home_abbr']} ({r['nhl_venue']}) | "
        f"p1_is_nhl_home={r['participant1_is_nhl_home']} reversed={r['csv_labels_reversed_vs_nhl']}"
    )
p(
    f"  All {int(lab['csv_labels_reversed_vs_nhl'].sum())} of {len(lab)} CSV game labels are reversed vs NHL.com."
)
p("  Source: Yinzer's CSV-building assumption (participant1=away), not the hist JSON and")
p("  not an explicit home/away flag in OddsPapi (there isn't one). In the fixtures file,")
p("  participant1 is the NHL home team on all 6 games. Earlier 04/05 test files named")
p("  games as away@home (participant2@participant1), which matched NHL.com.")
p("  Affected: game, away, home, away_abbr, home_abbr. Not affected: player, team,")
p("  team_abbr, or over/under side. A home/away tag derived from those game columns")
p("  would also be wrong.")
p()
p("Files written beside this script: pinnacle_price_xcheck.csv, dk_coverage_xcheck.csv,")
p("label_bug_xcheck.csv, nhl_schedule_2026-11-30.json.")
p("Paper only.")

(OUT / "rebuild_report.txt").write_text("\n".join(lines) + "\n")

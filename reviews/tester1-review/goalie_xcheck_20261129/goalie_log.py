#!/usr/bin/env python3
"""Standalone NHL starting-goalie confirmation logger (Tester2, paper only).

Snapshots Daily Faceoff and GameDay Tweets projections/confirmations, then
resolves actual starters from the NHL web API boxscore once games are final.

Nothing in nhl-sog or any frozen file is read or written. No logins, keys,
or paid sources. Stdlib only.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
TIMEOUT_SEC = 30

DFO_URL = "https://www.dailyfaceoff.com/starting-goalies/{date}"
GDT_URL = "https://www.gamedaytweets.com/goalies?date={date}"
NHL_SCHED_URL = "https://api-web.nhle.com/v1/schedule/{date}"
NHL_BOX_URL = "https://api-web.nhle.com/v1/gamecenter/{game_id}/boxscore"
NHL_PLAYER_URL = "https://api-web.nhle.com/v1/player/{player_id}/landing"

HERE = Path(__file__).resolve().parent
LOG_COLUMNS = [
    "snapshot_time_pt",
    "game_date",
    "game_id",
    "start_time_pt",
    "team",
    "source",
    "goalie",
    "status",
    "confirm_time_pt",
    "confirm_source",
    "minutes_before_start",
]
ACTUAL_COLUMNS = ["game_id", "team", "actual_starter"]
FINAL_STATES = {"OFF", "FINAL"}

# Official NHL abbreviations plus names/aliases used by DFO and GDT.
# Utah rebranded to Mammoth; keep Hockey Club as an alias.
TEAM_ALIASES: dict[str, list[str]] = {
    "ANA": ["Anaheim Ducks", "Anaheim", "Ducks"],
    "BOS": ["Boston Bruins", "Boston", "Bruins"],
    "BUF": ["Buffalo Sabres", "Buffalo", "Sabres"],
    "CAR": ["Carolina Hurricanes", "Carolina", "Hurricanes"],
    "CBJ": ["Columbus Blue Jackets", "Columbus", "Blue Jackets"],
    "CGY": ["Calgary Flames", "Calgary", "Flames"],
    "CHI": ["Chicago Blackhawks", "Chicago", "Blackhawks"],
    "COL": ["Colorado Avalanche", "Colorado", "Avalanche", "Avs"],
    "DAL": ["Dallas Stars", "Dallas", "Stars"],
    "DET": ["Detroit Red Wings", "Detroit", "Red Wings"],
    "EDM": ["Edmonton Oilers", "Edmonton", "Oilers"],
    "FLA": ["Florida Panthers", "Florida", "Panthers"],
    "LAK": ["Los Angeles Kings", "Los Angeles", "LA Kings", "Kings", "LA"],
    "MIN": ["Minnesota Wild", "Minnesota", "Wild"],
    "MTL": [
        "Montréal Canadiens",
        "Montreal Canadiens",
        "Montréal",
        "Montreal",
        "Canadiens",
        "Habs",
    ],
    "NJD": ["New Jersey Devils", "New Jersey", "Devils", "NJ"],
    "NSH": ["Nashville Predators", "Nashville", "Predators", "Preds"],
    "NYI": ["New York Islanders", "NY Islanders", "Islanders"],
    "NYR": ["New York Rangers", "NY Rangers", "Rangers"],
    "OTT": ["Ottawa Senators", "Ottawa", "Senators", "Sens"],
    "PHI": ["Philadelphia Flyers", "Philadelphia", "Flyers"],
    "PIT": ["Pittsburgh Penguins", "Pittsburgh", "Penguins", "Pens"],
    "SEA": ["Seattle Kraken", "Seattle", "Kraken"],
    "SJS": ["San Jose Sharks", "San Jose", "Sharks", "SJ"],
    "STL": ["St. Louis Blues", "St Louis Blues", "St. Louis", "St Louis", "Blues"],
    "TBL": ["Tampa Bay Lightning", "Tampa Bay", "Lightning", "Bolts", "TB"],
    "TOR": ["Toronto Maple Leafs", "Toronto", "Maple Leafs", "Leafs"],
    "UTA": [
        "Utah Mammoth",
        "Utah Hockey Club",
        "Utah",
        "Mammoth",
        "Hockey Club",
    ],
    "VAN": ["Vancouver Canucks", "Vancouver", "Canucks"],
    "VGK": ["Vegas Golden Knights", "Vegas", "Golden Knights", "Knights"],
    "WPG": ["Winnipeg Jets", "Winnipeg", "Jets"],
    "WSH": ["Washington Capitals", "Washington", "Capitals", "Caps"],
}


# ---------------------------------------------------------------------------
# Time and name helpers
# ---------------------------------------------------------------------------

def now_pt() -> datetime:
    return datetime.now(PT)


def fmt_pt(dt: datetime | None) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT).strftime("%Y-%m-%d %H:%M:%S PT")


def parse_pt(s: str) -> datetime | None:
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S PT", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(s.replace(" PT", ""), fmt.replace(" PT", ""))
            return dt.replace(tzinfo=PT)
        except ValueError:
            pass
    return None


def parse_iso_to_pt(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    # dateGmt sometimes uses .000Z already handled; also allow no tz
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(PT)


def fold(text: str) -> str:
    """Lowercase, strip accents, collapse punctuation for name/team matching."""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    stripped = stripped.replace("ø", "o").replace("Ø", "o")
    stripped = stripped.lower()
    stripped = re.sub(r"[^a-z0-9]+", " ", stripped)
    return re.sub(r"\s+", " ", stripped).strip()


def last_name(full: str) -> str:
    parts = fold(full).split()
    if not parts:
        return ""
    # Drop a trailing Jr/Sr/III so "Name Jr" still matches "Name"
    if parts[-1] in {"jr", "sr", "ii", "iii", "iv"} and len(parts) > 1:
        return parts[-2]
    return parts[-1]


def names_match(a: str, b: str) -> bool:
    """True if two goalie labels refer to the same person."""
    if not a or not b:
        return False
    fa, fb = fold(a), fold(b)
    if fa == fb:
        return True
    la, lb = last_name(a), last_name(b)
    if not la or la != lb:
        return False
    # Same last name: accept if one is an initial form ("F. Gustavsson")
    # or one last-name-only label, or first initials match.
    pa, pb = fa.split(), fb.split()
    if len(pa) == 1 or len(pb) == 1:
        return True
    ia, ib = pa[0].rstrip("."), pb[0].rstrip(".")
    return ia[0] == ib[0]


def visible_text(block: str) -> str:
    text = unescape(re.sub(r"<[^>]+>", " ", block or ""))
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------
# Team / schedule matching
# ---------------------------------------------------------------------------

def _alias_index() -> dict[str, str]:
    idx: dict[str, str] = {}
    for abbrev, aliases in TEAM_ALIASES.items():
        idx[fold(abbrev)] = abbrev
        for alias in aliases:
            idx[fold(alias)] = abbrev
    return idx


ALIAS_INDEX = _alias_index()


def team_abbrev(label: str) -> str:
    if not label:
        return ""
    folded = fold(label)
    if folded in ALIAS_INDEX:
        return ALIAS_INDEX[folded]
    # Try the last word(s) for "the Chicago Blackhawks"
    parts = folded.split()
    for n in range(1, min(4, len(parts) + 1)):
        cand = " ".join(parts[-n:])
        if cand in ALIAS_INDEX:
            return ALIAS_INDEX[cand]
    return ""


def toi_seconds(toi: str) -> int:
    if not toi:
        return 0
    parts = [p for p in toi.strip().split(":") if p != ""]
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return 0
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    return nums[0] if nums else 0


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        return resp.read()


def fetch_text(url: str) -> str:
    raw = fetch(url)
    return raw.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Daily Faceoff
# ---------------------------------------------------------------------------

def extract_next_data(html: str) -> dict[str, Any]:
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not m:
        raise ValueError("Daily Faceoff page has no __NEXT_DATA__ JSON")
    return json.loads(m.group(1))


def parse_dfo(html: str, expected_date: str) -> tuple[list[dict[str, Any]], dict]:
    next_data = extract_next_data(html)
    page = next_data.get("props", {}).get("pageProps", {})
    games = page.get("data") or []
    page_date = page.get("date") or expected_date
    rows: list[dict[str, Any]] = []
    for game in games:
        game_date = game.get("date") or page_date
        start = parse_iso_to_pt(game.get("dateGmt"))
        for side in ("away", "home"):
            abbrev = team_abbrev(game.get(f"{side}TeamAbbreviation") or "") or team_abbrev(
                game.get(f"{side}TeamName") or ""
            )
            strength = game.get(f"{side}NewsStrengthName")
            status = (strength or "").strip() or "Unconfirmed"
            confirm_dt = parse_iso_to_pt(game.get(f"{side}NewsCreatedAt"))
            confirm_src = (game.get(f"{side}NewsSourceName") or "").strip()
            goalie = (game.get(f"{side}GoalieName") or "").strip()
            rows.append(
                {
                    "game_date": game_date,
                    "start_dt": start,
                    "team": abbrev,
                    "opp": team_abbrev(
                        game.get(f"{'home' if side == 'away' else 'away'}TeamAbbreviation")
                        or game.get(f"{'home' if side == 'away' else 'away'}TeamName")
                        or ""
                    ),
                    "side": side,
                    "source": "dailyfaceoff",
                    "goalie": goalie,
                    "status": status,
                    "confirm_dt": confirm_dt,
                    "confirm_source": confirm_src if status.lower() != "unconfirmed" else "",
                    "raw": game,
                }
            )
    return rows, next_data


# ---------------------------------------------------------------------------
# GameDay Tweets
# ---------------------------------------------------------------------------

def _parse_gdt_column(col_html: str) -> dict[str, Any]:
    guess = re.search(
        r"Our\s*<i>\s*Guess\s*</i>\s*:\s*<strong>([^<]+)</strong>\s*(?:\(([^)]+)\))?",
        col_html,
        re.I,
    )
    tweet_m = re.search(
        r'<blockquote class="tweet">([\s\S]*?)</blockquote>', col_html
    )
    handle = ""
    tweet_text = ""
    tweet_date = ""
    if tweet_m:
        tweet_html = tweet_m.group(1)
        hm = re.search(r'class="handle"[^>]*>@?([^<]+)', tweet_html)
        handle = (hm.group(1).strip() if hm else "")
        tweet_text = visible_text(tweet_html)
        dm = re.search(
            r'<a[^>]+href="https?://(?:x|twitter)\.com/[^"]+"[^>]*>\s*([^<]+)</a>',
            tweet_html,
        )
        if dm:
            tweet_date = dm.group(1).strip()
    return {
        "guess_name": guess.group(1).strip() if guess else "",
        "guess_label": (guess.group(2) or "").strip() if guess else "",
        "handle": handle,
        "tweet_text": tweet_text,
        "tweet_date": tweet_date,
    }


def parse_gdt(html: str, expected_date: str) -> list[dict[str, Any]]:
    starts = [m.start() for m in re.finditer(r'<h1 class="text-3xl', html)]
    rows: list[dict[str, Any]] = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(html)
        block = html[start:end]
        h1_m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", block)
        if not h1_m:
            continue
        spans = re.findall(r"<span[^>]*>([\s\S]*?)</span>", h1_m.group(1))
        names = [visible_text(s) for s in spans if visible_text(s) and visible_text(s) != "@"]
        if len(names) < 2:
            continue
        away_ab, home_ab = team_abbrev(names[0]), team_abbrev(names[1])
        time_m = re.search(r'<div class="text-base[^"]*">\s*([^<]+)</div>', block)
        # GDT prints Eastern clock times; used only as a fallback if NHL schedule misses.
        start_dt = _parse_gdt_et_time(expected_date, time_m.group(1) if time_m else "")
        inner_m = re.search(r'<div class="text-2xl[\s\S]*?>([\s\S]*)$', block)
        inner = inner_m.group(1) if inner_m else ""
        away_col = re.search(
            r'<div class="flex flex-col space-y-2 w-full justify-start items-end">([\s\S]*?)</div>',
            inner,
        )
        home_col = re.search(
            r'<div class="flex flex-col space-y-2 w-full justify-start items-start">([\s\S]*?)</div>',
            inner,
        )
        for side, abbrev, opp, col in (
            ("away", away_ab, home_ab, away_col.group(1) if away_col else ""),
            ("home", home_ab, away_ab, home_col.group(1) if home_col else ""),
        ):
            parsed = _parse_gdt_column(col)
            rows.append(
                {
                    "game_date": expected_date,
                    "start_dt": start_dt,
                    "team": abbrev,
                    "opp": opp,
                    "side": side,
                    "source": "gamedaytweets",
                    "goalie": parsed["guess_name"],
                    "status": (
                        f"Guess: {parsed['guess_label']}" if parsed["guess_name"] else ""
                    ),
                    "confirm_dt": None,
                    "confirm_source": "",
                    "tweet": parsed,
                    "raw": parsed,
                }
            )
    return rows


def _parse_gdt_et_time(game_date: str, stamp: str) -> datetime | None:
    """Parse '1:00 pm (ET)' on the slate date into PT. Fallback only."""
    if not stamp:
        return None
    m = re.search(r"(\d{1,2}:\d{2}\s*[ap]m)", stamp, re.I)
    if not m:
        return None
    try:
        et = datetime.strptime(
            f"{game_date} {m.group(1).upper().replace(' ', '')}",
            "%Y-%m-%d %I:%M%p",
        ).replace(tzinfo=ZoneInfo("America/New_York"))
        return et.astimezone(PT)
    except ValueError:
        try:
            et = datetime.strptime(
                f"{game_date} {m.group(1).strip()}",
                "%Y-%m-%d %I:%M %p",
            ).replace(tzinfo=ZoneInfo("America/New_York"))
            return et.astimezone(PT)
        except ValueError:
            return None


def assign_gdt_tweet_goalie(
    row: dict[str, Any], gazetteer: dict[tuple[str, str], list[str]]
) -> None:
    """Fill status/goalie/source from a confirmation tweet when 'Our Guess' is gone.

    GDT often pastes the same combined tweet on both sides of a game. We assign
    a goalie only when a last-name match to this team's DFO (or already-parsed
    GDT guess) names is unique, or when a full name in the tweet uniquely
    matches this team and not the opponent.
    """
    tweet = row.get("tweet") or {}
    if tweet.get("guess_name"):
        return
    if not tweet.get("tweet_text") and not tweet.get("handle"):
        return
    row["status"] = "Confirmed"
    row["confirm_source"] = tweet.get("handle") or ""
    # Tweet footer is a date only ("Nov 29, 2026"), not a usable timestamp.
    row["confirm_dt"] = None
    text = tweet.get("tweet_text") or ""
    team_names = list(gazetteer.get((row["game_date"], row["team"]), []))
    opp_names = list(gazetteer.get((row["game_date"], row.get("opp") or ""), []))
    team_hits = [n for n in team_names if last_name(n) and last_name(n) in fold(text)]
    opp_hits = [n for n in opp_names if last_name(n) and last_name(n) in fold(text)]
    if len(team_hits) == 1:
        row["goalie"] = team_hits[0]
        return
    # Fall back to a full-name scan of the tweet against the gazetteer only.
    # Do not pick the first capitalized phrase: tweets name skaters too
    # (e.g. "Chase Wouters gets the rookie lap").
    if not team_hits and not opp_hits:
        # Last-ditch: "Firstname Lastname" in the tweet if exactly one unique
        # last name is a known goalie for this team. Already covered. Leave blank.
        row["goalie"] = ""
        return
    if len(team_hits) > 1:
        row["goalie"] = ""
        return
    row["goalie"] = ""


# ---------------------------------------------------------------------------
# NHL schedule / boxscore
# ---------------------------------------------------------------------------

def parse_schedule(data: dict[str, Any], slate_date: str) -> list[dict[str, Any]]:
    games: list[dict[str, Any]] = []
    for day in data.get("gameWeek") or []:
        if day.get("date") != slate_date:
            continue
        for g in day.get("games") or []:
            away = (g.get("awayTeam") or {}).get("abbrev") or ""
            home = (g.get("homeTeam") or {}).get("abbrev") or ""
            start = parse_iso_to_pt(g.get("startTimeUTC"))
            games.append(
                {
                    "game_id": str(g.get("id") or ""),
                    "game_date": slate_date,
                    "start_dt": start,
                    "away": away,
                    "home": home,
                    "game_state": g.get("gameState") or "",
                    "raw": g,
                }
            )
    return games


def match_nhl_game(
    team: str, opp: str, start_dt: datetime | None, slate: list[dict[str, Any]]
) -> dict[str, Any] | None:
    if not team:
        return None
    cands = [
        g
        for g in slate
        if team in (g["away"], g["home"])
        and (not opp or opp in (g["away"], g["home"]))
    ]
    if not cands and team:
        cands = [g for g in slate if team in (g["away"], g["home"])]
    if len(cands) == 1:
        return cands[0]
    if start_dt and cands:
        def delta(g: dict[str, Any]) -> float:
            if not g.get("start_dt"):
                return 1e18
            return abs((g["start_dt"] - start_dt).total_seconds())
        cands = sorted(cands, key=delta)
        if delta(cands[0]) <= 6 * 3600:
            return cands[0]
    return cands[0] if len(cands) == 1 else None


def actual_starter_from_box(box: dict[str, Any], side_key: str) -> dict[str, Any] | None:
    """Return the starting goalie for one side: starter flag, else most TOI."""
    team = (box.get("playerByGameStats") or {}).get(side_key) or {}
    goalies = list(team.get("goalies") or [])
    if not goalies:
        return None
    flagged = [g for g in goalies if g.get("starter") is True]
    picked = flagged[0] if len(flagged) == 1 else None
    method = "starter_flag"
    if picked is None:
        goalies_sorted = sorted(goalies, key=lambda g: toi_seconds(g.get("toi") or ""), reverse=True)
        picked = goalies_sorted[0]
        method = "most_toi"
        if toi_seconds(picked.get("toi") or "") <= 0:
            return None
    name_obj = picked.get("name") or {}
    short = name_obj.get("default") or ""
    return {
        "player_id": picked.get("playerId"),
        "short_name": short,
        "toi": picked.get("toi") or "",
        "starter_flag": bool(picked.get("starter")),
        "method": method,
        "raw": picked,
    }


def full_name_from_landing(data: dict[str, Any], fallback: str) -> str:
    first = data.get("firstName") or {}
    last = data.get("lastName") or {}
    if isinstance(first, dict):
        first = first.get("default") or ""
    if isinstance(last, dict):
        last = last.get("default") or ""
    full = f"{first} {last}".strip()
    return full or fallback


# ---------------------------------------------------------------------------
# Snapshot / resolve
# ---------------------------------------------------------------------------

def minutes_before(start: datetime | None, confirm: datetime | None) -> str:
    if start is None or confirm is None:
        return ""
    return str(int(round((start - confirm).total_seconds() / 60.0)))


def append_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        if new_file:
            w.writeheader()
        for row in rows:
            w.writerow({c: row.get(c, "") for c in columns})


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({c: row.get(c, "") for c in columns})


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_dates(spec: str | None, default: list[str]) -> list[str]:
    if not spec:
        return default
    out: list[str] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        datetime.strptime(part, "%Y-%m-%d")
        out.append(part)
    return out


def default_today_tomorrow() -> list[str]:
    today = now_pt().date()
    return [today.isoformat(), (today + timedelta(days=1)).isoformat()]


def load_or_fetch(
    url: str,
    dest: Path,
    from_raw: Path | None,
    raw_name: str,
    fallback_fetch: bool = False,
) -> str:
    if from_raw:
        path = from_raw / raw_name
        if path.exists():
            data = path.read_bytes()
            if dest.resolve() != path.resolve():
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            return data.decode("utf-8", errors="replace")
        if not fallback_fetch:
            raise FileNotFoundError(f"missing raw file: {path}")
        # Optional enrichment (player landing) may be fetched if raw is incomplete.
    text = fetch_text(url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    return text


def run_snapshot(args: argparse.Namespace) -> int:
    base = Path(args.out).resolve() if args.out else HERE
    dates = parse_dates(args.dates, default_today_tomorrow())
    snap_dt = now_pt()
    snap_stamp = snap_dt.strftime("%Y%m%d_%H%M%S") + "PT"
    raw_dir = base / "raw" / f"snapshot_{snap_stamp}"
    raw_dir.mkdir(parents=True, exist_ok=True)
    from_raw = Path(args.from_raw).resolve() if args.from_raw else None

    sched_by_date: dict[str, list[dict[str, Any]]] = {}
    dfo_rows: list[dict[str, Any]] = []
    gdt_rows: list[dict[str, Any]] = []
    errors: list[str] = []

    for date in dates:
        # NHL schedule first, so start times / game IDs are authoritative.
        try:
            sched_text = load_or_fetch(
                NHL_SCHED_URL.format(date=date),
                raw_dir / f"nhl_schedule_{date}.json",
                from_raw,
                f"nhl_schedule_{date}.json",
            )
            sched_json = json.loads(sched_text)
            sched_by_date[date] = parse_schedule(sched_json, date)
        except Exception as exc:
            errors.append(f"NHL schedule {date}: {exc}")
            sched_by_date[date] = []

        try:
            dfo_html = load_or_fetch(
                DFO_URL.format(date=date),
                raw_dir / f"dailyfaceoff_{date}.html",
                from_raw,
                f"dailyfaceoff_{date}.html",
            )
            rows, next_data = parse_dfo(dfo_html, date)
            (raw_dir / f"dailyfaceoff_{date}.json").write_text(
                json.dumps(next_data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            dfo_rows.extend(rows)
        except Exception as exc:
            errors.append(f"Daily Faceoff {date}: {exc}")

        try:
            gdt_html = load_or_fetch(
                GDT_URL.format(date=date),
                raw_dir / f"gamedaytweets_{date}.html",
                from_raw,
                f"gamedaytweets_{date}.html",
            )
            gdt_rows.extend(parse_gdt(gdt_html, date))
        except Exception as exc:
            errors.append(f"GameDay Tweets {date}: {exc}")

    gazetteer: dict[tuple[str, str], list[str]] = {}
    for row in dfo_rows + gdt_rows:
        if row.get("goalie") and row.get("team"):
            gazetteer.setdefault((row["game_date"], row["team"]), [])
            if row["goalie"] not in gazetteer[(row["game_date"], row["team"])]:
                gazetteer[(row["game_date"], row["team"])].append(row["goalie"])
    for row in gdt_rows:
        assign_gdt_tweet_goalie(row, gazetteer)

    log_rows: list[dict[str, Any]] = []
    for row in dfo_rows + gdt_rows:
        slate = sched_by_date.get(row["game_date"], [])
        game = match_nhl_game(row["team"], row.get("opp") or "", row.get("start_dt"), slate)
        start_dt = (game or {}).get("start_dt") or row.get("start_dt")
        log_rows.append(
            {
                "snapshot_time_pt": fmt_pt(snap_dt),
                "game_date": row["game_date"],
                "game_id": (game or {}).get("game_id") or "",
                "start_time_pt": fmt_pt(start_dt),
                "team": row["team"],
                "source": row["source"],
                "goalie": row.get("goalie") or "",
                "status": row.get("status") or "",
                "confirm_time_pt": fmt_pt(row.get("confirm_dt")),
                "confirm_source": row.get("confirm_source") or "",
                "minutes_before_start": minutes_before(start_dt, row.get("confirm_dt")),
            }
        )

    # Stable order: date, start, team, source
    log_rows.sort(
        key=lambda r: (
            r["game_date"],
            r["start_time_pt"],
            r["team"],
            r["source"],
        )
    )
    log_path = base / "goalie_log.csv"
    append_csv(log_path, LOG_COLUMNS, log_rows)

    # Snapshot summary next to the raw folder
    summary = _snapshot_summary(log_rows, dates, errors, raw_dir, log_path)
    (raw_dir / "snapshot_summary.txt").write_text(summary, encoding="utf-8")
    print(summary)
    return 1 if errors else 0


def _snapshot_summary(
    rows: list[dict[str, Any]],
    dates: list[str],
    errors: list[str],
    raw_dir: Path,
    log_path: Path,
) -> str:
    lines = [
        f"Goalie snapshot at {rows[0]['snapshot_time_pt'] if rows else fmt_pt(now_pt())}",
        f"Dates: {', '.join(dates)}",
        f"Rows appended: {len(rows)}  -> {log_path}",
        f"Raw saved under: {raw_dir}",
        "",
    ]
    if errors:
        lines.append("ERRORS:")
        lines.extend(f"  - {e}" for e in errors)
        lines.append("")
    for source in ("dailyfaceoff", "gamedaytweets"):
        src_rows = [r for r in rows if r["source"] == source]
        status_counts: dict[str, int] = {}
        confirmed = 0
        unconfirmed = 0
        blank = 0
        for r in src_rows:
            st = r["status"] or "(blank)"
            status_counts[st] = status_counts.get(st, 0) + 1
            low = st.lower()
            if low.startswith("confirm"):
                confirmed += 1
            elif low.startswith("unconfirm") or st == "(blank)":
                unconfirmed += 1
            if not r["goalie"]:
                blank += 1
        lines.append(f"{source}: {len(src_rows)} rows  confirmed={confirmed}  "
                     f"unconfirmed/blank-status={unconfirmed}  empty-goalie={blank}")
        for st, n in sorted(status_counts.items(), key=lambda kv: (-kv[1], kv[0])):
            lines.append(f"    {st}: {n}")
    lines.append("")
    lines.append("Example rows:")
    shown = 0
    for r in rows:
        if shown >= 8:
            break
        lines.append(
            f"  {r['game_date']} {r['team']:3} {r['source']:14} "
            f"{r['goalie'] or '(none)':20} {r['status'] or '-':18} "
            f"src={r['confirm_source'] or '-'}  lead={r['minutes_before_start'] or '-'} min"
        )
        shown += 1
    missing_id = [r for r in rows if not r["game_id"]]
    if missing_id:
        lines.append(f"\nWARNING: {len(missing_id)} rows had no NHL game_id match.")
    return "\n".join(lines) + "\n"


def run_resolve(args: argparse.Namespace) -> int:
    base = Path(args.out).resolve() if args.out else HERE
    dates = parse_dates(args.dates, [now_pt().date().isoformat()])
    run_dt = now_pt()
    stamp = run_dt.strftime("%Y%m%d_%H%M%S") + "PT"
    raw_dir = base / "raw" / f"resolve_{stamp}"
    raw_dir.mkdir(parents=True, exist_ok=True)
    from_raw = Path(args.from_raw).resolve() if args.from_raw else None

    log_rows = read_csv(base / "goalie_log.csv")
    errors: list[str] = []
    notes: list[str] = []
    actuals: list[dict[str, Any]] = []
    unresolved: list[str] = []
    games_seen: list[dict[str, Any]] = []

    for date in dates:
        try:
            sched_text = load_or_fetch(
                NHL_SCHED_URL.format(date=date),
                raw_dir / f"nhl_schedule_{date}.json",
                from_raw,
                f"nhl_schedule_{date}.json",
            )
            slate = parse_schedule(json.loads(sched_text), date)
        except Exception as exc:
            errors.append(f"NHL schedule {date}: {exc}")
            continue
        if not slate:
            unresolved.append(f"{date}: no games on the NHL schedule")
            continue
        finals = [g for g in slate if g["game_state"] in FINAL_STATES]
        non_finals = [g for g in slate if g["game_state"] not in FINAL_STATES]
        games_seen.extend(slate)
        if not finals:
            states = ", ".join(sorted({g["game_state"] or "?" for g in slate})) or "none"
            unresolved.append(
                f"{date}: no games are final yet "
                f"({len(slate)} scheduled, states: {states})"
            )
            continue
        for g in non_finals:
            unresolved.append(
                f"{date} {g['away']}@{g['home']} {g['game_id']} still {g['game_state']}"
            )
        for g in finals:
            try:
                box_text = load_or_fetch(
                    NHL_BOX_URL.format(game_id=g["game_id"]),
                    raw_dir / f"boxscore_{g['game_id']}.json",
                    from_raw,
                    f"boxscore_{g['game_id']}.json",
                )
                box = json.loads(box_text)
            except Exception as exc:
                errors.append(f"boxscore {g['game_id']}: {exc}")
                continue
            for side_key, abbrev in (("awayTeam", g["away"]), ("homeTeam", g["home"])):
                picked = actual_starter_from_box(box, side_key)
                if not picked:
                    errors.append(f"{g['game_id']} {abbrev}: no starter in boxscore")
                    continue
                full = picked["short_name"]
                pid = picked.get("player_id")
                if pid:
                    try:
                        landing_text = load_or_fetch(
                            NHL_PLAYER_URL.format(player_id=pid),
                            raw_dir / f"player_{pid}.json",
                            from_raw,
                            f"player_{pid}.json",
                            fallback_fetch=True,
                        )
                        full = full_name_from_landing(json.loads(landing_text), full)
                    except Exception as exc:
                        notes.append(
                            f"player landing {pid} ({picked['short_name']}): {exc}; "
                            "keeping boxscore short name"
                        )
                actuals.append(
                    {
                        "game_id": g["game_id"],
                        "team": abbrev,
                        "actual_starter": full,
                        "short_name": picked["short_name"],
                        "toi": picked["toi"],
                        "method": picked["method"],
                        "game_date": date,
                    }
                )

    actuals_path = base / "goalie_actuals.csv"
    existing = read_csv(actuals_path)
    # Merge by game_id+team, new resolve wins
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for row in existing:
        merged[(row["game_id"], row["team"])] = row
    for row in actuals:
        merged[(row["game_id"], row["team"])] = row
    merged_rows = [merged[k] for k in sorted(merged)]
    write_csv(actuals_path, ACTUAL_COLUMNS, merged_rows)

    summary = _resolve_summary(
        dates=dates,
        actuals=actuals,
        all_actuals=merged_rows,
        log_rows=log_rows,
        unresolved=unresolved,
        errors=errors,
        notes=notes,
        raw_dir=raw_dir,
        actuals_path=actuals_path,
        run_dt=run_dt,
    )
    (raw_dir / "resolve_summary.txt").write_text(summary, encoding="utf-8")
    (base / "resolve_summary.txt").write_text(summary, encoding="utf-8")
    print(summary)
    return 1 if errors else 0


def _is_guess(status: str) -> bool:
    low = (status or "").lower()
    return low.startswith("guess") or low in {"unconfirmed", "likely", "expected", "projected"}


def _is_confirmed(status: str) -> bool:
    return (status or "").lower().startswith("confirm")


def _pick_latest_rows(
    rows: list[dict[str, str]], predicate
) -> dict[tuple[str, str, str], dict[str, str]]:
    """Latest snapshot per (game_id, team, source) matching predicate."""
    best: dict[tuple[str, str, str], dict[str, str]] = {}
    for r in rows:
        if not predicate(r.get("status") or ""):
            continue
        if not r.get("game_id") or not r.get("team"):
            continue
        key = (r["game_id"], r["team"], r["source"])
        prev = best.get(key)
        if prev is None or (r.get("snapshot_time_pt") or "") >= (prev.get("snapshot_time_pt") or ""):
            best[key] = r
    return best


def _resolve_summary(
    dates: list[str],
    actuals: list[dict[str, Any]],
    all_actuals: list[dict[str, Any]],
    log_rows: list[dict[str, str]],
    unresolved: list[str],
    errors: list[str],
    notes: list[str],
    raw_dir: Path,
    actuals_path: Path,
    run_dt: datetime,
) -> str:
    lines = [
        f"Goalie resolve at {fmt_pt(run_dt)}",
        f"Dates: {', '.join(dates)}",
        f"Newly resolved starters: {len(actuals)}",
        f"Actuals file rows: {len(all_actuals)}  -> {actuals_path}",
        f"Raw saved under: {raw_dir}",
        "",
    ]
    if unresolved:
        lines.append("Not resolved:")
        lines.extend(f"  - {u}" for u in unresolved)
        lines.append("")
    if errors:
        lines.append("ERRORS:")
        lines.extend(f"  - {e}" for e in errors)
        lines.append("")
    if notes:
        lines.append("Notes:")
        lines.extend(f"  - {n}" for n in notes)
        lines.append("")
    if actuals:
        lines.append("Actual starters this run:")
        for r in actuals:
            lines.append(
                f"  {r['game_date']} {r['team']:3} {r['actual_starter']}  "
                f"(game {r['game_id']}, {r['method']}, TOI {r.get('toi') or '?'})"
            )
        lines.append("")

    actual_map = {(r["game_id"], r["team"]): r["actual_starter"] for r in all_actuals}
    # Score only games we have actuals for
    scored_log = [
        r
        for r in log_rows
        if r.get("game_id") and (r["game_id"], r.get("team")) in actual_map
    ]
    if not scored_log:
        lines.append(
            "No snapshot rows in goalie_log.csv match resolved games, "
            "so guess/confirmed rates are not computed yet."
        )
        return "\n".join(lines) + "\n"

    lines.append(
        "Match rates use the latest snapshot of each kind (guess vs confirmed) "
        "per source/team/game, compared by accent-insensitive last name "
        "(and first initial when both sides have one)."
    )
    lines.append("")
    for source in ("dailyfaceoff", "gamedaytweets"):
        src_log = [r for r in scored_log if r.get("source") == source]
        lines.append(f"{source}:")
        for kind, pred in (("guess-vs-actual", _is_guess), ("confirmed-vs-actual", _is_confirmed)):
            picked = _pick_latest_rows(src_log, pred)
            n = len(picked)
            hits = 0
            misses: list[str] = []
            for (gid, team, _src), row in picked.items():
                actual = actual_map[(gid, team)]
                pred_name = row.get("goalie") or ""
                ok = names_match(pred_name, actual)
                if ok:
                    hits += 1
                else:
                    misses.append(f"{team} predicted {pred_name or '(none)'} vs {actual}")
            rate = f"{hits}/{n} ({(100.0 * hits / n):.0f}%)" if n else "n/a (no rows)"
            lines.append(f"  {kind}: {rate}")
            for miss in misses:
                lines.append(f"      miss: {miss}")
        # Median confirmation lead time over confirmed rows that have a lead
        leads: list[int] = []
        for r in _pick_latest_rows(src_log, _is_confirmed).values():
            val = (r.get("minutes_before_start") or "").strip()
            if val != "":
                try:
                    leads.append(int(val))
                except ValueError:
                    pass
        if leads:
            lines.append(
                f"  median confirmation lead time: {median(leads):.0f} min "
                f"(n={len(leads)}; signed, negative means after puck drop)"
            )
        else:
            lines.append(
                "  median confirmation lead time: n/a "
                "(no confirm_time_pt / minutes_before_start on confirmed rows)"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Snapshot NHL starting-goalie confirmations, or resolve actuals."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument(
            "--dates",
            help="Comma-separated slate dates YYYY-MM-DD. "
            "snapshot defaults to today and tomorrow PT; resolve defaults to today PT.",
        )
        sp.add_argument(
            "--out",
            help="Output folder (default: the folder that contains this script).",
        )
        sp.add_argument(
            "--from-raw",
            help="Reuse HTML/JSON already saved under this raw folder instead of fetching.",
        )

    sp = sub.add_parser("snapshot", help="Fetch DFO + GDT + NHL schedule and append log rows.")
    add_common(sp)
    rp = sub.add_parser("resolve", help="Pull boxscores for final games and write actuals/summary.")
    add_common(rp)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "snapshot":
        return run_snapshot(args)
    if args.cmd == "resolve":
        return run_resolve(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())

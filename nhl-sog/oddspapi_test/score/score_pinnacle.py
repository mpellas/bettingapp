#!/usr/bin/env python3
"""Score already-graded NHL SOG sides vs Pinnacle (OddsPapi historical). Paper only."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/nhl-sog")
OUT = Path("/workspace/nhl-sog/oddspapi_test/score")
HIST = Path("/workspace/nhl-sog/oddspapi_test/hist")
ODDS = Path("/workspace/nhl-sog/oddspapi_test")
PT = ZoneInfo("America/Los_Angeles")

SOG_LINE = {
    15136: 0.5, 15138: 1.5, 15140: 2.5, 15142: 3.5, 15144: 4.5,
    15146: 5.5, 15148: 6.5, 15150: 7.5, 15152: 8.5,
}
SOG_OVER = {15136, 15138, 15140, 15142, 15144, 15146, 15148, 15150, 15152}
SOG_UNDER = {15137, 15139, 15141, 15143, 15145, 15147, 15149, 15151, 15153}
LINE_TO_MKT = {v: k for k, v in SOG_LINE.items()}

FLIFF_PAT = re.compile(
    r"^Fliff check: (.+?) (OVER|UNDER) ([\d.]+) \(DK ([+-]?\d+), Fliff at ([+-]?\d+) or better\)"
)


def parse_ts(s):
    if not s:
        return None
    s = str(s).replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_pt(dt):
    return dt.astimezone(PT) if dt else None


def fmt_pt(dt):
    return to_pt(dt).strftime("%Y-%m-%d %H:%M:%S PT") if dt else ""


def norm_text(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s


def team_key(s):
    s = norm_text(s).lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    aliases = {
        "st louis blues": "st louis blues",
        "utah hockey club": "utah mammoth",
    }
    return aliases.get(s, s)


# First-name diminutives / transliterations. Only used to generate extra keys;
# a match still has to be unique on name (and team when possible).
FIRST_ALIAS = {
    "mitch": "mitchell", "mitchell": "mitchell",
    "max": "maxim", "maxim": "maxim",
    "mike": "michael", "michael": "michael",
    "ben": "benjamin", "benjamin": "benjamin",
    "jake": "jacob", "jacob": "jacob",
    "egor": "yegor", "yegor": "yegor",
}


def name_key(s):
    """Normalize 'Foligno, Nick' or 'Nick Foligno' or 'J.T. Miller' to 'nick foligno'."""
    s = norm_text(s or "")
    s = s.replace(".", " ")
    s = re.sub(r"['’`]", "", s)
    if "," in s:
        last, first = s.split(",", 1)
        s = f"{first} {last}"
    s = s.lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_keys(s):
    """All conservative normalizations of a person name."""
    keys = set()
    raw = norm_text(s or "")
    keys.add(name_key(raw))
    variants = [raw]
    if "," in raw:
        last, first = raw.split(",", 1)
        variants.append(f"{first.strip()} {last.strip()}")
        variants.append(f"{last.strip()} {first.strip()}")  # swapped "Danila, Yurov"
    for v in variants:
        keys.add(name_key(v))
        k = name_key(v)
        toks = k.split()
        if not toks:
            continue
        # drop middle names: first + last
        if len(toks) >= 3:
            keys.add(f"{toks[0]} {toks[-1]}")
        first, rest = toks[0], toks[1:]
        canon = FIRST_ALIAS.get(first, first)
        keys.add(" ".join([canon] + rest))
        if len(rest) >= 1:
            keys.add(f"{canon} {rest[-1]}")
        for a, c in FIRST_ALIAS.items():
            if c == canon:
                keys.add(" ".join([a] + rest))
                if rest:
                    keys.add(f"{a} {rest[-1]}")
    return {k for k in keys if k}


def amer_to_dec(a):
    a = float(a)
    return 1 + (a / 100.0 if a > 0 else 100.0 / (-a))


def dec_to_amer(d):
    if d is None:
        return ""
    d = float(d)
    if d <= 1:
        return ""
    if d >= 2:
        return str(int(round((d - 1) * 100)))
    return str(int(round(-100.0 / (d - 1))))


def devig(d_over, d_under):
    p_o = 1.0 / d_over
    p_u = 1.0 / d_under
    s = p_o + p_u
    return p_o / s, p_u / s


def last_active_tick(ticks, at_or_before, strict_before=False):
    """Last active price at or before (or strictly before) a timestamp."""
    if not ticks or at_or_before is None:
        return None
    eligible = []
    for t in ticks:
        ts = parse_ts(t.get("createdAt"))
        if ts is None:
            continue
        if strict_before:
            ok = ts < at_or_before
        else:
            ok = ts <= at_or_before
        if ok:
            eligible.append((ts, t))
    eligible.sort(key=lambda x: x[0])
    # Prefer last active tick; if the last is inactive, walk back to the last active.
    for ts, t in reversed(eligible):
        if t.get("active") is True:
            return ts, t
    return None


def profit_1u(result, dk_amer):
    if result == "W":
        return amer_to_dec(dk_amer) - 1.0
    if result == "L":
        return -1.0
    return 0.0  # P / void


def load_json(path):
    return json.loads(Path(path).read_text())


def load_fixtures():
    byid = {}
    for fn in ["03_fixtures_nov25-dec1.json", "03b_fixtures_nhl_nov5-25.json"]:
        rec = load_json(ODDS / fn)
        for fx in rec["body"]:
            if str(fx.get("tournamentId")) == "234" or (fx.get("tournamentSlug") or "").lower() == "nhl":
                byid[fx["fixtureId"]] = fx
    return byid


def load_player_dir(fixtures):
    """playerId -> {name, name_key, teams: set of team_key}."""
    teams_by_pid = {}
    for fx in fixtures.values():
        for i in (1, 2):
            pid = fx.get(f"participant{i}Id")
            name = fx.get(f"participant{i}Name")
            if pid is not None and name:
                teams_by_pid[int(pid)] = name
    body = load_json(ODDS / "07_players_sport15.json")["body"]
    out = {}
    for part_id, rec in (body.get("participants") or {}).items():
        team = teams_by_pid.get(int(part_id))
        tkey = team_key(team) if team else None
        for p in rec.get("players") or []:
            pid = str(p["playerId"])
            nm = p.get("playerName") or ""
            slot = out.setdefault(pid, {"name": nm, "name_keys": set(), "teams": set()})
            slot["name_keys"].update(name_keys(nm))
            if tkey:
                slot["teams"].add(tkey)
    return out, teams_by_pid


def infer_team(player, game, gate_team, team_hist):
    if (gate_team or "").strip():
        return gate_team.strip(), "gate"
    # Infer from other GATE appearances if unique.
    teams = team_hist.get(player) or []
    nonempty = [t for t in teams if t]
    uniq = sorted(set(nonempty))
    if len(uniq) == 1:
        return uniq[0], "inferred_other_gate"
    # If every game this player appears in includes one common side of the matchup.
    if " at " in (game or ""):
        away, home = game.split(" at ", 1)
        counts = team_hist.get(player + "::games") or []
        sides = []
        for g in counts:
            if " at " not in g:
                continue
            a, h = g.split(" at ", 1)
            if player:
                sides.append({a, h})
        # can't use that easily; check which of away/home appears in all player's games
        games = team_hist.get(player + "::games") or []
        for cand in (away, home):
            if games and all(cand in g for g in games):
                # only accept if the other team is not also in all games
                other = home if cand == away else away
                if not all(other in g for g in games):
                    return cand, "inferred_game_cooccurrence"
    return "", "missing"


def gather_gate_team_history():
    hist = defaultdict(list)
    games = defaultdict(list)
    for p in Path("/workspace/nhl-sog/picks").glob("202611*_GATE.csv"):
        for r in csv.DictReader(p.open()):
            pl = r.get("player") or ""
            hist[pl].append((r.get("team_dfo") or "").strip())
            games[pl].append(r.get("game") or "")
    out = {k: v for k, v in hist.items()}
    for k, v in games.items():
        out[k + "::games"] = v
    return out


def load_d_row(list_id, player, game=None, line=None, fallback_list=None):
    """Return (captured_utc, team_dfo, over, under, game, nhl_id, gameId) from window D/GATE."""
    def read(lid):
        if not lid or "_" not in lid:
            return None
        date, _, rest = lid.partition("_")
        dfile = Path(f"/workspace/nhl-sog/picks/{date}_D_{rest}.csv")
        gfile = Path(f"/workspace/nhl-sog/picks/{date}_D_{rest}_GATE.csv")
        if not dfile.exists():
            return None
        found = None
        for r in csv.DictReader(dfile.open()):
            if r.get("player") != player:
                continue
            if game and r.get("game") and r.get("game") != game:
                continue
            if line is not None and str(r.get("line")) != str(line):
                # keep as backup
                if found is None:
                    found = r
                continue
            found = r
            if line is None or str(r.get("line")) == str(line):
                break
        if not found:
            return None
        team = ""
        if gfile.exists():
            for r in csv.DictReader(gfile.open()):
                if r.get("player") == player and (not game or r.get("game") == game or not r.get("game")):
                    if line is not None and str(r.get("line")) != str(line) and r.get("game") != found.get("game"):
                        continue
                    if r.get("game") == found.get("game"):
                        team = (r.get("team_dfo") or "").strip()
                        break
        return {
            "captured_utc": found.get("captured_utc"),
            "team": team,
            "over": found.get("over"),
            "under": found.get("under"),
            "game": found.get("game"),
            "nhl_id": found.get("nhl_id"),
            "gameId": found.get("gameId"),
            "source_list": lid,
        }

    row = read(list_id)
    if row is None and fallback_list:
        row = read(fallback_list)
        if row:
            row["source_list"] = fallback_list
            row["snapshot_note"] = f"no D file for {list_id}; used prior snapshot {fallback_list}"
    return row


def official_graded_lookup():
    out = {}
    files = sorted(
        p
        for p in Path("/workspace/nhl-sog/graded").glob("202611*.csv")
        if ".bak" not in p.name and p.stem >= "20261105"
    )
    for p in files:
        for r in csv.DictReader(p.open()):
            key = (p.stem, r.get("player"), str(r.get("line")))
            out[key] = r
            # also by game
            out[(p.stem, r.get("player"), str(r.get("line")), r.get("game"))] = r
    return out


def grade_from_actual(side, line, actual, status):
    """W/L from actual SOG when we have it. VOID_noC still has shot counts; only
    missing actuals (DNP / not graded) are pushes."""
    if actual in (None, ""):
        return "P", None
    try:
        shots = float(actual)
        ln = float(line)
    except (TypeError, ValueError):
        return "P", None
    if shots == ln:
        return "P", shots
    if side == "OVER":
        hit = shots > ln
    else:
        hit = shots < ln
    return ("W" if hit else "L"), shots


def build_majority_sides(team_hist):
    rows = list(csv.DictReader(open("/workspace/nhl-sog/majority/graded_sides.csv")))
    sides = []
    for r in rows:
        if r["date"] < "20261105":
            continue
        drow = load_d_row(r["list_id"], r["player"], game=r["game"], line=r["line"])
        if not drow:
            snap = None
            team, team_src = infer_team(r["player"], r["game"], "", team_hist)
            note = "no D snapshot found"
        else:
            snap = parse_ts(drow["captured_utc"])
            team, team_src = infer_team(r["player"], r["game"], drow.get("team") or "", team_hist)
            note = ""
        result = r["result"] if r["result"] in ("W", "L") else "P"
        actual = r.get("actual") or ""
        try:
            units = float(r["units"]) if r.get("units") not in (None, "") else profit_1u(result, r["dk_price"])
        except ValueError:
            units = profit_1u(result, r["dk_price"])
        sides.append({
            "group": "majority",
            "date": r["date"],
            "list_id": r["list_id"],
            "game": r["game"],
            "gameId": r["gameId"],
            "player": r["player"],
            "team": team,
            "team_source": team_src,
            "side": r["side"],
            "line": float(r["line"]),
            "dk_price": int(float(r["dk_price"])),
            "snapshot_utc": snap,
            "agrees_n": int(r["agrees_n"]),
            "in_band": r["in_band"] == "True",
            "actual": actual,
            "result": result,
            "units_ledger": units,
            "nhl_id": r.get("nhl_id"),
            "note": note,
        })
    return sides


def build_official_sides(team_hist, official_grades):
    sides = []
    posts = sorted(
        p for p in Path("/workspace/nhl-sog/picks").glob("202611*_post.txt") if p.name[:8] >= "20261105"
    )
    raw = []
    for p in posts:
        b = p.name
        date = b[:8]
        lst = b[:13] if len(b) > 13 and b[8] == "_" and b[9:13].isdigit() else None
        for ln in p.read_text().splitlines():
            m = FLIFF_PAT.match(ln)
            if not m:
                continue
            raw.append({
                "list_id": lst or (date + "_post"),
                "date": date,
                "player": m.group(1),
                "side": m.group(2),
                "line": float(m.group(3)),
                "dk": int(m.group(4)),
                "shop_at": int(m.group(5)),
                "file": p.name,
            })

    # Unique by date, player, side, line — keep earliest list.
    raw.sort(key=lambda s: (s["date"], s["list_id"], s["file"]))
    seen = set()
    uniq = []
    for s in raw:
        k = (s["date"], s["player"], s["side"], s["line"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(s)

    fallbacks = {"20261109_1512": "20261109_1509"}
    for s in uniq:
        fb = fallbacks.get(s["list_id"])
        drow = load_d_row(s["list_id"], s["player"], line=s["line"], fallback_list=fb)
        note = ""
        if drow and drow.get("snapshot_note"):
            note = drow["snapshot_note"]
        if not drow:
            sides.append({
                "group": "official_skip",
                "date": s["date"],
                "list_id": s["list_id"],
                "game": "",
                "gameId": "",
                "player": s["player"],
                "team": "",
                "team_source": "missing",
                "side": s["side"],
                "line": s["line"],
                "dk_price": s["dk"],
                "snapshot_utc": None,
                "agrees_n": "",
                "in_band": abs(s["dk"]) <= 150 if s["dk"] < 0 else True,  # not used for official breakouts
                "actual": "",
                "result": "P",
                "units_ledger": None,
                "nhl_id": "",
                "note": "no D snapshot for official side",
                "exclude_force": "no D snapshot",
            })
            continue
        game = drow["game"]
        team, team_src = infer_team(s["player"], game, drow.get("team") or "", team_hist)
        grade = official_grades.get((s["date"], s["player"], str(s["line"]) if str(s["line"])!="int" else s["line"]))
        # line in official csv may be "1.5"
        if grade is None:
            grade = official_grades.get((s["date"], s["player"], ("{:.1f}".format(s["line"]))))
        if grade is None:
            # try without trailing
            for k, v in official_grades.items():
                if k[0] == s["date"] and k[1] == s["player"] and len(k) >= 3 and float(k[2] or 0) == s["line"]:
                    if len(k) < 4 or k[3] == game:
                        grade = v
                        break
        if s["date"] >= "20261129" and grade is None:
            result, actual = "P", None
            force = "not yet graded"
            note = (note + "; " if note else "") + "Nov 29 official graded file not written yet"
        elif grade is None:
            result, actual = "P", None
            force = "not yet graded"
            note = (note + "; " if note else "") + "no official graded row"
        else:
            result, actual = grade_from_actual(s["side"], s["line"], grade.get("actual"), grade.get("status"))
            force = None
        sides.append({
            "group": "official_skip",
            "date": s["date"],
            "list_id": s["list_id"],
            "game": game,
            "gameId": drow.get("gameId") or (grade.get("gameId") if grade else ""),
            "player": s["player"],
            "team": team,
            "team_source": team_src,
            "side": s["side"],
            "line": s["line"],
            "dk_price": s["dk"],
            "snapshot_utc": parse_ts(drow["captured_utc"]),
            "agrees_n": "",
            "in_band": int(s["dk"]) >= -150,  # same -150 band rule
            "actual": actual if actual is not None else "",
            "result": result,
            "units_ledger": profit_1u(result, s["dk"]) if result in ("W", "L", "P") else None,
            "nhl_id": drow.get("nhl_id") or (grade.get("nhl_id") if grade else ""),
            "note": note,
            "exclude_force": force,
        })
    return sides, raw


def fixture_for_game(date, game, fixtures, preview_map):
    key = (date, game)
    if key in preview_map:
        return preview_map[key]
    # official may have games not in majority map
    if " at " not in (game or ""):
        return None
    away, home = game.split(" at ", 1)
    ak, hk = team_key(away), team_key(home)
    hits = []
    for fx in fixtures.values():
        start = fx.get("startTime") or ""
        if not start:
            continue
        dt = parse_ts(start).astimezone(ZoneInfo("America/New_York"))
        if dt.strftime("%Y%m%d") != date:
            continue
        if team_key(fx.get("participant2Name")) == ak and team_key(fx.get("participant1Name")) == hk:
            hits.append(fx)
    if len(hits) == 1:
        return hits[0]
    return None


def load_preview_map():
    prev = load_json(ODDS / "score/_fixture_map_preview.json")
    m = {}
    # need full fixture objects; fill later
    ids = {}
    for row in prev["matched"]:
        ids[(row["date"], row["game"])] = row["fixtureId"]
    return ids


def extract_sog(hist_body):
    """playerId -> line -> {over: ticks, under: ticks} for result-period SOG."""
    pin = ((hist_body or {}).get("bookmakers") or {}).get("pinnacle+30") or {}
    markets = pin.get("markets") or {}
    by = defaultdict(lambda: defaultdict(dict))
    for mid_s, m in markets.items():
        try:
            mid = int(mid_s)
        except ValueError:
            continue
        if mid not in SOG_LINE:
            continue
        line = SOG_LINE[mid]
        for oid_s, o in (m.get("outcomes") or {}).items():
            try:
                oid = int(oid_s)
            except ValueError:
                continue
            side = "over" if oid in SOG_OVER else ("under" if oid in SOG_UNDER else None)
            if not side:
                continue
            for pid, ticks in (o.get("players") or {}).items():
                if pid == "0":
                    continue
                by[str(pid)][line][side] = ticks
    return by


def match_player(our_name, our_team, sog_book, player_dir, game):
    """Return (player_id, match_note) or (None, reason)."""
    want = name_keys(our_name)
    our_tk = team_key(our_team) if our_team else ""
    # candidates in this fixture's SOG book
    cands = []
    for pid in sog_book:
        info = player_dir.get(pid)
        if not info:
            continue
        if info["name_keys"] & want:
            cands.append(pid)
    # also: if a hist player isn't in the directory, we cannot name-match
    if not cands:
        # Is the name in the directory at all (maybe no SOG / wrong fixture)?
        dir_hits = [pid for pid, info in player_dir.items() if info["name_keys"] & want]
        if not dir_hits:
            return None, "unmatched: name not in OddsPapi player directory"
        if len(dir_hits) > 1:
            return None, "unmatched: ambiguous name in OddsPapi player directory"
        return None, "unmatched: name found in directory but no Pinnacle SOG for this player in this game"

    # team filter
    team_hits = []
    for pid in cands:
        teams = player_dir[pid]["teams"]
        if our_tk and our_tk in teams:
            team_hits.append(pid)
        elif not our_tk:
            # no team on our side; only accept if unique name in this game
            pass
    if len(team_hits) == 1:
        return team_hits[0], "name+team"
    if len(team_hits) > 1:
        return None, "unmatched: ambiguous name+team"
    # unique name in this fixture's SOG book, and our team is one of the two game teams
    # (directory team may lag trades/call-ups)
    if len(cands) == 1:
        pid = cands[0]
        teams = player_dir[pid]["teams"]
        if our_tk and teams and our_tk not in teams:
            # unique in-game name but roster team disagrees — do not guess
            return None, f"unmatched: name unique in game but team mismatch (ours {our_team}, OddsPapi {sorted(teams)})"
        if our_tk and (not teams):
            return pid, "name unique in game (OddsPapi team unknown)"
        if our_tk and our_tk in teams:
            return pid, "name+team"
        if not our_tk:
            return None, "unmatched: no team on our side to confirm unique name"
    return None, "unmatched: name matches but team does not"


def score_side(side, sog_book, player_dir, fixture):
    out = dict(side)
    out["exclude_reason"] = side.get("exclude_force") or ""
    out["match_note"] = ""
    out["pin_player_id"] = ""
    out["pin_player_name"] = ""
    if out["exclude_reason"]:
        return out
    if not fixture:
        out["exclude_reason"] = "no OddsPapi fixture"
        return out
    fid = fixture["fixtureId"]
    hist_path = HIST / f"{fid}.json"
    if not hist_path.exists():
        out["exclude_reason"] = "no historical-odds file"
        return out
    if sog_book is None:
        out["exclude_reason"] = "no Pinnacle book in historical-odds"
        return out

    pid, note = match_player(side["player"], side["team"], sog_book, player_dir, side["game"])
    out["match_note"] = note
    if not pid:
        out["exclude_reason"] = note
        return out
    out["pin_player_id"] = pid
    out["pin_player_name"] = player_dir[pid]["name"]

    lines = sog_book.get(pid) or {}
    if side["line"] not in lines:
        have = ",".join(str(x) for x in sorted(lines)) if lines else "none"
        out["exclude_reason"] = f"line differs (ours {side['line']}; Pinnacle {have})"
        out["pin_lines"] = have
        return out

    pair = lines[side["line"]]
    snap = side["snapshot_utc"]
    true_start = parse_ts(fixture.get("trueStartTime") or fixture.get("startTime"))
    o_snap = last_active_tick(pair.get("over"), snap, strict_before=False)
    u_snap = last_active_tick(pair.get("under"), snap, strict_before=False)
    o_close = last_active_tick(pair.get("over"), true_start, strict_before=True)
    u_close = last_active_tick(pair.get("under"), true_start, strict_before=True)

    if not o_snap or not u_snap:
        out["exclude_reason"] = "no Pinnacle price at snapshot"
        return out

    d_o, d_u = float(o_snap[1]["price"]), float(u_snap[1]["price"])
    fair_o, fair_u = devig(d_o, d_u)
    fair = fair_o if side["side"] == "OVER" else fair_u
    d_dk = amer_to_dec(side["dk_price"])
    dk_implied = 1.0 / d_dk
    ev = d_dk * fair - 1.0
    ev_pct = ev * 100.0
    pin_amer_our = dec_to_amer(d_o if side["side"] == "OVER" else d_u)

    out.update({
        "pin_over_dec_snap": d_o,
        "pin_under_dec_snap": d_u,
        "pin_over_amer_snap": dec_to_amer(d_o),
        "pin_under_amer_snap": dec_to_amer(d_u),
        "pin_over_ts_snap": o_snap[0].isoformat(),
        "pin_under_ts_snap": u_snap[0].isoformat(),
        "fair_prob_over": round(fair_o, 6),
        "fair_prob_our": round(fair, 6),
        "dk_implied": round(dk_implied, 6),
        "ev_vs_fair_pct": round(ev_pct, 4),
        "dk_beat_fair": ev > 0,
        "pin_favored_side": fair > 0.5,
        "pin_amer_our_snap": pin_amer_our,
    })

    if o_close and u_close:
        cd_o, cd_u = float(o_close[1]["price"]), float(u_close[1]["price"])
        cf_o, cf_u = devig(cd_o, cd_u)
        cf = cf_o if side["side"] == "OVER" else cf_u
        ev_c = d_dk * cf - 1.0
        out.update({
            "pin_over_dec_close": cd_o,
            "pin_under_dec_close": cd_u,
            "pin_over_amer_close": dec_to_amer(cd_o),
            "pin_under_amer_close": dec_to_amer(cd_u),
            "fair_prob_our_close": round(cf, 6),
            "ev_vs_close_pct": round(ev_c * 100.0, 4),
            "dk_beat_close": ev_c > 0,
            "close_ts_over": o_close[0].isoformat(),
            "close_ts_under": u_close[0].isoformat(),
        })
    else:
        out["close_note"] = "no Pinnacle close pair before puck drop"

    out["profit_1u_dk"] = profit_1u(side["result"], side["dk_price"]) if side["result"] in ("W", "L", "P") else ""
    return out


def summarize(rows, label):
    """Compute the required stats for a set of scored rows (includes excluded)."""
    excl = [r for r in rows if r.get("exclude_reason")]
    kept = [r for r in rows if not r.get("exclude_reason")]
    reasons = Counter(r["exclude_reason"] for r in excl)
    wl = [r for r in kept if r.get("result") in ("W", "L")]
    w = sum(1 for r in wl if r["result"] == "W")
    l = sum(1 for r in wl if r["result"] == "L")
    p = sum(1 for r in kept if r.get("result") == "P")
    units = sum(float(r.get("profit_1u_dk") or 0) for r in wl)
    beat = [r for r in kept if r.get("dk_beat_fair") is True]
    not_beat = [r for r in kept if r.get("dk_beat_fair") is False]
    evs = [float(r["ev_vs_fair_pct"]) for r in kept if r.get("ev_vs_fair_pct") not in (None, "")]
    avg_ev = sum(evs) / len(evs) if evs else None
    share = (len(beat) / len(kept)) if kept else None

    def wl_u(sub):
        g = [r for r in sub if r.get("result") in ("W", "L")]
        ww = sum(1 for r in g if r["result"] == "W")
        ll = sum(1 for r in g if r["result"] == "L")
        uu = sum(float(r.get("profit_1u_dk") or 0) for r in g)
        return ww, ll, uu, len(g)

    bw, bl, bu, bn = wl_u(beat)
    nw, nl, nu, nn = wl_u(not_beat)
    return {
        "label": label,
        "n_input": len(rows),
        "n_matched": len(kept),
        "n_excluded": len(excl),
        "exclude_reasons": dict(reasons),
        "W": w, "L": l, "P": p,
        "units": round(units, 4),
        "share_dk_beat_fair": None if share is None else round(share, 4),
        "n_dk_beat_fair": len(beat),
        "avg_ev_vs_fair_pct": None if avg_ev is None else round(avg_ev, 4),
        "beat_W": bw, "beat_L": bl, "beat_units": round(bu, 4),
        "notbeat_W": nw, "notbeat_L": nl, "notbeat_units": round(nu, 4),
    }


def fmt_summary(s):
    lines = []
    lines.append(f"{s['label']}")
    lines.append(f"  N input {s['n_input']}; matched {s['n_matched']}; excluded {s['n_excluded']}")
    if s["exclude_reasons"]:
        reasons = ", ".join(f"{k}: {v}" for k, v in sorted(s["exclude_reasons"].items(), key=lambda kv: -kv[1]))
        lines.append(f"  excluded by reason: {reasons}")
    lines.append(f"  W-L-P {s['W']}-{s['L']}-{s['P']}; units at DK price {s['units']:+.2f}u")
    if s["n_matched"]:
        share = 100 * s["share_dk_beat_fair"] if s["share_dk_beat_fair"] is not None else 0
        lines.append(
            f"  DK beat Pinnacle fair (snapshot) on {s['n_dk_beat_fair']} of {s['n_matched']} "
            f"({share:.1f}%); average EV vs fair {s['avg_ev_vs_fair_pct']:+.2f}%"
        )
        lines.append(
            f"  sides that beat Pinnacle: {s['beat_W']}-{s['beat_L']}, {s['beat_units']:+.2f}u; "
            f"sides that did not: {s['notbeat_W']}-{s['notbeat_L']}, {s['notbeat_units']:+.2f}u"
        )
    return "\n".join(lines)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fixtures = load_fixtures()
    player_dir, _ = load_player_dir(fixtures)
    team_hist = gather_gate_team_history()
    preview_ids = load_preview_map()
    official_grades = official_graded_lookup()

    majority = build_majority_sides(team_hist)
    official, official_raw = build_official_sides(team_hist, official_grades)

    # cache hist SOG extracts
    sog_cache = {}

    def book_for(fid):
        if fid in sog_cache:
            return sog_cache[fid]
        path = HIST / f"{fid}.json"
        if not path.exists():
            sog_cache[fid] = None
            return None
        rec = load_json(path)
        body = rec.get("body") if isinstance(rec, dict) and "body" in rec else rec
        sog_cache[fid] = extract_sog(body)
        return sog_cache[fid]

    def attach_and_score(sides):
        scored = []
        for s in sides:
            fx = None
            fid = preview_ids.get((s["date"], s["game"]))
            if fid:
                fx = fixtures.get(fid)
            if fx is None and s.get("game"):
                fx = fixture_for_game(s["date"], s["game"], fixtures, {})
            book = book_for(fx["fixtureId"]) if fx else None
            row = score_side(s, book, player_dir, fx)
            if fx:
                row["fixtureId"] = fx["fixtureId"]
                row["puck_drop_utc"] = fx.get("trueStartTime") or fx.get("startTime")
                row["scheduled_start_utc"] = fx.get("startTime")
            scored.append(row)
        return scored

    maj_scored = attach_and_score(majority)
    off_scored = attach_and_score(official)

    # CSV
    fields = [
        "group", "date", "game", "player", "team", "side", "line", "dk_price",
        "snapshot_time_pt", "list_id", "agrees_n", "in_band",
        "pin_player_name", "pin_player_id", "match_note",
        "pin_over_amer_snap", "pin_under_amer_snap", "fair_prob_our",
        "ev_vs_fair_pct", "dk_beat_fair", "pin_favored_side",
        "fair_prob_our_close", "ev_vs_close_pct", "dk_beat_close",
        "result", "profit_1u_dk", "actual", "exclude_reason", "note",
        "fixtureId",
    ]
    csv_path = OUT / "pinnacle_sides.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in maj_scored + off_scored:
            rec = dict(r)
            rec["snapshot_time_pt"] = fmt_pt(r.get("snapshot_utc"))
            rec["side"] = r.get("side")
            rec["line"] = r.get("line")
            rec["in_band"] = r.get("in_band")
            rec["dk_beat_fair"] = r.get("dk_beat_fair")
            rec["pin_favored_side"] = r.get("pin_favored_side")
            rec["dk_beat_close"] = r.get("dk_beat_close")
            w.writerow(rec)

    # Summaries
    groups = []
    groups.append(summarize(maj_scored, "(a) Majority of tests — all graded sides (Nov 5–28)"))
    # breakouts on input majority, but stats on scored-with-same-filter
    def subset(rows, pred):
        return [r for r in rows if pred(r)]

    for n in (4, 5, 6, 7):
        for band, val in (("in-band", True), ("outside-band", False)):
            groups.append(summarize(
                subset(maj_scored, lambda r, n=n, val=val: r.get("agrees_n") == n and r.get("in_band") is val),
                f"(a) exactly {n}/7, {band}",
            ))
    groups.append(summarize(
        subset(maj_scored, lambda r: isinstance(r.get("agrees_n"), int) and r["agrees_n"] >= 5 and r.get("in_band") is True),
        "(a) 5 or more of 7, in-band",
    ))
    groups.append(summarize(off_scored, "(b) Official skipped sides (Fliff-check sides posted Nov 5 on; all lists were NO BETS)"))
    # official card empty
    groups.append(summarize([], "(c) Official card sides from Nov 5 on"))

    # Write summary markdown/text
    summary_path = OUT / "SUMMARY.md"
    text = []
    text.append("# Pinnacle walk-forward score (NHL SOG, paper only)")
    text.append("")
    text.append("Ledger: `/workspace/nhl-sog/majority/graded_sides.csv` (written 2026-11-28 11:43 PM PT).")
    text.append("This file includes NHL.com boxscore corrections (re-pulled by `grade_majority.py` on Nov 28).")
    text.append("Through Nov 27 it is identical to the Tester2 corrected snapshot")
    text.append("`/workspace/bettingapp-export/nhl-sog/majority/graded_sides.csv` (474-443 overall,")
    text.append("exactly 5/7 in-band 83-70 +5.35u, 5-or-more in-band 96-83 +4.41u).")
    text.append("The live ledger also has the Nov 28 slate (88 more sides).")
    text.append("")
    for s in groups:
        text.append(fmt_summary(s))
        text.append("")
    summary_path.write_text("\n".join(text) + "\n")

    # machine-readable summaries
    (OUT / "summaries.json").write_text(json.dumps(groups, indent=2))
    print("\n".join(text))
    print(f"\nWrote {csv_path} and {summary_path}")


if __name__ == "__main__":
    main()

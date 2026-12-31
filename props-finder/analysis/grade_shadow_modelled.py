#!/usr/bin/env python3
"""Grade finished NFL yards model-led shadow sides (paper only; never changes gates)."""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ABMAP = {"WSH": "WAS", "LAR": "LA"}
LEDGER_COLS = [
    "grade_date", "slate_date", "file", "game", "team", "player", "market", "line",
    "side", "book", "price", "model_p", "prob_bucket", "breakeven", "actual",
    "result", "units", "graded_at",
]
MARKET_KEY = {
    "passing": ("pass_yds", "passingYards"),
    "rushing": ("rush_yds", "rushingYards"),
    "receiving": ("reception_yds", "receivingYards"),
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'\-]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()



def fmt_units(u: float) -> str:
    d = Decimal(str(round(float(u), 4))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{d:+.2f}u"

def payout(price: float) -> float:
    return 100 / abs(price) if price < 0 else price / 100


def breakeven(price: float) -> float:
    return abs(price) / (abs(price) + 100) if price < 0 else 100 / (price + 100)


def bucket(mp: float) -> str:
    if mp < 0.60:
        return "55-60"
    if mp < 0.65:
        return "60-65"
    return "65+"


def http_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; shadow-grader/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def sha1_file(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def analysis_rel(analysis_root: str, path: str) -> str:
    return os.path.relpath(path, analysis_root)


def row_key(r: dict) -> tuple:
    # Deduplicate across pass files on the same game/player/market/line/side/book
    return (
        str(r.get("game", "")).strip().lower(),
        str(r.get("player", "")).strip().lower(),
        str(r.get("market", "")).strip().lower(),
        str(r.get("line", "")).strip(),
        str(r.get("side", "")).strip().lower(),
        str(r.get("book", "")).strip().lower(),
    )


def load_ledger(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def parse_box(summary: dict) -> tuple[dict, dict, dict]:
    """Return (box[(team,norm_name)]->market yards, names, meta)."""
    box: dict = {}
    names: dict = {}
    header = summary.get("header") or {}
    comp = (header.get("competitions") or [{}])[0]
    st = ((comp.get("status") or {}).get("type") or {})
    meta = {
        "completed": bool(st.get("completed")),
        "status": st.get("name") or "",
        "detail": st.get("detail") or st.get("shortDetail") or "",
        "scores": {},
        "teams": {},
        "n_stat_athletes": 0,
    }
    for c in comp.get("competitors") or []:
        ab = ABMAP.get(c.get("team", {}).get("abbreviation", ""), c.get("team", {}).get("abbreviation", ""))
        meta["scores"][ab] = c.get("score")
        meta["teams"][c.get("homeAway", "")] = ab
    players = (summary.get("boxscore") or {}).get("players") or []
    meta["any_category"] = {}  # (team, norm name) -> espn athlete id, any stat category (returns, defense, ...)
    for t in players:
        ab = ABMAP.get(t["team"]["abbreviation"], t["team"]["abbreviation"])
        for s in t.get("statistics") or []:
            for a in s.get("athletes") or []:
                meta["any_category"][(ab, norm(a["athlete"]["displayName"]))] = str(a["athlete"].get("id"))
        for s in t.get("statistics") or []:
            mk = MARKET_KEY.get(s.get("name"))
            if not mk:
                continue
            keys = s.get("keys") or []
            for a in s.get("athletes") or []:
                meta["n_stat_athletes"] += 1
                display = a["athlete"]["displayName"]
                n = norm(display)
                stmap = dict(zip(keys, a.get("stats") or []))
                rec = box.setdefault((ab, n), {})
                names[(ab, n)] = display
                try:
                    rec[mk[0]] = float(stmap.get(mk[1], 0) or 0)
                except (TypeError, ValueError):
                    rec[mk[0]] = 0.0
    return box, names, meta


def find_player(box: dict, team: str, player: str):
    p = norm(player)
    team = ABMAP.get(team, team)
    if (team, p) in box:
        return (team, p)
    cands = [
        k
        for k in box
        if k[0] == team
        and (
            k[1].replace(" ", "") == p.replace(" ", "")
            or (k[1].split()[-1] == p.split()[-1] and k[1][0] == p[0])
        )
    ]
    return cands[0] if len(cands) == 1 else None


def event_teams(event: dict) -> dict:
    comp = (event.get("competitions") or [event])[0]
    out = {"id": str(event.get("id") or comp.get("id") or ""), "abbrs": set(), "display": event.get("name") or ""}
    for c in comp.get("competitors") or []:
        ab = ABMAP.get(c.get("team", {}).get("abbreviation", ""), c.get("team", {}).get("abbreviation", ""))
        out["abbrs"].add(ab)
        out[c.get("homeAway", "")] = ab
        out[c.get("homeAway", "") + "_score"] = c.get("score")
    st = (event.get("status") or comp.get("status") or {}).get("type") or {}
    out["completed"] = bool(st.get("completed"))
    out["status"] = st.get("name") or ""
    out["detail"] = st.get("detail") or st.get("shortDetail") or ""
    return out


def fetch_scoreboard_dates(dates: list[str]) -> list[dict]:
    seen = set()
    events = []
    for d in dates:
        url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={d}"
        try:
            sb = http_json(url)
        except Exception as e:
            print(f"WARN scoreboard {d}: {e}", file=sys.stderr)
            continue
        for ev in sb.get("events") or []:
            eid = str(ev.get("id"))
            if eid in seen:
                continue
            seen.add(eid)
            events.append(ev)
    return events


def match_event(events: list[dict], game: str, game_id: str, team: str, rows_teams: set[str]):
    teams = set()
    if game_id:
        parts = game_id.split("_")
        # 2026_12_KC_BUF
        if len(parts) >= 4:
            teams.update(ABMAP.get(p, p) for p in parts[-2:])
    teams.update(ABMAP.get(t, t) for t in rows_teams)
    if team:
        teams.add(ABMAP.get(team, team))
    # parse "Kansas City Chiefs @ Buffalo Bills"
    for ev in events:
        info = event_teams(ev)
        if teams and teams <= info["abbrs"]:
            return ev, info
        # display name fallback
        gnorm = (game or "").replace("@", "at").lower()
        if gnorm and gnorm in (info["display"] or "").replace("@", "at").lower():
            return ev, info
    return None, None


def official_card_note(folder: str) -> str:
    texts = []
    for pat in (
        os.path.join(folder, "*room*.txt"),
        os.path.join(folder, "finalcall_done", "*"),
        os.path.join(folder, "*list.md"),
        os.path.join(folder, "FINALCALL*"),
    ):
        for p in sorted(glob.glob(pat)):
            if os.path.isdir(p):
                continue
            try:
                texts.append(open(p, errors="replace").read())
            except OSError:
                pass
    blob = "\n".join(texts)
    if re.search(r"NO BETS", blob):
        return "NO BETS (0-0)"
    if not blob:
        return "not found in slate folder"
    return "see slate folder (could not auto-parse official card)"


def wl_units(rows: list[dict]):
    action = [r for r in rows if r["result"] in ("win", "loss")]
    w = sum(1 for r in action if r["result"] == "win")
    l = sum(1 for r in action if r["result"] == "loss")
    p = sum(1 for r in rows if r["result"] == "push")
    v = sum(1 for r in rows if r["result"] == "void")
    u = sum(float(r["units"] or 0) for r in rows)
    bes = [float(r["breakeven"]) for r in action]
    hit = (w / len(action)) if action else None
    be = (sum(bes) / len(bes)) if bes else None
    return dict(w=w, l=l, p=p, v=v, u=u, n_action=len(action), hit=hit, be=be)


def split_line(rows: list[dict], key: str) -> str:
    groups = defaultdict(list)
    for r in rows:
        if r["result"] not in ("win", "loss"):
            continue
        groups[r[key]].append(r)
    order = {
        "market": ["pass_yds", "reception_yds", "rush_yds"],
        "side": ["Over", "Under"],
        "prob_bucket": ["55-60", "60-65", "65+"],
    }.get(key, sorted(groups))
    parts = []
    labels = {"pass_yds": "pass", "reception_yds": "rec", "rush_yds": "rush"}
    for k in list(order) + [x for x in groups if x not in order]:
        g = groups.get(k)
        if not g:
            continue
        w = sum(1 for r in g if r["result"] == "win")
        l = len(g) - w
        u = sum(float(r["units"] or 0) for r in g)
        name = labels.get(k, k)
        parts.append(f"{name} {w}-{l} {fmt_units(u)}")
    return ", ".join(parts)


def dedupe(rows: list[dict]) -> list[dict]:
    pref = {"draftkings": 0, "fliff": 1}
    by = defaultdict(list)
    for r in rows:
        by[(r["slate_date"], r["player"].lower(), r["market"], r["side"])].append(r)
    out = []
    for g in by.values():
        g = sorted(g, key=lambda r: pref.get(r["book"], 9))
        out.append(g[0])
    return out


def fmt_record(s: dict, with_be: bool = False) -> str:
    rec = f"{s['w']}-{s['l']}"
    if s["p"]:
        rec += f"-{s['p']}"
    extra = f", {s['v']} void" if s["v"] else ", 0 void"
    units = fmt_units(s["u"])
    txt = f"{rec}{extra}, {units}"
    if with_be and s["n_action"]:
        txt += f", {s['hit']*100:.1f}% vs {s['be']*100:.1f}% avg BE"
        txt += f" ({s['n_action']} action sides)"
    return txt


def side_brief(r: dict) -> str:
    act = r["actual"]
    act_s = str(int(float(act))) if act not in ("", None) else "n/a"
    res = {"win": "W", "loss": "L", "push": "P", "void": "void"}[r["result"]]
    book = "DK" if r["book"] == "draftkings" else r["book"].title()
    mshort = {"pass_yds": "pass", "reception_yds": "rec", "rush_yds": "rush"}[r["market"]]
    return f"{r['player'].title()} {r['side'][0]}{r['line']} {mshort} {book} {act_s} {res}"


def write_notes(path: str, paragraph: str, dry: bool):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = paragraph.rstrip() + "\n"
    if dry:
        print(f"DRY NOTES would append to {path}:", file=sys.stderr)
        print(text, file=sys.stderr)
        return
    header_needed = not os.path.exists(path)
    with open(path, "a") as f:
        if header_needed:
            pass
        f.write(text if text.startswith("- ") else "- " + text)


GAMELOG_URL = "https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/%s/gamelog"
_roster_cache: dict = {}


def espn_team_slug(ab: str) -> str:
    return {"WAS": "wsh", "LA": "lar"}.get(ab, ab.lower())


def resolve_athlete_id(team: str, player: str):
    """ESPN athlete id from the team roster by normalized name (None if not found or ambiguous)."""
    slug = espn_team_slug(team)
    if slug not in _roster_cache:
        try:
            _roster_cache[slug] = http_json(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{slug}/roster")
        except Exception as e:
            print(f"WARN roster {slug}: {e}", file=sys.stderr)
            _roster_cache[slug] = {}
    p = norm(player)
    hits = [a["id"] for g in (_roster_cache[slug].get("athletes") or []) for a in (g.get("items") or []) if norm(a.get("displayName", "")) == p]
    if len(set(hits)) != 1:  # nickname fallback (Mike/Michael): same last name and first initial, unique on the roster
        hits = [a["id"] for g in (_roster_cache[slug].get("athletes") or []) for a in (g.get("items") or [])
                if norm(a.get("displayName", "")).split()[-1:] == p.split()[-1:] and norm(a.get("displayName", ""))[:1] == p[:1]]
    return str(hits[0]) if len(set(hits)) == 1 else None


def played_per_gamelog(athlete_id, event_id):
    """VOID RULE (changed Dec 15, 2026, user approved): void only when the game is missing from the player's ESPN athlete
    gamelog. True = game in gamelog (he played; settle with 0 for a stat with no row), False = missing (did not play),
    None = could not check (keep void and flag)."""
    try:
        d = http_json(GAMELOG_URL % athlete_id)
    except Exception as e:
        print(f"WARN gamelog {athlete_id}: {e}", file=sys.stderr)
        return None
    if not isinstance(d, dict) or "events" not in d:
        return None
    return str(event_id) in {str(x) for x in (d.get("events") or {})}


def void_or_zero(meta: dict, team: str, player: str, event_id: str):
    """Player has no row in the market's stat table. Returns (played: bool|None, how)."""
    n = norm(player)
    team = ABMAP.get(team, team)
    anyc = meta.get("any_category") or {}
    aid = anyc.get((team, n))
    if aid is None:
        c = [v for (tm, nm), v in anyc.items() if tm == team and (nm.replace(" ", "") == n.replace(" ", "") or (nm.split()[-1] == n.split()[-1] and nm[0] == n[0]))]
        aid = c[0] if len(set(c)) == 1 else None
    if aid is not None:
        return True, "in box score (other stat category)"
    aid = resolve_athlete_id(team, player)
    if aid is None:
        return None, "athlete id not resolved"
    pl = played_per_gamelog(aid, event_id)
    return pl, "ESPN gamelog"


def _snap_void(slate_date, market, player, team):
    """Snap-count void reason (2026-12-31) or None. Week from the slate date via the nflverse schedule."""
    try:
        import sys as _sys
        _sys.path.insert(0, "/workspace/nfl-props/sidecars/grading_fixes")
        import snap_participation as _sp
        import pandas as _pd
        sch = _pd.read_parquet("/workspace/nfl-props/data/cache/schedules.parquet")
        sch = sch[sch["season"] == 2026]
        t = ABMAP.get(team, team)
        dt = _pd.Timestamp(slate_date)
        g = _pd.to_datetime(sch["gameday"])
        c = sch[(g >= dt - _pd.Timedelta(days=1)) & (g <= dt + _pd.Timedelta(days=1)) & ((sch["home_team"] == t) | (sch["away_team"] == t))]
        if not len(c):
            return None
        mk = "rec_yds" if market == "reception_yds" else market
        return _sp.offensive_prop_void_reason(int(c["week"].iloc[0]), mk, player_name=player, name=player, team=t)
    except Exception as e:
        print(f"WARN snap participation check {player}: {e}", file=sys.stderr)
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis-root", default="/workspace/props-finder/analysis")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(args.analysis_root)
    ledger_path = os.path.join(root, "shadow_modelled_ledger.csv")
    now = datetime.now(PT)
    graded_at = now.strftime("%Y-%m-%dT%H:%M%z")
    # make -0800 into -08:00
    if len(graded_at) >= 5 and graded_at[-5] in "+-" and ":" not in graded_at[-5:]:
        graded_at = graded_at[:-2] + ":" + graded_at[-2:]
    grade_date = now.strftime("%Y-%m-%d")
    notes_time = now.strftime("%Y-%m-%d %H:%M PT")

    files = sorted(glob.glob(os.path.join(root, "*", "shadow_modelled_*.csv")))
    ledger = load_ledger(ledger_path)
    ledger_keys = {row_key(r) for r in ledger}
    pending_files = []
    for f in files:
        marker = f[:-4] + ".graded" if f.endswith(".csv") else f + ".graded"
        if os.path.exists(marker):
            continue
        pending_files.append(f)

    if not pending_files:
        # nothing ungraded
        return 0

    # collect rows not already in ledger
    work = []  # (path, rel, rows)
    dates = set()
    for f in pending_files:
        rows = list(csv.DictReader(open(f, newline="")))
        rel = analysis_rel(root, f)
        leftover = []
        for r in rows:
            k = row_key({**r, "file": rel})
            if k in ledger_keys:
                continue
            ledger_keys.add(k)
            leftover.append(r)
        if leftover:
            work.append((f, rel, leftover))
            m = re.search(r"shadow_modelled_(\d{8})", os.path.basename(f))
            if m:
                d = m.group(1)
                dates.add(d)
                dt = datetime.strptime(d, "%Y%m%d")
                dates.add((dt + timedelta(days=1)).strftime("%Y%m%d"))
                dates.add((dt - timedelta(days=1)).strftime("%Y%m%d"))
    dates.add(now.strftime("%Y%m%d"))
    if not work:
        return 0

    events = fetch_scoreboard_dates(sorted(dates))
    new_rows = []
    file_reports = []  # for markers/notes
    skipped = []  # unfinished

    for f, rel, rows in work:
        folder = os.path.dirname(f)
        # group by game
        by_game = defaultdict(list)
        for r in rows:
            by_game[(r.get("game") or "", r.get("game_id") or "")].append(r)
        file_new = []
        file_pending = False
        sources = []
        finals = []
        boxes_meta = []
        for (game, gid), grows in by_game.items():
            teams = {r["team"] for r in grows}
            ev, info = match_event(events, game, gid, next(iter(teams)), teams)
            if ev is None:
                file_pending = True
                skipped.append(f"{rel}: no ESPN event for {game or gid}")
                continue
            if not info["completed"]:
                file_pending = True
                skipped.append(f"{rel}: {game} {info['status']} {info['detail']} (not final)")
                continue
            eid = info["id"]
            box_dir = os.path.join(folder, "box")
            box_path = os.path.join(box_dir, f"{eid}.json")
            try:
                summary = http_json(
                    f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={eid}"
                )
            except Exception as e:
                file_pending = True
                skipped.append(f"{rel}: box fetch failed for {eid}: {e}")
                continue
            box, names, meta = parse_box(summary)
            if not meta["completed"]:
                file_pending = True
                skipped.append(f"{rel}: summary for {eid} not final")
                continue
            if meta["n_stat_athletes"] < 1:
                file_pending = True
                skipped.append(f"{rel}: empty box score tables for {eid}")
                continue
            if not args.dry_run:
                os.makedirs(box_dir, exist_ok=True)
                json.dump(summary, open(box_path, "w"))
            else:
                os.makedirs("/tmp/grade_shadow_modelled/box", exist_ok=True)
                json.dump(summary, open(f"/tmp/grade_shadow_modelled/box/{eid}.json", "w"))
            sources.append(f"ESPN box score {eid}")
            away, home = meta["teams"].get("away"), meta["teams"].get("home")
            finals.append(
                f"{away} {meta['scores'].get(away, '?')} @ {home} {meta['scores'].get(home, '?')} final"
            )
            boxes_meta.append(meta)
            # slate date from filename
            m = re.search(r"shadow_modelled_(\d{8})", os.path.basename(f))
            slate = datetime.strptime(m.group(1), "%Y%m%d").strftime("%Y-%m-%d") if m else grade_date
            for r in grows:
                k = find_player(box, r["team"], r["player"])
                line = float(r["line"])
                pr = float(r["price"])
                if k is None:
                    pl, how = void_or_zero(meta, r["team"], r["player"], eid)
                    if pl:
                        act = 0.0  # played, no row in this stat table -> 0
                        res = "push" if act == line else ("win" if (act > line) == (r["side"] == "Over") else "loss")
                    else:
                        res, act = "void", ""
                else:
                    act = box[k].get(r["market"], 0.0)
                    if act == line:
                        res = "push"
                    else:
                        res = "win" if (act > line) == (r["side"] == "Over") else "loss"
                if res in ("win", "loss", "push"):
                    # 2026-12-31 snap-count participation check (user approved Dec 31, 2026; paper only): void an offensive
                    # prop only when nflverse snap counts show 0 offensive, defensive and special-teams snaps.
                    # nfl-props/sidecars/grading_fixes/snap_participation.py
                    _vr = _snap_void(slate, r["market"], r["player"], r["team"])
                    if _vr:
                        res, act = "void", ""
                u = {"win": payout(pr), "loss": -1.0}.get(res, 0.0)
                mp = float(r["model_p"])
                rec = dict(
                    grade_date=grade_date,
                    slate_date=slate,
                    file=rel,
                    game=r["game"],
                    team=r["team"],
                    player=r["player"],
                    market=r["market"],
                    line=line,
                    side=r["side"],
                    book=r["book"],
                    price=pr,
                    model_p=mp,
                    prob_bucket=bucket(mp),
                    breakeven=round(breakeven(pr), 4),
                    actual=act,
                    result=res,
                    units=round(u, 4),
                    graded_at=graded_at,
                )
                file_new.append(rec)
                new_rows.append(rec)
        if file_new and not file_pending:
            file_reports.append(
                dict(
                    path=f,
                    rel=rel,
                    folder=folder,
                    sha1=sha1_file(f),
                    sources=sources,
                    finals=finals,
                    rows=file_new,
                    official=official_card_note(folder),
                )
            )
        elif file_new and file_pending:
            # do not append partial results; wait until the whole file's games are final
            skipped.append(f"{rel}: partial slate ready, holding all rows until every game is final")
            # remove those rows from new_rows
            hold_keys = {row_key(r) for r in file_new}
            new_rows[:] = [r for r in new_rows if row_key(r) not in hold_keys]

    # If nothing graded (all unfinished), stay silent
    if not new_rows:
        if skipped:
            # still silent per routine: send nothing if no ungraded file has finished games
            print("NO_OUTPUT_REASON " + "; ".join(skipped), file=sys.stderr)
        return 0

    # append ledger
    if not args.dry_run:
        exists = os.path.exists(ledger_path)
        # ensure trailing newline
        if exists and os.path.getsize(ledger_path) > 0:
            with open(ledger_path, "rb") as f:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    with open(ledger_path, "ab") as af:
                        af.write(b"\n")
        with open(ledger_path, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=LEDGER_COLS, lineterminator="\n")
            if not exists or os.path.getsize(ledger_path) == 0:
                w.writeheader()
            for r in new_rows:
                w.writerow(r)

        for fr in file_reports:
            marker = fr["path"][:-4] + ".graded"
            src = ", ".join(fr["sources"])
            text = f"graded {notes_time} into shadow_modelled_ledger.csv; sha1 {fr['sha1']}; source {src}\n"
            open(marker, "w").write(text)

    # summaries
    tonight = wl_units(new_rows)
    all_rows = ledger + new_rows
    cum = wl_units(all_rows)
    ded_t = wl_units(dedupe(new_rows))
    ded_c = wl_units(dedupe(all_rows))
    official = file_reports[0]["official"] if file_reports else "n/a"
    finals = "; ".join(dict.fromkeys(x for fr in file_reports for x in fr["finals"]))
    sources = ", ".join(dict.fromkeys(x for fr in file_reports for x in fr["sources"]))
    files_txt = ", ".join(fr["rel"] for fr in file_reports)
    n_files = sum(len(fr["rows"]) for fr in file_reports)

    # side list, unique wording
    briefs = [side_brief(r) for r in new_rows]
    voids = [r for r in new_rows if r["result"] == "void"]
    void_txt = ""
    if voids:
        void_txt = " Voids: " + "; ".join(
            f"{r['player'].title()} ({r['team']}) {r['market']} (not in box score)" for r in voids
        )

    # dates in cum
    dates_s = sorted({r["slate_date"] for r in all_rows})
    def short(d):
        return str(int(d[8:10]))
    months = []
    # "Nov 1-2, 9, 26"
    from collections import OrderedDict
    by_m = OrderedDict()
    for d in dates_s:
        by_m.setdefault(d[:7], []).append(int(d[8:10]))
    mon_name = {"01":"Jan","02":"Feb","03":"Mar","04":"Apr","05":"May","06":"Jun","07":"Jul","08":"Aug","09":"Sep","10":"Oct","11":"Nov","12":"Dec"}
    cum_dates = []
    for ym, days in by_m.items():
        name = mon_name[ym[5:7]]
        # compress consecutive
        parts = []
        run = [days[0]]
        for x in days[1:]:
            if x == run[-1] + 1:
                run.append(x)
            else:
                parts.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]))
                run = [x]
        parts.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]))
        cum_dates.append(f"{name} {', '.join(parts)}")
    cum_span = ", ".join(cum_dates)

    notes_para = (
        f"- {notes_time}: Shadow model-led grading (paper only, no gates changed). "
        f"Graded {files_txt} ({n_files} rows, {finals}) from {sources}. "
        f"Appended to analysis/shadow_modelled_ledger.csv; .graded marker written. "
        f"Tonight {fmt_record(tonight, with_be=True).replace(f' ({tonight["n_action"]} action sides)', '')}. "
        f"Deduped (DK preferred) {fmt_record(ded_t)}. "
        + " ".join(b + "." for b in briefs) + " "
        + (void_txt + " " if void_txt else "")
        + f"By market: {split_line(new_rows, 'market')}. "
        + f"{split_line(new_rows, 'side')}. "
        + f"Bucket {split_line(new_rows, 'prob_bucket')}. "
        + f"Cumulative ({cum_span}) {fmt_record(cum, with_be=True)}; "
        + f"deduped {fmt_record(ded_c)}. "
        + f"Cum by market: {split_line(all_rows, 'market')}. "
        + f"{split_line(all_rows, 'side')}. "
        + f"Bucket {split_line(all_rows, 'prob_bucket')}. "
        + f"Official card: {official}. "
        + f"The evidence bar is about 100 graded action sides before any rule change; this is {cum['n_action']}. No gates changed."
    )

    # write NOTES to slate folders and running nov01 log if present, plus analysis/NOTES.md
    note_targets = set()
    note_targets.add(os.path.join(root, "NOTES.md"))
    for fr in file_reports:
        note_targets.add(os.path.join(fr["folder"], "NOTES.md"))
        nov01 = os.path.join(root, "nov01", "NOTES.md")
        if os.path.exists(nov01):
            note_targets.add(nov01)
    for p in sorted(note_targets):
        write_notes(p, notes_para, args.dry_run)

    # machine-readable summary for the routine / parent DM
    summary = {
        "dry_run": args.dry_run,
        "graded_at": graded_at,
        "files": [fr["rel"] for fr in file_reports],
        "n_rows": n_files,
        "finals": finals,
        "sources": sources,
        "official_card": official,
        "tonight": tonight,
        "tonight_deduped": ded_t,
        "cumulative": cum,
        "cumulative_deduped": ded_c,
        "cum_span": cum_span,
        "tonight_market": split_line(new_rows, "market"),
        "tonight_side": split_line(new_rows, "side"),
        "tonight_bucket": split_line(new_rows, "prob_bucket"),
        "cum_market": split_line(all_rows, "market"),
        "cum_side": split_line(all_rows, "side"),
        "cum_bucket": split_line(all_rows, "prob_bucket"),
        "sides": [
            dict(
                game=r["game"],
                team=r["team"],
                player=r["player"],
                market=r["market"],
                line=r["line"],
                side=r["side"],
                book=r["book"],
                price=r["price"],
                model_p=r["model_p"],
                actual=r["actual"],
                result=r["result"],
                units=r["units"],
                brief=side_brief(r),
            )
            for r in new_rows
        ],
        "notes": notes_para,
        "bar": 100,
        "n_action_cum": cum["n_action"],
    }
    print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

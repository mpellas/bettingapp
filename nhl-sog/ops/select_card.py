#!/usr/bin/env python3
"""Official NHL SOG card selection layer (live since 2026-12-29, user: "Drop the dk no vig test" / "Yes turn it on").

Outside the frozen files: reads the pass sheet written by build_sheet.py and never changes it.
A side is on the official card if
  - agrees_n >= 5 of 7,
  - it cleared every existing gate except the DraftKings blended-EV check, i.e. sheet status 'Fliff check',
    or status 'Skipped' only because 'passes all checks but outside top 5 by edge' (the old top-5 cap is dropped),
    or status 'DK bet',
  - model edge vs DK no-vig >= 5 pts (already enforced by the edge floor for those statuses).
'Fliff check' / outside-top-5 already require: model above no-vig, shop/injury gate, within 12 pts of no-vig,
no slot veto, milestone prices, lineup gate, recent form beats no-vig, not thin edge, not stale lineup, no role veto.

2026-12-29 cardfix (Tester2 review):
  - always reads the RAW sheet in sheets/; a sheets/display/ path is redirected to the raw sheet (refused if missing);
    display status labels ('Not listed', 'Cleared other gates', 'On the card') are mapped back to the raw statuses.
  - on any failure writes "ERROR: <reason>" to the card file and exits 2, so a failure is never read as NONE / no bets.

2027-01-02 1:00 PM PT (user: "O2.5 shouldn't be listed on cards but should still be tracked"):
  - The card's shots picks are overs below 2.5 (in practice Over 1.5). A qualifying over at 2.5 or higher goes to
    paper: picks/<list_id>_paper_overs.txt, logged to shadow/card_overs_paper/forward.csv (idempotent per list_id).
    It stays in the 5+ of 7 grading, the weekly drill and the cards page's "Also at 5+ of 7" list.
  - ABBR gained Winnipeg Jets (WPG): its card lines showed the full team name, which failed the pass self-check.

2026-12-30 6:39 AM PT (user: "Only overs and underdog puck lines"):
  - SOG card = OVERS only. A side that qualifies under the rule above but is an UNDER goes to paper instead:
    picks/<list_id>_paper_unders.txt, and is logged to shadow/card_unders_paper/forward.csv (idempotent per list_id)
    so it can be graded and monitored. Grading of all 5+ of 7 sides (majority/grade_majority.py) reads the sheets and
    is unaffected.
  - Puck line: the paper puck line model's pick (models_extra/puckline/forward_picks.csv) for each game in this pass
    goes on the card when it is the underdog +1.5 side (signed line +1.5 in its snapshot, and the team is not the
    moneyline favorite). Favorite -1.5 picks stay paper. A pick already on an earlier pass's card the same day is not
    repeated. Card line: "- TEAM +1.5 puck line, Away at Home, start PT, model edge +X.X pts"
    window_pass.sh runs models_extra/puckline/score_today.py <date> just before this script (idempotent: a game's first
    valid evaluation is final, already-evaluated games are skipped).
  - Also writes picks/<list_id>_paper_puck.txt: every puck line model pick for this pass's games with its card status.
  - NONE only when there are no qualifying overs and no underdog puck line picks.
  - --dry-run writes the card, card csv, paper files and paper log under scratch_20261230_oversdogs/dryrun/ (or
    --dry-dir DIR) and never touches picks/ or shadow/.

Usage (from nhl-sog/):
  python3 ops/select_card.py YYYYMMDD HHMM [--out PATH] [--dry-run [--dry-dir DIR]]
  python3 ops/select_card.py --sheet sheets/X.xlsx --out PATH [--list-id ID]
Default output: picks/<YYYYMMDD>_<HHMM>_card.txt. Writes one line per side:
  - player (TEAM), Away at Home, start PT, OVER line, agrees N of 7, model +X.X pts vs no-vig, market NN%
  - TEAM +1.5 puck line, Away at Home, start PT, model edge +X.X pts, market NN%
Market NN% is the display-only DK no-vig probability of the side (not a price), added 2026-12-30 3:00 PM PT.
or NONE, or "ERROR: <reason>". Also writes picks/<list_id>_card.csv (card sides plus every side that cleared the other gates, with on_card).
Paper only.
"""
import csv, glob, json, math, os, re, sys
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PT = ZoneInfo("America/Los_Angeles")
OUTSIDE = "passes all checks but outside top"
PUCK_DIR = os.path.join(ROOT, "models_extra", "puckline")
UNDERS_LOG = os.path.join(ROOT, "shadow", "card_unders_paper", "forward.csv")
OVERS_LOG = os.path.join(ROOT, "shadow", "card_overs_paper", "forward.csv")
DRY_DIR_DEFAULT = os.path.join(ROOT, "scratch_20261230_oversdogs", "dryrun")
UNDERS_COLS = ["list_id", "player", "team", "game", "start", "side", "line", "agrees", "edge_pts", "dk_price",
               "written_pt", "result", "units"]
ABBR = {"Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF", "Calgary Flames": "CGY",
        "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL",
        "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL", "Detroit Red Wings": "DET",
        "Edmonton Oilers": "EDM", "Florida Panthers": "FLA", "Los Angeles Kings": "LA", "Minnesota Wild": "MIN",
        "Montreal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
        "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
        "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
        "Seattle Kraken": "SEA", "St. Louis Blues": "STL", "St Louis Blues": "STL", "Tampa Bay Lightning": "TBL",
        "Toronto Maple Leafs": "TOR", "Utah Mammoth": "UTA", "Utah Hockey Club": "UTA",
        "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK", "Washington Capitals": "WSH",
        "Winnipeg Jets": "WPG", "Montréal Canadiens": "MTL", "Arizona Coyotes": "ARI"}   # WPG added 2027-01-02
# puck line model abbreviations that differ from the SOG sheet abbreviations
PUCK_ABBR_FIX = {"SJ": "SJS", "TB": "TBL", "NJ": "NJD"}


class CardError(Exception):
    pass


def raw_sheet_path(sheet):
    """Return the raw sheets/ workbook for a given path; redirect sheets/display/ to sheets/."""
    ap = os.path.abspath(sheet)
    if os.path.basename(os.path.dirname(ap)) == "display":
        raw = os.path.join(os.path.dirname(os.path.dirname(ap)), os.path.basename(ap))
        if not os.path.exists(raw):
            raise CardError(f"display sheet given and raw sheet missing: {raw}")
        print(f"select_card: display sheet given; using raw sheet {raw}", file=sys.stderr)
        return raw
    return ap


def normalize_status(df):
    """Map display-sheet status labels back to raw build_sheet statuses."""
    df = df.copy()
    st = df.status.fillna("").astype(str)
    disp = st.isin(["Not listed", "Cleared other gates", "On the card"])
    if disp.any():
        print(f"select_card: {int(disp.sum())} display-label status rows mapped to raw statuses", file=sys.stderr)
    # 'On the card' may be a former Fliff check or a former outside-top-5 Skipped row; the reason tells which.
    reason = df.status_reason.fillna("").astype(str)
    df.loc[st.isin(["Not listed", "Cleared other gates"]), "status"] = "Fliff check"
    oncard_out = st.eq("On the card") & reason.str.startswith(OUTSIDE)
    df.loc[st.eq("On the card") & ~reason.str.startswith(OUTSIDE), "status"] = "Fliff check"
    df.loc[oncard_out, "status"] = "Skipped"
    known = {"Fliff check", "DK bet", "Skipped"}
    bad = sorted(set(df.status.fillna("").astype(str)) - known)
    if bad:
        raise CardError(f"unknown sheet status values: {bad}")
    return df


def select(df):
    df = df.copy()
    df["edge_pts"] = (df.p_model - df.p_novig) * 100
    reason = df.status_reason.fillna("").astype(str)
    cleared = (df.status.eq("Fliff check") | df.status.eq("DK bet")
               | (df.status.eq("Skipped") & reason.str.startswith(OUTSIDE)))
    df["cleared_other_gates"] = cleared
    agrees = pd.to_numeric(df.agrees_n, errors="coerce").fillna(0)
    df["qualifies"] = cleared & (agrees >= 5) & (df.edge_pts >= 5 - 1e-9)
    # 2026-12-30: overs only on the card; qualifying unders are paper.
    # 2027-01-02: overs at 2.5 and up are paper too (tracked, not carded); the card's shots picks are overs below 2.5.
    is_over = df.side.astype(str).str.upper().eq("OVER")
    low = pd.to_numeric(df.line, errors="coerce") < 2.5
    df["new_card"] = df.qualifies & is_over & low
    df["paper_under"] = df.qualifies & ~is_over
    df["paper_over"] = df.qualifies & is_over & ~low
    df.loc[df.paper_over, "status_reason"] = "tracked, not carded: overs at 2.5 and up are paper only (since Jan 2)"
    return df


def _parse_utc(s):
    s = str(s).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s).astimezone(PT)


def _fmt(dt):
    return dt.strftime("%-I:%M %p PT")


def start_times(gate, date):
    """game -> 'h:mm AM/PM PT'. Saved captures by event id first, then game_starts local lookup
    (captures + picks/graded gameId map), then the NHL API via game_starts (short timeout). No guessing."""
    out = {}
    if gate is None or "game" not in gate:
        return out
    games = gate.drop_duplicates("game")
    if "event" in gate:
        for game, ev in games[["game", "event"]].itertuples(index=False):
            try:
                ev = str(int(ev))
            except Exception:
                ev = str(ev)
            for f in sorted(glob.glob(os.path.join(ROOT, "captures", "20*", f"{ev}_*.json"))):
                try:
                    d = json.load(open(f))
                    if d.get("start_utc"):
                        out[game] = _fmt(_parse_utc(d["start_utc"]))
                        break
                except Exception:
                    continue
    missing = [g for g in games.game if g not in out]
    if missing and "gameId" in gate:
        try:
            sys.path.insert(0, ROOT)
            import game_starts
            local = game_starts._load_local_starts()
            for g in list(missing):
                ids = gate.loc[gate.game == g, "gameId"].dropna().unique()
                for gid in ids:
                    dt = local.get(int(gid))
                    if dt is not None:
                        out[g] = _fmt(dt); break
            missing = [g for g in missing if g not in out]
            for g in list(missing):  # last resort: NHL API (game_starts._nhl_start), best effort
                ids = gate.loc[gate.game == g, "gameId"].dropna().unique()
                for gid in ids:
                    dt = game_starts._nhl_start(int(gid))
                    if dt is not None:
                        out[g] = _fmt(dt); break
        except Exception as e:
            print(f"select_card: start-time fallback failed ({type(e).__name__})", file=sys.stderr)
    return out


def teams(gate):
    """(player, game) -> team name from the gate's team_dfo."""
    out = {}
    if gate is None or "team_dfo" not in gate:
        return out
    for p, g, t in gate[["player", "game", "team_dfo"]].drop_duplicates().itertuples(index=False):
        if isinstance(t, str) and t.strip():
            out[(p, g)] = t.strip()
    return out


def edge_text(row):
    m = re.search(r"model ([+\-\u2212]?\d+(?:\.\d+)?) pts vs no-vig", str(row.get("status_reason", "")))
    if m:
        return m.group(1).replace("\u2212", "-")
    return f"{row.edge_pts:+.1f}"


def _row_start(r, st):
    return st.get(r.game) or (str(r.puck_drop_pt) if pd.notna(r.get("puck_drop_pt")) else "start time n/a")


def card_lines(sel, gate, date, mask="new_card"):
    st, tm = start_times(gate, date), teams(gate)
    lines = []
    for _, r in sel[sel[mask]].sort_values(["game", "player"]).iterrows():
        team = tm.get((r.player, r.game), "")
        ab = ABBR.get(team, team or "?")
        n = int(r.agrees_n)
        lines.append(f"- {r.player} ({ab}), {r.game}, {_row_start(r, st)}, {str(r.side).upper()} {float(r.line):g}, "
                     f"agrees {n} of 7, model {edge_text(r)} pts vs no-vig")
    return lines


def market_text(prob):
    """Whole-percent display of a probability; never used for selection."""
    p = float(prob)
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("invalid probability")
    n = int((Decimal(str(p)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return f", market {n}%"


def sog_market(lid, r, data):
    try:
        if data is None:
            raise ValueError("pass D file unavailable")
        side = str(r.side).upper()
        if side not in ("OVER", "UNDER"):
            raise ValueError("unknown side")
        m = data[(data.player.astype(str) == str(r.player))
                 & (data.game.map(_norm_game) == _norm_game(r.game))
                 & ((pd.to_numeric(data.line, errors="coerce") - float(r.line)).abs() < 1e-9)]
        vals = {float(v) for v in m.nv_over}
        if len(vals) != 1:
            raise ValueError("missing or ambiguous D row")
        nv = vals.pop()
        if not math.isfinite(nv) or not 0 <= nv <= 1:
            raise ValueError("invalid probability")
        return market_text(nv if side == "OVER" else 1 - nv)
    except Exception as e:
        print(f"select_card: WARN market probability for {lid} {r.player} ({type(e).__name__}: {e})", file=sys.stderr)
        return ", market n/a"


def puck_market(d):
    try:
        ev = pd.read_csv(os.path.join(PUCK_DIR, "forward_evals.csv"), dtype={"event": str})
        side = d.get("side")
        if side not in ("home", "away"):
            raise ValueError("unknown puck line side")
        m = ev[(ev.event == str(d.get("event"))) & (ev.game.map(_norm_game) == _norm_game(d["game"]))]
        vals = []
        for _, r in m.iterrows():
            if str(r.get("label", "")) == "FORWARD" and _parse_utc(r.start_utc) == d["start_sort"]:
                vals.append(float(r[f"{side}_nv_p"]))
        if not vals:
            raise ValueError("matching forward evaluation missing")
        return market_text(vals[-1])
    except Exception as e:
        print(f"select_card: WARN puck line market probability for {d.get('team')} ({type(e).__name__}: {e})", file=sys.stderr)
        return ", market n/a"


def _norm_game(g):
    return re.sub(r"\s+", " ", str(g).replace(" @ ", " at ")).strip().lower()


def pass_games(lid, sel):
    """Games scored in this pass: picks/<date>_D_<tag>.csv, else the sheet's games."""
    date = lid[:8]; tag = lid[9:] if len(lid) > 8 else ""
    for p in ([os.path.join(ROOT, "picks", f"{date}_D_{tag}.csv")] if tag else []) + [os.path.join(ROOT, "picks", f"{date}_D.csv")]:
        if os.path.exists(p):
            try:
                gs = pd.read_csv(p).game.dropna().unique().tolist()
                if gs:
                    return gs
            except Exception:
                pass
    return sel.game.dropna().unique().tolist()


def _signed_line_and_dog(pick):
    """(signed line for the picked side, is_underdog) from the pick's own snapshot; falls back to forward_evals."""
    side = str(pick["side"])
    snap = os.path.join(ROOT, str(pick.get("snapshot", "")))
    line = None; dog = None
    try:
        s = json.load(open(snap))
        line = float(s["puckline"][side]["line"])
        ml = s.get("moneyline") or {}
        me = (ml.get(side) or {}).get("american")
        other = (ml.get("away" if side == "home" else "home") or {}).get("american")
        if me is not None and other is not None:
            dog = float(me) > float(other)   # underdog = longer moneyline price than the opponent
    except Exception:
        pass
    if line is None:
        try:
            ev = pd.read_csv(os.path.join(PUCK_DIR, "forward_evals.csv"), dtype={"event": str})
            m = ev[ev.event == str(pick["event"])]
            if len(m):
                line = float(m.iloc[-1][f"{side}_line"])
        except Exception:
            pass
    if line is None:
        line = float(pick["line"])
    if dog is None:
        dog = line > 0
    return line, dog


def puck_picks_for_pass(lid, games):
    """Puck line model picks for this pass's games, each with card status.
    Returns list of dicts: team, game, start, line (signed), edge_pts, underdog, status."""
    fp = os.path.join(PUCK_DIR, "forward_picks.csv")
    if not os.path.exists(fp):
        return []
    p = pd.read_csv(fp, dtype={"event": str})
    if not len(p):
        return []
    want = {_norm_game(g): g for g in games}
    date = lid[:8]
    out = []
    for _, r in p.iterrows():
        key = _norm_game(r.game)
        if key not in want:
            continue
        try:
            st = _parse_utc(r.start_utc)
        except Exception:
            continue
        if st.strftime("%Y%m%d") != date:
            continue
        line, dog = _signed_line_and_dog(r)
        team = str(r.team).strip()
        team = PUCK_ABBR_FIX.get(team, team)
        underdog_plus = line > 0 and abs(abs(line) - 1.5) < 1e-9 and dog
        out.append(dict(team=team, game=want[key], start=_fmt(st), start_sort=st, line=line,
                        edge_pts=float(r.edge) * 100, underdog=underdog_plus,
                        status="card" if underdog_plus else "paper",
                        event=str(r.get("event", "")), side=str(r.get("side", ""))))
    # 2026-12-30 12:49 PM PT (user: "Yes"): underdog +1.5 puck lines go on the card on model edge alone (>= 5 pts over
    # DK no-vig, one side per game), without the frozen paper test's price cutoff. The frozen paper test
    # (forward_picks.csv) is unchanged; these extra card sides come from forward_evals.csv.
    have = {_norm_game(d["game"]) for d in out if d["status"] == "card"}
    try:
        ev = pd.read_csv(os.path.join(PUCK_DIR, "forward_evals.csv"), dtype={"event": str})
    except Exception:
        ev = pd.DataFrame()
    for _, r in ev.iterrows():
        key = _norm_game(r.game)
        if key not in want or key in have or str(r.get("label", "")) != "FORWARD":
            continue
        try:
            st = _parse_utc(r.start_utc)
        except Exception:
            continue
        if st.strftime("%Y%m%d") != date or str(r.get("written_before_start")) != "True":
            continue
        best = None
        for side in ("home", "away"):
            try:
                line, edge = float(r[f"{side}_line"]), float(r[f"{side}_edge"])
            except Exception:
                continue
            if not (abs(line - 1.5) < 1e-9 and edge >= 0.05):
                continue
            team = None; dog = True
            try:
                snap = json.load(open(os.path.join(ROOT, str(r.snapshot))))
                team = snap.get(f"{side}_abbr")
                ml = snap.get("moneyline") or {}
                me = (ml.get(side) or {}).get("american"); other = (ml.get("away" if side == "home" else "home") or {}).get("american")
                if me is not None and other is not None:
                    dog = float(me) > float(other)
            except Exception:
                pass
            if not team or not dog:
                continue
            if best is None or edge > best[1]:
                best = (side, edge, team, line)
        if best:
            team = PUCK_ABBR_FIX.get(best[2], best[2])
            out.append(dict(team=team, game=want[key], start=_fmt(st), start_sort=st, line=best[3],
                            edge_pts=best[1] * 100, underdog=True, status="card",
                            event=str(r.event), side=best[0]))
            have.add(key)
            # separate ledger for edge-only card puck lines (Tester2 Dec 30): judged apart from the frozen paper test
            try:
                if globals().get("_DRY_RUN"):
                    raise StopIteration
                lp = os.path.join(ROOT, "shadow", "card_puck_edge_only", "forward.csv")
                os.makedirs(os.path.dirname(lp), exist_ok=True)
                led = pd.read_csv(lp, dtype={"event": str}) if os.path.exists(lp) else pd.DataFrame()
                if not (len(led) and ((led.event == str(r.event)) & (led.team == team)).any()):
                    snap_side_price = float(r[f"{best[0]}_price"])
                    row = pd.DataFrame([dict(list_id=lid, event=str(r.event), game=want[key], start_utc=r.start_utc, team=team,
                                             side=best[0], line=best[3], price=snap_side_price,
                                             model_p=float(r[f"{best[0]}_model_p"]), nv_p=float(r[f"{best[0]}_nv_p"]),
                                             edge=best[1], snapshot=r.snapshot, result="", units="")])
                    pd.concat([led, row], ignore_index=True).to_csv(lp, index=False)
            except StopIteration:
                pass
            except Exception as e:
                print(f"select_card: WARN edge-only puck ledger ({type(e).__name__})", file=sys.stderr)
    out.sort(key=lambda d: (d["start_sort"], d["game"]))
    return out


def _puck_key(team, game):
    return (team.upper(), _norm_game(game))


PUCK_LINE_RE = re.compile(r"^-?\s*([A-Z]{2,3}) \+1\.5 puck line, (.+?), ")


def earlier_card_puck_keys(lid, out_dir):
    """Puck line picks already on an earlier pass's card the same day (picks/ and the output dir)."""
    date = lid[:8]; tag = lid[9:] if len(lid) > 8 else ""
    keys = set()
    files = set(glob.glob(os.path.join(ROOT, "picks", f"{date}_*_card.txt"))) | set(glob.glob(os.path.join(out_dir, f"{date}_*_card.txt")))
    for f in files:
        m = re.match(rf"{date}_(\d{{4}})_card\.txt$", os.path.basename(f))
        if not m or not tag or m.group(1) >= tag:
            continue
        try:
            txt = open(f).read()
        except Exception:
            continue
        if txt.lstrip().upper().startswith("ERROR"):
            continue
        for ln in txt.splitlines():
            mm = PUCK_LINE_RE.match(ln.strip())
            if mm:
                keys.add(_puck_key(mm.group(1), mm.group(2)))
    return keys


def puck_card_line(d):
    return f"- {d['team']} +1.5 puck line, {d['game']}, {d['start']}, model edge {d['edge_pts']:+.1f} pts"


def _write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def log_paper_unders(rows, log_path, lid):
    """Idempotent per list_id: rows for this list_id are replaced, other lists untouched."""
    os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
    old = []
    if os.path.exists(log_path):
        with open(log_path, newline="") as f:
            old = [r for r in csv.DictReader(f) if r.get("list_id") != lid]
    tmp = log_path + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=UNDERS_COLS)
        w.writeheader()
        for r in old + rows:
            w.writerow({c: r.get(c, "") for c in UNDERS_COLS})
    os.replace(tmp, log_path)


def resolve(argv):
    out = None; sheet = None; lid = None; dry = False; dry_dir = None
    args = list(argv)
    if "--dry-run" in args:
        dry = True
        globals()["_DRY_RUN"] = True; args.remove("--dry-run")
    if "--dry-dir" in args:
        i = args.index("--dry-dir"); dry_dir = args[i + 1]; del args[i:i + 2]
    if "--out" in args:
        i = args.index("--out"); out = args[i + 1]; del args[i:i + 2]
    if "--sheet" in args:
        i = args.index("--sheet"); sheet = args[i + 1]; del args[i:i + 2]
    if "--list-id" in args:
        i = args.index("--list-id"); lid = args[i + 1]; del args[i:i + 2]
    if sheet is None:
        if not args:
            raise CardError("no date or sheet given")
        date = args[0]; hhmm = args[1] if len(args) > 1 else None
        sheet = os.path.join(ROOT, "sheets", f"{date}_D_{hhmm}_picks.xlsx" if hhmm else f"{date}_D_picks.xlsx")
        lid = lid or (f"{date}_{hhmm}" if hhmm else date)
    else:
        if lid is None:
            m = re.search(r"(\d{8})_D(?:_(\d{4}))?_picks", os.path.basename(sheet))
            lid = (m.group(1) + (f"_{m.group(2)}" if m.group(2) else "")) if m else "list"
    if dry:
        d = os.path.abspath(dry_dir or DRY_DIR_DEFAULT)
        if os.path.abspath(d) == os.path.join(ROOT, "picks") or d.startswith(os.path.join(ROOT, "shadow")):
            raise CardError("--dry-dir must not be picks/ or shadow/")
        out = os.path.join(d, f"{lid}_card.txt")
    elif out is None:
        out = os.path.join(ROOT, "picks", f"{lid}_card.txt")
    return sheet, lid, out, dry


def build(sheet, lid, out, dry=False):
    sheet = raw_sheet_path(sheet)
    if not os.path.exists(sheet):
        raise CardError(f"sheet missing: {os.path.relpath(sheet, ROOT)}")
    df = pd.read_excel(sheet, sheet_name=0)
    need = ["status", "status_reason", "p_model", "p_novig", "agrees_n", "player", "side", "line", "game"]
    miss = [c for c in need if c not in df.columns]
    if miss:
        raise CardError(f"sheet missing columns {miss}")
    if len(df) == 0:
        raise CardError("sheet has no rows")
    sel = select(normalize_status(df))
    date = lid[:8]
    gate = None
    tag = lid[9:] if len(lid) > 8 else ""
    for gp in ([os.path.join(ROOT, "picks", f"{date}_D_{tag}_GATE.csv")] if tag else []) + [os.path.join(ROOT, "picks", f"{date}_D_GATE.csv")]:
        if os.path.exists(gp):
            gate = pd.read_csv(gp); break
    out_dir = os.path.dirname(os.path.abspath(out))
    base = os.path.splitext(os.path.abspath(out))[0]
    if base.endswith("_card"):
        stem = base[:-5]
    else:
        stem = os.path.join(out_dir, f"{lid}_card")[:-5]

    over_lines = card_lines(sel, gate, date, "new_card")
    # 2026-12-30 3:00 PM PT: display only; add this same pass's market probability.
    if over_lines:
        dp = os.path.join(ROOT, "picks", f"{date}_D_{tag}.csv" if tag else f"{date}_D.csv")
        try:
            market_data = pd.read_csv(dp)
        except Exception:
            market_data = None
        market_rows = [r for _, r in sel[sel["new_card"]].sort_values(["game", "player"]).iterrows()]
        over_lines = [ln + sog_market(lid, r, market_data) for ln, r in zip(over_lines, market_rows)]
    under_lines = card_lines(sel, gate, date, "paper_under")
    over_paper_lines = card_lines(sel, gate, date, "paper_over")

    # puck line model picks for this pass's games
    puck_note = ""
    try:
        picks = puck_picks_for_pass(lid, pass_games(lid, sel))
    except Exception as e:
        picks = []
        puck_note = f"puck line picks unavailable ({type(e).__name__})"
        print(f"select_card: WARN {puck_note}", file=sys.stderr)
    earlier = earlier_card_puck_keys(lid, out_dir)
    puck_lines = []
    paper_puck = []
    for d in picks:
        if d["status"] == "card" and _puck_key(d["team"], d["game"]) in earlier:
            d["status"] = "already on an earlier card today"
        if d["status"] == "card":
            puck_lines.append(puck_card_line(d) + puck_market(d))
            paper_puck.append(f"- {d['team']} +1.5, {d['game']}, {d['start']}, model edge {d['edge_pts']:+.1f} pts: ON THE CARD")
        elif d["status"].startswith("already"):
            paper_puck.append(f"- {d['team']} +1.5, {d['game']}, {d['start']}, model edge {d['edge_pts']:+.1f} pts: on the card on an earlier pass today (not repeated)")
        else:
            paper_puck.append(f"- {d['team']} {d['line']:+g}, {d['game']}, {d['start']}, model edge {d['edge_pts']:+.1f} pts: paper only (favorite -1.5)")

    lines = over_lines + puck_lines
    text = "\n".join(lines) + "\n" if lines else "NONE\n"
    csv_out = stem + "_card.csv"
    cols = [c for c in ["game", "player", "side", "line", "dk_price", "agrees_n", "edge_pts", "status", "status_reason",
                        "cleared_other_gates", "new_card", "paper_under", "paper_over"] if c in sel]
    os.makedirs(out_dir, exist_ok=True)
    sel[sel.cleared_other_gates | sel.qualifies][cols].rename(columns={"new_card": "on_card"}).to_csv(csv_out, index=False)
    _write(out, text)

    # paper unders
    st, tm = start_times(gate, date), teams(gate)
    written = datetime.now(PT).isoformat(timespec="seconds")
    def paper_rows(mask):
        out_rows = []
        for _, r in sel[sel[mask]].sort_values(["game", "player"]).iterrows():
            team = tm.get((r.player, r.game), "")
            out_rows.append(dict(list_id=lid, player=r.player, team=ABBR.get(team, team or ""), game=r.game,
                                 start=_row_start(r, st), side=str(r.side).upper(), line=f"{float(r.line):g}",
                                 agrees=int(r.agrees_n), edge_pts=f"{r.edge_pts:.1f}",
                                 dk_price=(r.dk_price if "dk_price" in sel and pd.notna(r.dk_price) else ""),
                                 written_pt=written, result="", units=""))
        return out_rows
    rows = paper_rows("paper_under")
    pu = stem + "_paper_unders.txt"
    _write(pu, ("\n".join(under_lines) + "\n") if under_lines else "NONE\n")
    log_path = os.path.join(out_dir, "card_unders_paper_forward.csv") if dry else UNDERS_LOG
    try:
        log_paper_unders(rows, log_path, lid)
    except Exception as e:
        print(f"select_card: WARN paper unders log not written ({type(e).__name__}: {e})", file=sys.stderr)
    po = stem + "_paper_overs.txt"
    _write(po, ("\n".join(over_paper_lines) + "\n") if over_paper_lines else "NONE\n")
    try:
        log_paper_unders(paper_rows("paper_over"), os.path.join(out_dir, "card_overs_paper_forward.csv") if dry else OVERS_LOG, lid)
    except Exception as e:
        print(f"select_card: WARN paper overs log not written ({type(e).__name__}: {e})", file=sys.stderr)
    pp = stem + "_paper_puck.txt"
    _write(pp, ("\n".join(paper_puck) + "\n") if paper_puck else ("NONE\n" if not puck_note else f"UNAVAILABLE: {puck_note}\n"))

    sys.stdout.write(text)
    print(f"select_card: {len(over_lines)} SOG over(s) + {len(puck_lines)} underdog puck line(s) on the card -> {out}; "
          f"{len(under_lines)} paper under(s) -> {pu}; {len(over_paper_lines)} paper over(s) at 2.5+ -> {po}")
    return 0


def main(argv):
    out = None
    try:
        sheet, lid, out, dry = resolve(argv)
        return build(sheet, lid, out, dry)
    except SystemExit:
        raise
    except BaseException as e:
        reason = str(e) if isinstance(e, CardError) else f"{type(e).__name__}: {e}"
        reason = re.sub(r"\s+", " ", reason).strip()[:160] or "unknown error"
        if out is None and "--dry-run" not in argv:
            # try to find the list id anyway so the failure is recorded where readers look
            ids = [a for a in argv if re.fullmatch(r"\d{8}", a)]
            hh = [a for a in argv if re.fullmatch(r"\d{4}", a)]
            if ids:
                out = os.path.join(ROOT, "picks", f"{ids[0]}_{hh[0]}_card.txt" if hh else f"{ids[0]}_card.txt")
        if out:
            try:
                _write(out, f"ERROR: {reason}\n")
            except Exception:
                pass
        print(f"select_card: ERROR: {reason}" + (f" -> {out}" if out else ""), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

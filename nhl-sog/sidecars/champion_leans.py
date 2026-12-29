#!/usr/bin/env python3
"""Champion leans sidecar (read-only on pass files). Informational, not bets.

Usage: python3 sidecars/champion_leans.py <list_id>      e.g. 20261214_1537

A champion lean = a side where the frozen champion c3ab760178 gives P(side) at
least 5.0 points above DraftKings' no-vig probability for that side, AND the
side has an actual posted price (Fliff if offered for this list, else DK),
at any price (price band removed by the user on 2026-12-28). Same 5.0-pt floor as build_sheet.py
assign_status (NOTES.md, commit 3f24324).

Inputs (never re-runs predict.py):
  sheets/<date>_D_<HHMM>_picks.xlsx  Picks sheet: p_model, p_novig, dk_price, status, status_reason
  picks/<date>_D_<HHMM>_GATE.csv     (morning line-capture: picks/<date>_D_GATE.csv) team_dfo, gameId, event, model_hash
  captures/*/<event>_D.json          start_utc
  fliff_prices/<date>_*.csv          Fliff offers tied to this list (list_file)

Outputs:
  picks/<list_id>_leans.txt
  sidecars/champion_leans_forward.csv  (idempotent per list_id: existing rows for the list are kept)
"""
import csv, glob, os, sys, json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
PT = ZoneInfo("America/Los_Angeles")
EDGE_FLOOR = 5.0
LOG = os.path.join("sidecars", "champion_leans_forward.csv")
COLS = ["list_id", "written_utc", "game_id", "start_utc", "written_before_start", "player", "team",
        "side", "line", "model_p", "novig_p", "edge_pts", "dk_price", "fliff_price", "card_status"]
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
        "Winnipeg Jets": "WPG"}


def amer(v):
    if v is None:
        return None
    s = str(v).strip().replace("+", "")
    if s in ("", "nan", "None"):
        return None
    return int(round(float(s)))


def fmt_price(p):
    return "" if p is None else (f"+{p}" if p > 0 else str(p))


def find_inputs(list_id):
    day, hhmm = list_id.split("_")
    sheet = f"sheets/{day}_D_{hhmm}_picks.xlsx"
    gate = f"picks/{day}_D_{hhmm}_GATE.csv"
    if not os.path.exists(gate):
        # morning line-capture pass writes unstamped D / GATE files
        g2 = f"picks/{day}_D_GATE.csv"
        if os.path.exists(g2):
            gate = g2
    if not os.path.exists(sheet):
        s2 = f"sheets/{day}_D_picks.xlsx"
        if os.path.exists(s2):
            sheet = s2
        else:
            sys.exit(f"no sheet for {list_id}")
    return day, hhmm, sheet, gate


def load_gate(gate, sheet_games):
    rows = list(csv.DictReader(open(gate)))
    rows = [r for r in rows if r["game"].strip() in sheet_games]
    idx = {}
    for r in rows:
        idx[(r["player"].strip(), float(r["line"]), r["game"].strip())] = r
    return idx


def start_for(event):
    for f in glob.glob(f"captures/*/{event}_D.json") + glob.glob(f"captures/*/{event}_*.json"):
        try:
            d = json.load(open(f))
            if d.get("start_utc"):
                return d["start_utc"]
        except Exception:
            pass
    return None


def parse_utc(s):
    s = s.replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


import importlib.util as _bd_util
_bd_spec = _bd_util.spec_from_file_location("book_display", "/workspace/nhl-sog/ops/book_display.py")
_bd = _bd_util.module_from_spec(_bd_spec)
_bd_spec.loader.exec_module(_bd)

def fliff_for(day, list_id, player, side, line):
    if _bd.list_paused(list_id):
        return False, None, ""
    """Return (checked, offered_price_or_None, status)."""
    checked, price, status = False, None, ""
    for f in sorted(glob.glob(f"fliff_prices/{day}_*.csv")):
        for r in csv.DictReader(open(f)):
            lf = (r.get("list_file") or "").replace("_D_", "_")
            if not lf.startswith(list_id):
                continue
            if r["player"].strip() != player or r["side"].strip().upper() != side or abs(float(r["line"]) - line) > 1e-9:
                continue
            checked = True
            st = (r.get("fliff_status") or "").strip()
            p = amer(r.get("fliff_price"))
            if st.lower() == "offered" and p is not None:
                fl = r.get("fliff_line")
                if fl not in (None, "") and abs(float(fl) - line) > 1e-9:
                    status = f"offered at different line {fl}"
                else:
                    price, status = p, "offered"
            else:
                status = st or "not offered"
    return checked, price, status


def card_status(list_id, player, side, status, reason):
    for r in csv.DictReader(open("card_decisions.csv")):
        if r.get("list") == list_id and (r.get("player") or "").strip() == player and (r.get("side") or "").strip().upper() == side \
                and (r.get("decision") or "").strip().lower() == "card":
            return "on card"
    if status == "Skipped":
        return f"skipped: {reason}"
    return f"not on card: sheet status {status} ({reason})"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    list_id = sys.argv[1]
    import openpyxl
    day, hhmm, sheet, gate = find_inputs(list_id)
    ws = openpyxl.load_workbook(sheet, read_only=True)["Picks"]
    rows = list(ws.iter_rows(values_only=True))
    h = rows[0]
    picks = [dict(zip(h, r)) for r in rows[1:] if r[2] is not None]
    games = {str(p["game"]).strip() for p in picks}
    G = load_gate(gate, games)
    sheet_written = datetime.fromtimestamp(os.path.getmtime(sheet), timezone.utc)

    leans, warn = [], []
    for p in picks:
        player, side, line = str(p["player"]).strip(), str(p["side"]).strip().upper(), float(p["line"])
        game = str(p["game"]).strip()
        g = G.get((player, line, game))
        pm, pn = float(p["p_model"]), float(p["p_novig"])
        if g is not None:
            if g.get("model_hash") and str(g["model_hash"]).split("+")[0] != "c3ab760178":
                warn.append(f"{player}: model_hash {g['model_hash']} is not champion")
            mo, no = float(g["p_model_over"]), float(g["nv_over"])
            gm, gn = (mo, no) if side == "OVER" else (1 - mo, 1 - no)
            if abs(gm - pm) > 0.0015 or abs(gn - pn) > 0.0015:
                warn.append(f"{player} {side} {line}: sheet vs GATE probability mismatch")
            pm, pn = gm, gn
        else:
            warn.append(f"{player} {side} {line}: not in GATE; using sheet (3-decimal) probabilities")
        edge = (pm - pn) * 100
        if edge < EDGE_FLOOR - 1e-9:
            continue
        dk = amer(p["dk_price"])
        checked, fp, fst = fliff_for(day, list_id, player, side, line)
        band_price = fp if fp is not None else dk
        if band_price is None:
            continue
        team = (g or {}).get("team_dfo", "").strip()
        event = (g or {}).get("event", "")
        gid = (g or {}).get("gameId", "")
        start = start_for(event) if event else None
        leans.append(dict(player=player, team=team, game=game, side=side, line=line, model_p=pm, novig_p=pn,
                          edge=edge, dk=dk, fliff_checked=checked, fliff=fp, fliff_status=fst,
                          game_id=gid, start_utc=start or "",
                          card=card_status(list_id, player, side, str(p["status"]), str(p["status_reason"] or ""))))
    leans.sort(key=lambda x: -x["edge"])

    head = "Champion leans (informational, not bets)"
    out = [f"{head}: {len(leans)}" if leans else f"{head}: none"]
    for x in leans:
        if x["start_utc"]:
            st = parse_utc(x["start_utc"]).astimezone(PT)
            stxt = st.strftime("%-I:%M %p PT")
        else:
            stxt = "start n/a"
        tm = ABBR.get(x["team"], x["team"] or "?")
        if x["fliff"] is not None:
            fl = f", Fliff {fmt_price(x['fliff'])}"
        elif x["fliff_checked"]:
            fl = f", Fliff checked: {x['fliff_status']}"
        else:
            fl = ", Fliff not checked"
        if _bd.paused():
            fl = ""
            card = _bd.clean_line(x["card"])
        else:
            card = x["card"]
        out.append(f"- {x['player']} ({tm}), {x['game'].replace(' at ', ' @ ')}, {stxt}, {x['side']} {x['line']}, "
                   f"model {x['model_p']*100:.1f}% vs no-vig {x['novig_p']*100:.1f}% (+{x['edge']:.1f} pts), "
                   f"DK {fmt_price(x['dk'])}{fl}, {card}")
    for w in warn:
        out.append(f"  [note] {w}")
    txt = "\n".join(out) + "\n"
    with open(f"picks/{list_id}_leans.txt", "w") as f:
        f.write(txt)

    existing = []
    if os.path.exists(LOG):
        existing = list(csv.DictReader(open(LOG)))
    if not any(r["list_id"] == list_id for r in existing):
        now = datetime.now(timezone.utc)
        new = not os.path.exists(LOG)
        with open(LOG, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            if new:
                w.writeheader()
            for x in leans:
                before = ""
                if x["start_utc"]:
                    before = str(sheet_written < parse_utc(x["start_utc"]))
                w.writerow({"list_id": list_id, "written_utc": sheet_written.isoformat(timespec="seconds"),
                            "game_id": x["game_id"], "start_utc": x["start_utc"], "written_before_start": before,
                            "player": x["player"], "team": x["team"], "side": x["side"], "line": x["line"],
                            "model_p": f"{x['model_p']:.6f}", "novig_p": f"{x['novig_p']:.6f}",
                            "edge_pts": f"{x['edge']:.2f}", "dk_price": fmt_price(x["dk"]),
                            "fliff_price": fmt_price(x["fliff"]), "card_status": x["card"]})
    sys.stdout.write(txt)


if __name__ == "__main__":
    main()

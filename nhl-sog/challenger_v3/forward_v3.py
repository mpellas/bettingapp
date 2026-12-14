#!/usr/bin/env python3
"""Forward-only nightly for challenger v3 + two paper shadow lists + forward tags (paper only).

  forward_v3.py [YYYYMMDD ...]   process those dates (default: every date from 20261130 through today PT)
  forward_v3.py --from-raw       rebuild forward_log / shadows / tags from forward_raw/ only (no model, no network)

1. forward_log.csv: one row per player-line from the LATEST in-window pass (picks/<date>_D_<HHMM>.csv) that holds
   that player-game. Probabilities for every v3 variant are computed once (fits use only data dated before the slate
   date) and never rewritten; grading columns fill in once the game is final (free NHL.com boxscore).
2. /workspace/nhl-sog/shadow/skip_over25/ and shadow/skip_home_under/: the majority list (4+ of 7 on the window
   sheets, deduped earliest pass, posted Fliff price else DK, exactly as majority/grade_majority.py) minus OVER 2.5
   sides, and minus UNDER sides of home-team players. Graded from the same boxscores at the captured price.
3. forward_tags.csv: every majority row (in-band flagged) tagged with home_away, line, side, line_side.
Forward only: dates < 20261130 are never written. No Odds API, no Fliff, no frozen file touched, no routine changed.
"""
import argparse, glob, json, os, re, sys, time, hashlib
from datetime import date, datetime, timedelta
import urllib.request
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v3core as V

ROOT, CFG = V.ROOT, V.CFG
FWD_FROM = CFG["forward_from"]
OUT = HERE
SH_ROOT = os.path.join(ROOT, "shadow")
# TEST ONLY: V3_TEST_DIR redirects every output (log, tags, raw, shadows) and V3_TEST_FROM moves the start date,
# so the pipeline can be exercised on past slates without writing any real forward file.
if os.environ.get("V3_TEST_DIR"):
    OUT = SH_ROOT = os.environ["V3_TEST_DIR"]
    FWD_FROM = os.environ.get("V3_TEST_FROM", FWD_FROM)
FRAW = os.path.join(OUT, "forward_raw")
BOX = os.path.join(FRAW, "box")
LOG = os.path.join(OUT, "forward_log.csv")
TAGS = os.path.join(OUT, "forward_tags.csv")
SUMMARY = os.path.join(OUT, "forward_summary.md")
SH = {"skip_over25": os.path.join(SH_ROOT, "skip_over25"),
      "skip_home_under": os.path.join(SH_ROOT, "skip_home_under")}
PASS_RE = re.compile(r"^(\d{8})_D_(\d{4})\.csv$")
UA = {"User-Agent": "Mozilla/5.0"}
FINAL = {"OFF", "FINAL"}
PROB_COLS = ["p_champ", "p_A", "p_A_Bnb", "p_AB", "p_AC", "p_ABC", "p_ABCD"]
LOG_COLS = ["date", "pass_id", "gameId", "game", "nhl_id", "player", "team", "home_away", "arena", "line", "over", "under",
            "nv_over", "mu", "fA", "mu_A", "fC", "mu_AC"] + PROB_COLS + ["hist_through", "scored_at_pt", "actual", "result", "y_over"]


def now_pt():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def iso(d):
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}"


def get_json(url, retries=3):
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e; time.sleep(2 + i)
    raise RuntimeError(f"GET {url} failed: {last}")


# ---------------------------------------------------------------- boxscores (free NHL.com), cached raw JSON
def box_for_date(d, offline=False):
    """{gameId: {'final': bool, 'home': abbrev, 'away': abbrev, 'sog': {pid: sog}, 'team': {pid: abbrev}}}."""
    os.makedirs(BOX, exist_ok=True)
    out = {}
    have_cached = any(json.load(open(f)).get("_slate_date") == d for f in glob.glob(os.path.join(BOX, "*.json")))
    fresh = d >= (date.today() - timedelta(days=3)).strftime("%Y%m%d")   # NHL corrects boxes for a few days
    if not offline and (fresh or not have_cached):
        try:
            score = get_json(f"https://api-web.nhle.com/v1/score/{iso(d)}")
            for g in score.get("games") or []:
                gid = int(g["id"]); st = str(g.get("gameState") or "")
                fp = os.path.join(BOX, f"{gid}.json")
                if not (st in FINAL or st.startswith("FINAL")):
                    continue
                if os.path.exists(fp) and not fresh:
                    continue
                b = get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore")
                bs = str(b.get("gameState") or "")
                if bs in FINAL or bs.startswith("FINAL"):
                    b["_slate_date"] = d
                    tmp = fp + ".tmp"; json.dump(b, open(tmp, "w")); os.replace(tmp, fp)
        except Exception as e:
            print(f"warning: box pull for {d}: {e}", file=sys.stderr)
    for fp in glob.glob(os.path.join(BOX, "*.json")):
        b = json.load(open(fp))
        if b.get("_slate_date") != d:
            continue
        gid = int(b["id"]); rec = {"final": True, "home": b["homeTeam"]["abbrev"], "away": b["awayTeam"]["abbrev"], "sog": {}, "team": {}}
        pbg = b.get("playerByGameStats") or {}
        for side, ab in (("homeTeam", rec["home"]), ("awayTeam", rec["away"])):
            for grp in ("forwards", "defense"):
                for p in (pbg.get(side) or {}).get(grp) or []:
                    if p.get("playerId") is not None and p.get("sog") is not None:
                        rec["sog"][int(p["playerId"])] = int(p["sog"]); rec["team"][int(p["playerId"])] = ab
        out[gid] = rec
    return out


# ---------------------------------------------------------------- pass rows: latest in-window pass per player-game
def pass_rows(d):
    files = []
    for f in glob.glob(os.path.join(ROOT, "picks", f"{d}_D_*.csv")):
        m = PASS_RE.match(os.path.basename(f))
        if m:
            files.append((m.group(2), f))
    fr = []
    for hhmm, f in sorted(files):
        p = pd.read_csv(f)
        if p.empty:
            continue
        p["pass_id"] = f"{d}_{hhmm}"
        fr.append(p)
    if not fr:
        return pd.DataFrame()
    P = pd.concat(fr, ignore_index=True)
    last = P.groupby(["gameId", "nhl_id"]).pass_id.transform("max")
    P = P[P.pass_id == last].drop_duplicates(["gameId", "nhl_id", "line"], keep="last")
    return P


def result_of(actual, line):
    if pd.isna(actual):
        return "VOID_dnp"
    return "PUSH" if actual == line else ("OVER" if actual > line else "UNDER")


# ---------------------------------------------------------------- scoring
def graded_walk(panel, hist, tg, upto):
    """p_ABC on official graded/ OK rows dated < upto, walk-forward (training data for layer D)."""
    fr = []
    for f in sorted(glob.glob(os.path.join(ROOT, "graded", "2026*.csv"))):
        b = os.path.basename(f)
        if b != b[:8] + ".csv" or not b[:8].isdigit() or b[:8] >= upto:
            continue
        g = pd.read_csv(f); g = g[g.status == "OK"].copy(); g["_date"] = b[:8]
        fr.append(g[["_date", "gameId", "nhl_id", "line", "nv_over", "mu", "actual"]])
    if not fr:
        return pd.DataFrame(columns=["_date", "p_ABC", "nv_over", "line", "y"])
    g = pd.concat(fr, ignore_index=True)
    H = hist[["playerId", "gameId", "homeRoad", "teamAbbrev", "opponentTeamAbbrev"]].drop_duplicates(["playerId", "gameId"]).rename(columns={"playerId": "nhl_id"})
    g = g.merge(H, on=["nhl_id", "gameId"], how="inner")
    g["home"] = (g.homeRoad == "H").astype(int); g["arena"] = np.where(g.home == 1, g.teamAbbrev, g.opponentTeamAbbrev)
    g["y"] = (g.actual > g.line).astype(float)
    out, ghist = [], pd.DataFrame(columns=["p_ABC", "nv_over", "line", "y"])
    for d in sorted(g._date.unique()):
        gd = g[g._date == d].reset_index(drop=True)
        p, _ = V.score_date(iso(d), gd, panel, hist, tg, ghist)
        gd["p_ABC"] = p.p_ABC.values
        ok = gd[gd.actual != gd.line]
        ghist = pd.concat([ghist, ok[["p_ABC", "nv_over", "line", "y"]]], ignore_index=True)
        out.append(gd)
    G = pd.concat(out, ignore_index=True)
    return G[G.actual != G.line]


def score_forward(dates, offline):
    old = pd.read_csv(LOG, dtype={"date": str, "pass_id": str}) if os.path.exists(LOG) else pd.DataFrame(columns=LOG_COLS)
    have = set(zip(old.date.astype(str), old.gameId.astype(int), old.nhl_id.astype(int), old.line.astype(float))) if len(old) else set()
    todo = {}
    boxes = {}
    for d in dates:
        P = pass_rows(d)
        if P.empty:
            continue
        boxes[d] = box_for_date(d, offline)
        P = P[[int(g) in boxes[d] for g in P.gameId]]          # only games that are final (so home/away + grade are known)
        P = P[[(d, int(r.gameId), int(r.nhl_id), float(r.line)) not in have for r in P.itertuples()]]
        if len(P):
            todo[d] = P
    new = []
    if todo:
        panel, hist = V.build_panel_from_data()
        panel, tg = V.add_panel_A(panel, hist)
        hist_through = str(hist.gameDate.max())
        G = graded_walk(panel, hist, tg, max(todo))
        for d, P in sorted(todo.items()):
            bx = boxes[d]
            P = P.copy()
            P["team"] = [bx[int(g)]["team"].get(int(p)) for g, p in zip(P.gameId, P.nhl_id)]
            # DNP: fall back to the player's last box-score team in history (pre-game info)
            last_team = hist[hist.gameDate < iso(d)].groupby("playerId").teamAbbrev.last()
            P["team"] = [t if isinstance(t, str) and t else last_team.get(int(p)) for t, p in zip(P.team, P.nhl_id)]
            P["home"] = [1 if t == bx[int(g)]["home"] else 0 if t == bx[int(g)]["away"] else -1 for t, g in zip(P.team, P.gameId)]
            P = P[P.home >= 0].reset_index(drop=True)
            if P.empty:
                continue
            P["arena"] = [bx[int(g)]["home"] for g in P.gameId]
            gh = G[G._date < d][["p_ABC", "nv_over", "line", "y"]]
            out, params = V.score_date(iso(d), P, panel, hist, tg, gh)
            P = pd.concat([P, out[[c for c in out.columns if c not in P.columns]]], axis=1)
            P["home_away"] = np.where(P.home == 1, "home", "away")
            P["date"] = d; P["hist_through"] = hist_through; P["scored_at_pt"] = now_pt()
            rd = os.path.join(FRAW, d); os.makedirs(rd, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            P[[c for c in LOG_COLS if c in P.columns] + ["home"]].to_csv(os.path.join(rd, f"scored_{stamp}.csv"), index=False, float_format="%.10g")
            json.dump({k: {str(kk): vv for kk, vv in v.items()} for k, v in params.items()}, open(os.path.join(rd, f"params_{stamp}.json"), "w"), default=float, indent=1)
            new.append(P)
    L = pd.concat([old] + [p[[c for c in LOG_COLS if c in p.columns]] for p in new], ignore_index=True) if new else old
    return L, boxes


def grade_log(L, dates, offline, boxes=None):
    boxes = dict(boxes or {})
    for d in sorted(set(L.date.astype(str))):
        if d not in boxes:
            boxes[d] = box_for_date(d, offline=offline or d not in dates)
    act = []
    for r in L.itertuples():
        b = boxes.get(str(r.date), {}).get(int(r.gameId))
        act.append(b["sog"].get(int(r.nhl_id), np.nan) if b else np.nan)
    L["actual"] = act
    L["result"] = [result_of(a, l) if not pd.isna(a) or int(g) in boxes.get(str(dd), {}) else "pending"
                   for a, l, g, dd in zip(L.actual, L.line, L.gameId, L.date)]
    L["y_over"] = np.where(L.result == "OVER", 1, np.where(L.result == "UNDER", 0, np.nan))
    return L, boxes


# ---------------------------------------------------------------- majority shadows + tags
def majority_sides(dates):
    cwd = os.getcwd()
    sys.path.insert(0, os.path.join(ROOT, "majority"))
    import grade_majority as gm                       # import only: collect() reads sheets/picks/fliff_prices
    os.chdir(cwd)
    os.chdir(ROOT)
    try:
        sides, _, _ = gm.collect(dates)
    finally:
        os.chdir(cwd)
    return sides


def grade_sides(S, boxes):
    def units(price, hit):
        if pd.isna(price):
            return np.nan
        price = float(price); return (100 / -price if price < 0 else price / 100) if hit else -1.0
    acts, res, us, ha = [], [], [], []
    for r in S.itertuples():
        b = boxes.get(str(r.date), {}).get(int(r.gameId)) if pd.notna(r.gameId) else None
        team = b["team"].get(int(r.nhl_id)) if (b and pd.notna(r.nhl_id)) else None
        ha.append("home" if (b and team == b["home"]) else "away" if (b and team == b["away"]) else "unknown")
        if not b:
            acts.append(np.nan); res.append("pending"); us.append(np.nan); continue
        a = b["sog"].get(int(r.nhl_id)) if pd.notna(r.nhl_id) else None
        if a is None or a == r.line:
            acts.append(a if a is not None else np.nan); res.append("void"); us.append(np.nan); continue
        hit = a > r.line if r.side == "OVER" else a < r.line
        acts.append(a); res.append("W" if hit else "L"); us.append(units(r.price, hit))
    S = S.copy()
    S["home_away"], S["actual"], S["result"], S["units"] = ha, acts, res, us
    # DNP / unknown team from box: fall back to the last team in the pass D file's game string is not reliable; keep unknown
    return S


def tally(df, label):
    g = df[df.result.isin(["W", "L"])]
    ib = g[g.in_band.astype(str) == "True"]
    def wl(x):
        return f"{(x.result == 'W').sum()}-{(x.result == 'L').sum()}", round(float(x.units.sum()), 2), len(x)
    a, b = wl(g), wl(ib)
    return {"list": label, "graded": a[2], "W-L": a[0], "units": a[1], "in_band_graded": b[2], "in_band_W-L": b[0], "in_band_units": b[1],
            "void": int((df.result == "void").sum()), "pending": int((df.result == "pending").sum())}


def shadows_and_tags(S):
    S = S.sort_values(["date", "list_id", "game", "player", "side", "line"]).reset_index(drop=True)
    S["line_side"] = S.side + " " + S.line.map(lambda x: f"{x:.1f}")
    S["is_over25"] = (S.side == "OVER") & (S.line == 2.5)
    S["is_home_under"] = (S.side == "UNDER") & (S.home_away == "home")
    tags = S[["date", "list_id", "appeared_on", "game", "gameId", "nhl_id", "player", "side", "line", "line_side", "home_away",
              "agrees_n", "price", "price_source", "in_band", "is_over25", "is_home_under", "actual", "result", "units"]]
    tags.to_csv(TAGS, index=False)
    lists = {"majority (baseline, 4+ of 7)": S, "skip_over25": S[~S.is_over25], "skip_home_under": S[~S.is_home_under]}
    rows = [tally(v, k) for k, v in lists.items()]
    T = pd.DataFrame(rows)
    for name, sub in (("skip_over25", lists["skip_over25"]), ("skip_home_under", lists["skip_home_under"])):
        os.makedirs(SH[name], exist_ok=True)
        sub.drop(columns=["is_over25", "is_home_under"]).to_csv(os.path.join(SH[name], "graded_sides.csv"), index=False)
        g = sub[sub.result.isin(["W", "L"])]
        by_day = g.groupby("date").apply(lambda x: pd.Series({"W": (x.result == "W").sum(), "L": (x.result == "L").sum(),
                                                              "units": round(x.units.sum(), 2)}), include_groups=False) if len(g) else pd.DataFrame()
        if len(by_day):
            by_day["cum_units"] = by_day.units.cumsum().round(2)
        rule = "minus OVER 2.5 sides" if name == "skip_over25" else "minus UNDER sides of home-team players (all lines)"
        txt = [f"# Paper shadow: majority list {rule}", "",
               f"Paper only, forward from {FWD_FROM}. Majority list = 4+ of 7 on the window sheets, deduped to the earliest pass, "
               "price = posted Fliff price when captured else DK list price (same as majority/grade_majority.py). Graded from free "
               "NHL.com boxscores. Built by /workspace/nhl-sog/challenger_v3/forward_v3.py; not a rule change; goal ~100 graded sides.",
               f"Updated {now_pt()} PT.", "", "## Running tally (same dates, all three lists)", "", T.to_markdown(index=False), "",
               "## By day", "", by_day.to_markdown() if len(by_day) else "(no graded sides yet)", ""]
        open(os.path.join(SH[name], "TALLY.md"), "w").write("\n".join(txt))
    return T


def summarize(L):
    g = L[L.result.isin(["OVER", "UNDER"])].copy()
    lines = [f"# challenger v3 forward summary (paper only, dates >= {FWD_FROM})", f"Updated {now_pt()} PT. Graded player-lines: {len(g)}", ""]
    if len(g) == 0:
        open(SUMMARY, "w").write("\n".join(lines + ["No graded forward rows yet."])); return
    y = g.y_over.values.astype(float)
    rows = []
    for c in PROB_COLS:
        p = np.clip(g[c].values.astype(float), 1e-6, 1 - 1e-6)
        ll = float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()); br = float(((p - y) ** 2).mean())
        over = p >= g.nv_over.values
        price = np.where(over, g.over.astype(float), g.under.astype(float))
        ps = np.where(over, p, 1 - p); nvs = np.where(over, g.nv_over, 1 - g.nv_over)
        hit = np.where(over, y == 1, y == 0)
        dec = np.where(price < 0, 1 + 100 / np.abs(price), 1 + price / 100)
        r = {"variant": c[2:], "n": len(g), "logloss": round(ll, 4), "brier": round(br, 4)}
        for k, sel in (("nv5", (price >= -150) & (ps - nvs >= 0.05)), ("ev5", (price >= -150) & (ps * dec - 1 >= 0.05))):
            u = np.where(hit[sel], dec[sel] - 1, -1.0)
            r[f"{k}_n"] = int(sel.sum()); r[f"{k}_W-L"] = f"{int(hit[sel].sum())}-{int((~hit[sel]).sum())}"; r[f"{k}_units"] = round(float(u.sum()), 2)
        rows.append(r)
    lines += [pd.DataFrame(rows).to_markdown(index=False), "",
              "In band = DK price >= -150 on the model's side; flat 1u at the captured DK pass price. Only these forward rows count as a test."]
    open(SUMMARY, "w").write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dates", nargs="*")
    ap.add_argument("--from-raw", action="store_true", help="no network, no model: regrade from forward_raw/ only")
    a = ap.parse_args()
    today = date.today().strftime("%Y%m%d")
    if a.dates:
        dates = sorted(d for d in a.dates if d >= FWD_FROM)
    else:
        dates, d0 = [], datetime.strptime(FWD_FROM, "%Y%m%d").date()
        while d0.strftime("%Y%m%d") <= today:
            dates.append(d0.strftime("%Y%m%d")); d0 += timedelta(days=1)
    if not dates:
        print("nothing to do: forward dates start", FWD_FROM); return
    if a.from_raw:
        fr = [pd.read_csv(f, dtype={"date": str, "pass_id": str}) for f in sorted(glob.glob(os.path.join(FRAW, "2*", "scored_*.csv")))]
        L = pd.concat(fr, ignore_index=True).drop_duplicates(["date", "gameId", "nhl_id", "line"], keep="first") if fr else pd.DataFrame(columns=LOG_COLS)
        L = L[[c for c in LOG_COLS if c in L.columns]]
        boxes = {}
    else:
        L, boxes = score_forward(dates, offline=False)
    L = L[L.date.astype(str) >= FWD_FROM]
    L, boxes = grade_log(L, dates, a.from_raw, boxes)
    for c in ["gameId", "nhl_id", "line", "over", "under", "nv_over", "mu", "fA", "mu_A", "fC", "mu_AC", "actual", "y_over"] + PROB_COLS:
        L[c] = pd.to_numeric(L[c], errors="coerce")
    L = L.sort_values(["date", "gameId", "nhl_id", "line"])[LOG_COLS]
    tmp = LOG + ".tmp"; L.to_csv(tmp, index=False, float_format="%.10g"); os.replace(tmp, LOG)
    summarize(L)
    # shadows + tags
    S = majority_sides(sorted(set(dates) | set(L.date.astype(str))))
    S = S[S.date.astype(str) >= FWD_FROM] if len(S) else S
    if len(S):
        for d in sorted(set(S.date.astype(str))):
            if d not in boxes:
                boxes[d] = box_for_date(d, offline=a.from_raw)
        S = grade_sides(S, boxes)
        T = shadows_and_tags(S)
        print(T.to_string(index=False))
    else:
        print("no majority sides on or after", FWD_FROM, "yet")
    g = L[L.result.isin(["OVER", "UNDER"])]
    print(f"forward_log: {len(L)} rows, {len(g)} graded, {int((L.result == 'pending').sum())} pending; dates {sorted(set(L.date.astype(str)))[:1]}..{sorted(set(L.date.astype(str)))[-1:]}")


if __name__ == "__main__":
    main()

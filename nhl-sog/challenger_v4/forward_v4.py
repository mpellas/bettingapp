#!/usr/bin/env python3
"""Forward-only nightly for challenger v4 (PAPER ONLY, display/shadow only). Counted picks start 2026-12-07.

  forward_v4.py [YYYYMMDD ...]   score + grade those dates (default: every date from 20261207 through today PT)
  forward_v4.py --from-raw       regrade forward_log.csv from forward_raw/ only (no model, no network)

Rows: for each player-game, the latest in-window pass picks/<date>_D_<HHMM>.csv that holds it, all its lines (same as challenger_v3).
Probabilities for every variant (champ, A, R, RS, v4) are computed ONCE per player-line, with fits that use only 2026-27 games dated before
the slate date and only stored pre-game inputs (the pass file's champion mu/prices, stored DailyFaceoff D snapshots); they are never rewritten.
Grading columns fill in once a game is final (free api-web.nhle.com boxscore). No Odds API / Fliff credits, no frozen file, no --rescore,
no prices or results backfilled, nothing before 2026-12-07 is ever written.
Also writes forward_majority.csv/summary: for forward majority-list sides, W-L when v4 (and champion) beats the posted price vs not.
"""
import argparse, glob, json, os, re, sys, time
from datetime import date, datetime, timedelta
import urllib.request
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import v4core as C
ROOT, CFG = C.ROOT, C.CFG
FWD_FROM = CFG["forward_from"]
OUT = HERE
if os.environ.get("V4_TEST_DIR"):                      # TEST ONLY: redirect every output; V4_TEST_FROM moves the start date
    OUT = os.environ["V4_TEST_DIR"]; FWD_FROM = os.environ.get("V4_TEST_FROM", FWD_FROM)
FRAW = os.path.join(OUT, "forward_raw"); BOX = os.path.join(FRAW, "box")
LOG = os.path.join(OUT, "forward_log.csv"); SUMMARY = os.path.join(OUT, "forward_summary.md"); FMAJ = os.path.join(OUT, "forward_majority.csv")
PASS_RE = re.compile(r"^(\d{8})_D_(\d{4})\.csv$")
UA = {"User-Agent": "Mozilla/5.0"}; FINAL = {"OFF", "FINAL"}
PROB = ["p_champ", "p_A", "p_R", "p_RS", "p_RSP", "p_v4"]
LOG_COLS = ["date", "pass_id", "gameId", "game", "nhl_id", "player", "team", "line", "over", "under", "nv_over", "mu", "fA", "mu_A", "mu_R", "mu_RS", "mu_RSP", "x_oppd_chg", "x_oppd_lvl", "oppd_known",
            "today_tier", "today_pp1", "usual_tier", "usual_pp1", "usual_src", "slot_known", "line_up", "line_down", "pp_gain", "pp_loss", "hits5"] + PROB + \
           ["hist_through", "scored_at_pt", "actual", "result", "y_over"]
iso = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
now_pt = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")


def get_json(url, retries=3):
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e; time.sleep(2 + i)
    raise RuntimeError(f"GET {url} failed: {last}")


def box_for_date(d, offline=False):
    os.makedirs(BOX, exist_ok=True); out = {}
    have = any(json.load(open(f)).get("_slate_date") == d for f in glob.glob(os.path.join(BOX, "*.json")))
    fresh = d >= (date.today() - timedelta(days=3)).strftime("%Y%m%d")
    if not offline and (fresh or not have):
        try:
            for g in get_json(f"https://api-web.nhle.com/v1/score/{iso(d)}").get("games") or []:
                gid = int(g["id"]); st = str(g.get("gameState") or ""); fp = os.path.join(BOX, f"{gid}.json")
                if not (st in FINAL or st.startswith("FINAL")): continue
                if os.path.exists(fp) and not fresh: continue
                b = get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore"); bs = str(b.get("gameState") or "")
                if bs in FINAL or bs.startswith("FINAL"):
                    b["_slate_date"] = d; json.dump(b, open(fp + ".tmp", "w")); os.replace(fp + ".tmp", fp)
        except Exception as e:
            print(f"warning: box pull for {d}: {e}", file=sys.stderr)
    for fp in glob.glob(os.path.join(BOX, "*.json")):
        b = json.load(open(fp))
        if b.get("_slate_date") != d: continue
        rec = {"home": b["homeTeam"]["abbrev"], "away": b["awayTeam"]["abbrev"], "sog": {}, "team": {}}
        for side, ab in (("homeTeam", rec["home"]), ("awayTeam", rec["away"])):
            for grp in ("forwards", "defense"):
                for p in ((b.get("playerByGameStats") or {}).get(side) or {}).get(grp) or []:
                    if p.get("playerId") is not None and p.get("sog") is not None:
                        rec["sog"][int(p["playerId"])] = int(p["sog"]); rec["team"][int(p["playerId"])] = ab
        out[int(b["id"])] = rec
    return out


def pass_rows(d):
    fr = []
    for f in sorted(glob.glob(os.path.join(ROOT, "picks", f"{d}_D_*.csv"))):
        m = PASS_RE.match(os.path.basename(f))
        if not m: continue
        p = pd.read_csv(f)
        if p.empty: continue
        p["pass_id"] = f"{d}_{m.group(2)}"; fr.append(p)
    if not fr: return pd.DataFrame()
    P = pd.concat(fr, ignore_index=True)
    last = P.groupby(["gameId", "nhl_id"]).pass_id.transform("max")
    return P[P.pass_id == last].drop_duplicates(["gameId", "nhl_id", "line"], keep="last")


def result_of(actual, line):
    if pd.isna(actual): return "VOID_dnp"
    return "PUSH" if actual == line else ("OVER" if actual > line else "UNDER")


def score_forward(dates, offline):
    old = pd.read_csv(LOG, dtype={"date": str, "pass_id": str}) if os.path.exists(LOG) else pd.DataFrame(columns=LOG_COLS)
    have = set(zip(old.date.astype(str), old.gameId.astype(int), old.nhl_id.astype(int), old.line.astype(float))) if len(old) else set()
    todo, boxes = {}, {}
    for d in dates:
        P = pass_rows(d)
        if P.empty: continue
        boxes[d] = box_for_date(d, offline)
        P = P[[int(g) in boxes[d] for g in P.gameId]]                    # score once the game is final
        P = P[[(d, int(r.gameId), int(r.nhl_id), float(r.line)) not in have for r in P.itertuples()]]
        if len(P): todo[d] = P
    new = []
    if todo:
        import backtest_v4 as BT
        subprocess_ok = os.system(f"{sys.executable} {os.path.join(HERE, 'build_slots.py')} > /dev/null") == 0   # refresh stored DFO slots from captures/
        panel, hist, tg, S = BT.build_panel_feats()
        logs = C.load_logs(); hist_through = str(logs.gameDate.max())
        for d, P in sorted(todo.items()):
            if hist_through < (pd.Timestamp(iso(d)) - pd.Timedelta(days=2)).strftime("%Y-%m-%d"):
                print(f"SKIP {d}: game logs only through {hist_through} (stale); not scored", file=sys.stderr); continue
            P = P.copy(); di = iso(d); season = int(di[:4]) if di[5:7] >= "09" else int(di[:4]) - 1
            last_team = logs[logs.gameDate < di].sort_values("gameDate").groupby("playerId").teamAbbrev.last()
            sd = S[S.date_iso == di].set_index("nhl_id").team
            P["team"] = [sd.get(int(p)) if int(p) in sd.index else last_team.get(int(p)) for p in P.nhl_id]
            P = P[P.team.notna()].reset_index(drop=True)
            roster = pd.concat([P[["nhl_id", "team"]].drop_duplicates("nhl_id"), S[S.date_iso == di][["nhl_id", "team"]]], ignore_index=True).drop_duplicates("nhl_id")
            pos = logs.sort_values("gameDate").groupby("playerId").D.last()
            Q = pd.DataFrame({"playerId": roster.nhl_id.values, "gameDate": di, "season": season, "teamAbbrev": roster.team.values})
            F = C.add_form(logs[logs.gameDate < di], Q)
            F = F[F._q == 1].drop(columns=["_q"]).rename(columns={"teamAbbrev": "teamAbbrev"})
            F["nhl_id"] = F.playerId; F["D"] = F.nhl_id.map(pos).fillna(0).astype(int)
            F = F.drop_duplicates("nhl_id")
            F = C.slot_features(F[["nhl_id", "gameDate", "teamAbbrev", "D", "toi_r10", "pptoi_r10"]].merge(F[["nhl_id", "r5", "r10", "cs_sum", "cs_n"] + [f"hits5_{k}" for k in CFG["stage3_thresholds"]]], on="nhl_id"), S, logs)
            R = P.merge(F.drop(columns=["gameDate"]), on="nhl_id", how="left")
            R["season"] = season; R["gameDate"] = di
            import oppd
            opp_of = S[S.date_iso == di].drop_duplicates("team").set_index("team").opp
            R["opp"] = [opp_of.get(t) for t in R.team]
            R = oppd.add_features(R.assign(opp=R.opp.fillna("")), S)
            out, params = C.score_date(di, R, panel[panel.gameDate < di], hist, tg, S)
            R = pd.concat([R.reset_index(drop=True), out.reset_index(drop=True)], axis=1)
            R["date"] = d; R["hist_through"] = hist_through; R["scored_at_pt"] = now_pt()
            rd = os.path.join(FRAW, d); os.makedirs(rd, exist_ok=True); stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            R[[c for c in LOG_COLS if c in R.columns]].to_csv(os.path.join(rd, f"scored_{stamp}.csv"), index=False, float_format="%.10g")
            json.dump(params, open(os.path.join(rd, f"params_{stamp}.json"), "w"), default=float, indent=1)
            new.append(R)
    L = pd.concat([old] + [r[[c for c in LOG_COLS if c in r.columns]] for r in new], ignore_index=True) if new else old
    return L, boxes


def grade_log(L, dates, offline, boxes):
    boxes = dict(boxes)
    for d in sorted(set(L.date.astype(str))):
        if d not in boxes: boxes[d] = box_for_date(d, offline=offline or d not in dates)
    act = [boxes.get(str(r.date), {}).get(int(r.gameId), {}).get("sog", {}).get(int(r.nhl_id), np.nan) for r in L.itertuples()]
    L["actual"] = act
    L["result"] = [result_of(a, l) if (not pd.isna(a) or int(g) in boxes.get(str(dd), {})) else "pending" for a, l, g, dd in zip(L.actual, L.line, L.gameId, L.date)]
    L["y_over"] = np.where(L.result == "OVER", 1, np.where(L.result == "UNDER", 0, np.nan))
    return L, boxes


def summarize(L):
    g = L[L.result.isin(["OVER", "UNDER"])].copy()
    lines = [f"# challenger v4 forward summary (PAPER ONLY, dates >= {FWD_FROM})", f"Updated {now_pt()} PT. Graded player-lines: {len(g)}", ""]
    if len(g) == 0:
        open(SUMMARY, "w").write("\n".join(lines + ["No graded forward rows yet."])); return
    y = g.y_over.values.astype(float); rows = []
    for c in PROB:
        p = np.clip(g[c].values.astype(float), 1e-6, 1 - 1e-6)
        over = p >= g.nv_over.values; price = np.where(over, g.over.astype(float), g.under.astype(float))
        ps = np.where(over, p, 1 - p); nvs = np.where(over, g.nv_over, 1 - g.nv_over); hit = np.where(over, y == 1, y == 0)
        dec = np.where(price < 0, 1 + 100 / np.abs(price), 1 + price / 100)
        r = {"variant": c[2:], "n": len(g), "logloss": round(float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), 4), "brier": round(float(((p - y) ** 2).mean()), 4)}
        for k, sel in (("nv5", (price >= -150) & (ps - nvs >= 0.05)), ("ev5", (price >= -150) & (ps * dec - 1 >= 0.05))):
            u = np.where(hit[sel], dec[sel] - 1, -1.0)
            r[f"{k}_n"] = int(sel.sum()); r[f"{k}_W-L"] = f"{int(hit[sel].sum())}-{int((~hit[sel]).sum())}"; r[f"{k}_units"] = round(float(u.sum()), 2)
        rows.append(r)
    lines += [pd.DataFrame(rows).to_markdown(index=False), "", "In band = DK price >= -150 on the model's side; flat 1u at the captured pass price. Only these forward rows count as a test; goal ~100 graded sides per bet group."]
    # forward majority sides: does the model beat the posted price?
    led_p = os.path.join(ROOT, "majority", "graded_sides.csv")
    if os.path.exists(led_p):
        led = pd.read_csv(led_p, dtype={"date": str}); led = led[(led.date >= FWD_FROM) & led.result.isin(["W", "L"]) & led.nhl_id.notna()]
        m = led.merge(L[["date", "gameId", "nhl_id", "line", "p_champ", "p_v4"]].assign(date=lambda x: x.date.astype(str), gameId=lambda x: x.gameId.astype(float), nhl_id=lambda x: x.nhl_id.astype(float)),
                      on=["date", "gameId", "nhl_id", "line"], how="inner")
        if len(m):
            m.to_csv(FMAJ, index=False)
            be = np.where(m.price < 0, -m.price / (-m.price + 100), 100 / (m.price + 100)); mr = []
            for lab, base in (("5+ of 7", m.agrees_n >= 5), ("4 of 7 (logged only)", m.agrees_n == 4)):
                for c in ("p_champ", "p_v4"):
                    ps = np.where(m.side == "OVER", m[c], 1 - m[c])
                    for tag, sel in (("model beats price", ps > be), ("model does not beat price", ps <= be)):
                        s = m[base & sel]; mr.append({"list": lab, "model": c[2:], "split": tag, "sides": len(s), "W-L": f"{int((s.result == 'W').sum())}-{int((s.result == 'L').sum())}", "units": round(float(s.units.sum()), 2)})
            lines += ["", "## Forward majority sides split by whether the model beats the posted price", "", pd.DataFrame(mr).to_markdown(index=False)]
    open(SUMMARY, "w").write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dates", nargs="*"); ap.add_argument("--from-raw", action="store_true"); a = ap.parse_args()
    today = date.today().strftime("%Y%m%d")
    if a.dates: dates = sorted(d for d in a.dates if d >= FWD_FROM)
    else:
        dates, d0 = [], datetime.strptime(FWD_FROM, "%Y%m%d").date()
        while d0.strftime("%Y%m%d") <= today: dates.append(d0.strftime("%Y%m%d")); d0 += timedelta(days=1)
    if not dates: print("nothing to do: forward dates start", FWD_FROM); return
    if a.from_raw:
        fr = [pd.read_csv(f, dtype={"date": str, "pass_id": str}) for f in sorted(glob.glob(os.path.join(FRAW, "2*", "scored_*.csv")))]
        L = pd.concat(fr, ignore_index=True).drop_duplicates(["date", "gameId", "nhl_id", "line"], keep="first") if fr else pd.DataFrame(columns=LOG_COLS); boxes = {}
    else:
        L, boxes = score_forward(dates, offline=False)
    L = L[L.date.astype(str) >= FWD_FROM]
    if len(L) == 0: print("no forward rows scored yet"); open(SUMMARY, "w").write(f"# challenger v4 forward summary (PAPER ONLY)\nNo forward rows yet (starts {FWD_FROM}).\n"); return
    L, boxes = grade_log(L, dates, a.from_raw, boxes)
    for c in [c for c in LOG_COLS if c not in ("date", "pass_id", "game", "player", "team", "usual_src", "hist_through", "scored_at_pt", "result")]:
        L[c] = pd.to_numeric(L[c], errors="coerce")
    L = L.sort_values(["date", "gameId", "nhl_id", "line"])[[c for c in LOG_COLS if c in L.columns]]
    tmp = LOG + ".tmp"; L.to_csv(tmp, index=False, float_format="%.10g"); os.replace(tmp, LOG)
    summarize(L)
    g = L[L.result.isin(["OVER", "UNDER"])]
    print(f"v4 forward_log: {len(L)} rows, {len(g)} graded, {int((L.result == 'pending').sum())} pending; dates {sorted(set(L.date.astype(str)))[0]}..{sorted(set(L.date.astype(str)))[-1]}")


if __name__ == "__main__":
    main()

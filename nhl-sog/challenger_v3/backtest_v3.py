#!/usr/bin/env python3
"""Walk-forward history evaluation of challenger v3 variants vs the champion (paper only).

  backtest_v3.py              snapshot inputs into raw/ (from data/*.pkl, graded/, majority/, picks/), then evaluate
  backtest_v3.py --from-raw   evaluate from raw/ only (no model, no network): Tester1's rebuild

Outputs in results/: graded_preds.csv, majority_preds.csv, params_by_date.jsonl, metrics_*.csv, RESULTS.md.
History results are in-sample-ish for DESIGN choices: these layers were chosen after looking at the Nov 5-28
losses. Only forward_log.csv (dates >= 20261130) counts as a test.
"""
import argparse, glob, json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v3core as V

ROOT, RAW, CFG = V.ROOT, V.RAW, V.CFG
RES = os.path.join(HERE, "results")
GCOLS = ["_date", "gameId", "game", "nhl_id", "player", "line", "over", "under", "nv_over", "mu", "p_model_over", "actual"]


def iso(d):
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}"


def snapshot():
    os.makedirs(RAW, exist_ok=True)
    panel, hist = V.build_panel_from_data()
    panel.to_csv(os.path.join(RAW, "panel.csv.gz"), index=False)
    hist.to_csv(os.path.join(RAW, "hist.csv.gz"), index=False)
    fr = []
    for f in sorted(glob.glob(os.path.join(ROOT, "graded", "2026*.csv"))):
        b = os.path.basename(f)
        if not b[:8].isdigit() or b != b[:8] + ".csv":
            continue
        d = pd.read_csv(f)
        d = d[d.status == "OK"].copy()
        d["_date"] = b[:8]
        fr.append(d[GCOLS])
    pd.concat(fr, ignore_index=True).to_csv(os.path.join(RAW, "graded_ok.csv.gz"), index=False)
    maj = pd.read_csv(os.path.join(ROOT, "majority", "graded_sides.csv"))
    maj.to_csv(os.path.join(RAW, "majority_sides.csv"), index=False)
    rows = []
    for lid in sorted(maj.list_id.dropna().unique()):
        d, hhmm = lid.split("_")
        f = os.path.join(ROOT, "picks", f"{d}_D_{hhmm}.csv")
        if not os.path.exists(f):
            continue
        p = pd.read_csv(f)
        p["list_id"] = lid
        rows.append(p[["list_id", "nhl_id", "gameId", "line", "over", "under", "nv_over", "mu", "p_model_over"]])
    pd.concat(rows, ignore_index=True).to_csv(os.path.join(RAW, "majority_passrows.csv"), index=False)
    print(f"snapshot: panel {len(panel)}, hist {len(hist)}, graded OK {sum(len(x) for x in fr)}, majority {len(maj)}")


def load_raw():
    panel = pd.read_csv(os.path.join(RAW, "panel.csv.gz"))
    hist = pd.read_csv(os.path.join(RAW, "hist.csv.gz"))
    g = pd.read_csv(os.path.join(RAW, "graded_ok.csv.gz"), dtype={"_date": str})
    maj = pd.read_csv(os.path.join(RAW, "majority_sides.csv"), dtype={"date": str})
    pr = pd.read_csv(os.path.join(RAW, "majority_passrows.csv"))
    return panel, hist, g, maj, pr


def ha_lookup(hist):
    h = hist[["playerId", "gameId", "homeRoad", "teamAbbrev", "opponentTeamAbbrev"]].drop_duplicates(["playerId", "gameId"])
    h = h.rename(columns={"playerId": "nhl_id"})
    h["home"] = (h.homeRoad == "H").astype(int)
    h["arena"] = np.where(h.home == 1, h.teamAbbrev, h.opponentTeamAbbrev)
    return h[["nhl_id", "gameId", "home", "arena", "teamAbbrev"]]


def american_units(price, hit):
    price = np.asarray(price, float)
    win = np.where(price < 0, 100.0 / np.abs(price), price / 100.0)
    return np.where(hit, win, -1.0)


def dec(price):
    price = np.asarray(price, float)
    return np.where(price < 0, 1 + 100.0 / np.abs(price), 1 + price / 100.0)


def run(from_raw):
    if not from_raw:
        snapshot()
    panel, hist, g, maj, pr = load_raw()
    os.makedirs(RES, exist_ok=True)
    panel, tg = V.add_panel_A(panel, hist)
    H = ha_lookup(hist)
    g = g.merge(H, on=["nhl_id", "gameId"], how="left")
    g["y"] = (g.actual > g.line).astype(int)
    g["push"] = g.actual == g.line
    # majority sides joined to the pass row they were listed from
    pr = pr.drop_duplicates(["list_id", "nhl_id", "line"])
    m = maj.merge(pr.drop(columns=["gameId"]), on=["list_id", "nhl_id", "line"], how="left")
    m = m.merge(H, on=["nhl_id", "gameId"], how="left")
    print(f"graded OK rows {len(g)} (home/away matched {g.home.notna().sum()}); majority {len(m)} "
          f"(pass row matched {m.mu.notna().sum()}, home/away matched {m.home.notna().sum()})")
    dates = sorted(set(g._date) | set(m.date))
    gp, mp, params_log = [], [], []
    ghist = pd.DataFrame(columns=["p_ABC", "nv_over", "line", "y"])
    for d in dates:
        di = iso(d)
        gd = g[(g._date == d) & g.home.notna()].copy()
        md = m[(m.date == d) & m.mu.notna() & m.home.notna()].copy()
        both = pd.concat([gd.assign(_src="g"), md.assign(_src="m")], ignore_index=True)
        if both.empty:
            continue
        both["home"] = both.home.astype(int)
        out, params = V.score_date(di, both, panel, hist, tg, ghist)
        both = pd.concat([both.reset_index(drop=True), out.reset_index(drop=True)], axis=1)
        gpart = both[both._src == "g"].drop(columns=["_src"])
        mpart = both[both._src == "m"].drop(columns=["_src"])
        gp.append(gpart); mp.append(mpart)
        gpart["push"] = gpart.push.astype(bool)
        ok = gpart[~gpart.push]
        ghist = pd.concat([ghist, ok[["p_ABC", "nv_over", "line", "y"]]], ignore_index=True)
        params_log.append({"date": d, **{k: {str(kk): vv for kk, vv in v.items()} for k, v in params.items()}})
    G = pd.concat(gp, ignore_index=True)
    M = pd.concat(mp, ignore_index=True)
    G.to_csv(os.path.join(RES, "graded_preds.csv"), index=False)
    M.to_csv(os.path.join(RES, "majority_preds.csv"), index=False)
    with open(os.path.join(RES, "params_by_date.jsonl"), "w") as f:
        for p in params_log:
            f.write(json.dumps(p, default=float) + "\n")
    evaluate(G, M, tg)


# ---------------------------------------------------------------- evaluation
def ll_br(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), float(((p - y) ** 2).mean())


def band_picks(df, pcol):
    """Graded DK universe: model side vs DK no-vig; in band (price >= -150); flat 1u at captured DK price."""
    p = df[pcol].values
    nv = df.nv_over.values
    over = p >= nv
    price = np.where(over, df.over.astype(float), df.under.astype(float))
    p_side = np.where(over, p, 1 - p)
    nv_side = np.where(over, nv, 1 - nv)
    hit = np.where(over, df.actual > df.line, df.actual < df.line)
    push = (df.actual == df.line).values
    inb = (price >= CFG["band_min_price"]) & np.isfinite(price)
    res = {}
    for kind in ("nv5", "ev5"):
        sel = inb & ((p_side - nv_side >= CFG["edge_min"]) if kind == "nv5" else (p_side * dec(price) - 1 >= CFG["ev_min"])) & ~push
        u = american_units(price[sel], hit[sel])
        res[kind] = dict(n=int(sel.sum()), W=int(hit[sel].sum()), L=int((~hit[sel]).sum()), units=round(float(u.sum()), 2))
    return res, over


def evaluate(G, M, tg):
    V_ = V.VARIANTS
    lines = []
    lvl = V.season_levels(tg)
    lines.append("# challenger v3: walk-forward history evaluation (paper only)\n")
    lines.append("League shots per team-game by season (raw/hist): " + ", ".join(f"{s}-{str(s+1)[2:]} {v:.2f}" for s, v in sorted(lvl.items())) + " (2026-27 to date)\n")
    lines.append("CAVEAT: every layer was chosen after looking at the Nov 5-28 losses, so these history numbers are in-sample-ish "
                 "for design choices even though each parameter is fit walk-forward (only data before each date). Only forward_log.csv "
                 "(dates >= 20261130) is a real test.\n")
    rows = []
    for win, sub in (("all graded Oct 11-Nov 28", G), ("Nov 5-28 (majority window)", G[G._date >= "20261105"])):
        s = sub[~sub.push]
        y = s.y.values
        for v in V_:
            ll, br = ll_br(s[f"p_{v}"].values, y)
            bp, _ = band_picks(sub, f"p_{v}")
            rows.append(dict(window=win, variant=v, n=len(s), logloss=round(ll, 4), brier=round(br, 4),
                             mean_p_over=round(float(s[f"p_{v}"].mean()), 4), actual_over=round(float(y.mean()), 4),
                             nv5_n=bp["nv5"]["n"], nv5_WL=f"{bp['nv5']['W']}-{bp['nv5']['L']}", nv5_units=bp["nv5"]["units"],
                             ev5_n=bp["ev5"]["n"], ev5_WL=f"{bp['ev5']['W']}-{bp['ev5']['L']}", ev5_units=bp["ev5"]["units"]))
        s_nv = s.nv_over.values
        ll, br = ll_br(s_nv, y)
        rows.append(dict(window=win, variant="dk_novig", n=len(s), logloss=round(ll, 4), brier=round(br, 4),
                         mean_p_over=round(float(s_nv.mean()), 4), actual_over=round(float(y.mean()), 4)))
    T1 = pd.DataFrame(rows)
    T1.to_csv(os.path.join(RES, "metrics_graded.csv"), index=False)
    lines.append("## 1. Graded DK line universe (graded/ OK rows, one per player-line-day; in-band picks = model side, DK price >= -150, flat 1u at captured DK price)\n")
    lines.append(T1.to_markdown(index=False) + "\n")

    # calibration by line x home/away (over probability) on graded universe
    s = G[~G.push].copy()
    s["lineb"] = V.line_bucket(s.line)
    s["ha"] = np.where(s.home == 1, "home", "away")
    cal = s.groupby(["lineb", "ha"]).apply(lambda x: pd.Series({"n": len(x), "actual_over": x.y.mean(),
        **{f"p_{v}": x[f"p_{v}"].mean() for v in V_}}), include_groups=False).reset_index()
    cal.to_csv(os.path.join(RES, "calibration_graded_line_ha.csv"), index=False)
    lines.append("## 2. Calibration on the graded universe: mean P(over) vs actual over rate, by line x home/away\n")
    lines.append(cal.round(3).to_markdown(index=False) + "\n")

    # majority ledger
    M = M.copy()
    M["res_ok"] = M.result.isin(["W", "L"])
    M["win"] = (M.result == "W").astype(int)
    M["ha"] = np.where(M.home == 1, "home", "away")
    M["lineb"] = V.line_bucket(M.line)
    for v in V_:
        po = M[f"p_{v}"].values
        M[f"ps_{v}"] = np.where(M.side == "OVER", po, 1 - po)
    nv_side = np.where(M.side == "OVER", M.nv_over, 1 - M.nv_over)
    M["nv_side"] = nv_side
    Mo = M[M.res_ok]
    rows = []
    for grp_name, mask in (("all majority sides", np.ones(len(Mo), bool)), ("in band", Mo.in_band.astype(str) == "True"),
                           ("home", Mo.ha == "home"), ("away", Mo.ha == "away"),
                           ("OVER 2.5", (Mo.side == "OVER") & (Mo.line == 2.5)),
                           ("home OVER 2.5", (Mo.side == "OVER") & (Mo.line == 2.5) & (Mo.ha == "home")),
                           ("home UNDER 1.5", (Mo.side == "UNDER") & (Mo.line == 1.5) & (Mo.ha == "home")),
                           ("away UNDER 1.5", (Mo.side == "UNDER") & (Mo.line == 1.5) & (Mo.ha == "away")),
                           ("UNDER 2.5", (Mo.side == "UNDER") & (Mo.line == 2.5))):
        x = Mo[mask]
        base = dict(group=grp_name, n=len(x), WL=f"{x.win.sum()}-{len(x)-x.win.sum()}", hit=round(x.win.mean(), 3),
                    units=round(x.units.sum(), 1))
        for v in V_:
            ll, br = ll_br(x[f"ps_{v}"].values, x.win.values)
            base[f"mean_p_{v}"] = round(float(x[f"ps_{v}"].mean()), 3)
        rows.append(base)
    T3 = pd.DataFrame(rows)
    T3.to_csv(os.path.join(RES, "majority_calibration.csv"), index=False)
    lines.append("## 3. Majority ledger Nov 5-28 (graded_sides.csv, joined to the pass row it was listed from): side hit rate vs each variant's mean P(side)\n")
    lines.append(T3.to_markdown(index=False) + "\n")

    rows = []
    for v in V_:
        ll, br = ll_br(Mo[f"ps_{v}"].values, Mo.win.values)
        r = dict(variant=v, n=len(Mo), side_logloss=round(ll, 4), side_brier=round(br, 4))
        price = Mo.price.astype(float).values
        inb = (Mo.in_band.astype(str) == "True").values & np.isfinite(price)
        for kind in ("nv5", "ev5"):
            keep = inb & ((Mo[f"ps_{v}"].values - Mo.nv_side.values >= CFG["edge_min"]) if kind == "nv5"
                          else (Mo[f"ps_{v}"].values * dec(price) - 1 >= CFG["ev_min"]))
            k = Mo[keep]
            r[f"{kind}_n"] = len(k); r[f"{kind}_WL"] = f"{k.win.sum()}-{len(k)-k.win.sum()}"; r[f"{kind}_units"] = round(k.units.sum(), 2)
            for ha in ("home", "away"):
                kk = k[k.ha == ha]
                r[f"{kind}_{ha}"] = f"{kk.win.sum()}-{len(kk)-kk.win.sum()} {kk.units.sum():+.1f}u"
        # home losses kept: units of home sides the variant would keep at nv edge >= 5%
        rows.append(r)
    T4 = pd.DataFrame(rows)
    T4.to_csv(os.path.join(RES, "majority_kept.csv"), index=False)
    lines.append("## 4. Majority sides each variant would still keep (in band, ledger price; nv5 = model P(side) - no-vig >= 5%; ev5 = EV >= 5% at ledger price)\n")
    lines.append(T4.to_markdown(index=False) + "\n")

    # calibration line x side x home/away on majority
    cal2 = Mo.groupby(["lineb", "side", "ha"]).apply(lambda x: pd.Series({"n": len(x), "hit": x.win.mean(), "units": x.units.sum(),
        **{f"p_{v}": x[f"ps_{v}"].mean() for v in V_}}), include_groups=False).reset_index()
    cal2.to_csv(os.path.join(RES, "majority_cal_line_side_ha.csv"), index=False)
    lines.append("## 5. Majority calibration by line x side x home/away (mean P(side) vs hit rate)\n")
    lines.append(cal2.round(3).to_markdown(index=False) + "\n")

    # graded universe: calibration line x model-side x ha for picks (nv5, in band) for champ vs each variant
    rows = []
    for v in V_:
        sub = G[~G.push]
        bp, over = band_picks(sub, f"p_{v}")
        p = sub[f"p_{v}"].values
        side = np.where(over, "OVER", "UNDER")
        ps = np.where(over, p, 1 - p)
        hit = np.where(over, sub.actual > sub.line, sub.actual < sub.line)
        price = np.where(over, sub.over.astype(float), sub.under.astype(float))
        nvs = np.where(over, sub.nv_over, 1 - sub.nv_over)
        sel = (price >= -150) & (ps - nvs >= CFG["edge_min"])
        t = pd.DataFrame({"lineb": V.line_bucket(sub.line)[sel], "side": side[sel], "ha": np.where(sub.home.values[sel] == 1, "home", "away"),
                          "p": ps[sel], "hit": hit[sel], "u": american_units(price[sel], hit[sel])})
        a = t.groupby(["lineb", "side", "ha"]).agg(n=("hit", "size"), mean_p=("p", "mean"), hit=("hit", "mean"), units=("u", "sum")).reset_index()
        a.insert(0, "variant", v)
        rows.append(a)
    T6 = pd.concat(rows, ignore_index=True)
    T6.to_csv(os.path.join(RES, "graded_picks_line_side_ha.csv"), index=False)
    lines.append("## 6. Graded universe in-band nv5 picks by line x side x home/away, per variant (see CSV for all)\n")
    lines.append(T6[T6.variant.isin(["champ", "A", "AB", "AC", "ABC", "ABCD"])].round(3).to_markdown(index=False) + "\n")
    open(os.path.join(RES, "RESULTS.md"), "w").write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-raw", action="store_true")
    a = ap.parse_args()
    run(a.from_raw)

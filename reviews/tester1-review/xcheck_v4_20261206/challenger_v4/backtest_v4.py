#!/usr/bin/env python3
"""IN-SAMPLE sanity backtest for challenger v4 (paper only). Walk-forward by date (every fit uses only earlier 2026-27 games), but the
design (which layers) was chosen after looking at Nov 5-Dec 5 losses, so treat as in-sample. Forward rows from 2026-12-07 are the only test.
Evaluates, for evaluation dates EVAL_FROM..2026-12-05:
  (1) every skater-game with mu_A >= 0.9 at synthetic lines 1.5/2.5/3.5: logloss/Brier per variant (champ, A, R, RS, v4);
  (2) the graded DK-line rows (challenger_v3/raw/graded_ok.csv.gz): v3-style nv5/ev5 in-band bets per variant;
  (3) the 5+/4-of-7 majority ledger sides: W-L/units when the variant agrees vs disagrees with the side (p_side > no-vig).
Writes challenger_v4/results/ (RESULTS.md, preds csvs)."""
import os, sys, json, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import v4core as C
V3, CFG, ROOT = C.V3, C.CFG, C.ROOT
EVAL_FROM = "2026-11-05"
RES = os.path.join(HERE, "results"); os.makedirs(RES, exist_ok=True)


def build_panel_feats():
    panel, hist = V3.build_panel_from_data()
    panel, tg = V3.add_panel_A(panel, hist)
    logs = C.load_logs()
    F = C.add_form(logs)
    F = F[F._q == 0].drop(columns=["_q", "teamAbbrev"])
    panel = panel.merge(F, on=["playerId", "gameId", "gameDate"], how="left")
    panel["n_prior_ok"] = 1
    panel = panel.rename(columns={"playerId": "playerId"})
    panel["nhl_id"] = panel.playerId
    # slot features only for 2026-27 rows from the first stored DFO snapshot
    S = C.load_slots()
    late = panel.gameDate >= CFG["train_from"]
    sl = C.slot_features(panel[late][["nhl_id", "gameDate", "teamAbbrev", "D", "toi_r10", "pptoi_r10"]], S, logs)
    for c in C.S2_COLS + ["slot_known", "today_tier", "today_pp1", "usual_tier", "usual_pp1", "usual_src"]:
        panel[c] = np.nan if c in ("today_tier", "today_pp1", "usual_tier", "usual_pp1") else (0 if c != "usual_src" else "")
        panel.loc[late, c] = sl[c].values
    # opponent D-unit (pairing) features from free on-ice data (pull_onice.py); 0 / unknown where no stored opponent D projection
    import oppd
    panel["opp"] = panel.opponentTeamAbbrev
    for c in C.SP_COLS + ["oppd_known"]: panel[c] = 0.0
    late_idx = panel.index[late]
    uq = panel.loc[late_idx, ["gameDate", "opp"]].drop_duplicates()
    fq = oppd.add_features(uq, S)
    m = panel.loc[late_idx, ["gameDate", "opp"]].merge(fq, on=["gameDate", "opp"], how="left")
    for c in C.SP_COLS + ["oppd_known"]: panel.loc[late_idx, c] = m[c].fillna(0).values
    return panel, hist, tg, S


def main():
    t0 = time.time()
    panel, hist, tg, S = build_panel_feats()
    print(f"panel {len(panel)} rows; slot_known {int(panel.slot_known.sum())}; build {time.time()-t0:.0f}s", flush=True)
    dates = sorted(d for d in panel.gameDate.unique() if EVAL_FROM <= d <= "2026-12-05")
    synth, prm = [], []
    for d in dates:
        P = panel[(panel.gameDate == d) & (panel.mu * panel.fA_panel >= 0.9)].copy()
        P["season"] = P.season.astype(int)
        rep = []
        for ln in (1.5, 2.5, 3.5):
            r = P.copy(); r["line"] = ln; r["nv_over"] = np.nan; rep.append(r)
        R = pd.concat(rep, ignore_index=True)
        out, par = C.score_date(d, R, panel[panel.gameDate < d], hist, tg, S)
        R = pd.concat([R[["gameDate", "gameId", "nhl_id", "teamAbbrev", "line", "shots", "mu", "slot_known", "usual_src", "line_up", "line_down", "pp_gain", "pp_loss"]].reset_index(drop=True), out.reset_index(drop=True)], axis=1)
        synth.append(R); par["date"] = d; prm.append(par)
        print(d, len(R), par["stage1"], par["stage2"], [round(x, 3) for x in par["stage3_abc"]], flush=True)
    A = pd.concat(synth, ignore_index=True)
    A["y"] = (A.shots > A.line).astype(int)
    A.to_csv(os.path.join(RES, "synthetic_preds.csv.gz"), index=False, float_format="%.6g")
    json.dump(prm, open(os.path.join(RES, "params_by_date.json"), "w"), default=float, indent=1)
    PC = ["p_champ", "p_A", "p_R", "p_RS", "p_RSP", "p_v4"]
    def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
    rows = []
    for lab, sub in [("all synthetic lines", A)] + [(f"line {l}", A[A.line == l]) for l in (1.5, 2.5, 3.5)] + [("slot changed rows", A[(A[C.S2_COLS] > 0).any(axis=1)])] + \
            [("Nov 5-19", A[A.gameDate < "2026-11-20"]), ("Nov 20-Dec 5", A[A.gameDate >= "2026-11-20"])]:
        r = {"subset": lab, "n": len(sub)}
        for c in PC:
            r[c[2:] + "_logloss"] = round(ll(sub[c].values, sub.y.values), 4); r[c[2:] + "_brier"] = round(float(((sub[c] - sub.y) ** 2).mean()), 4)
        rows.append(r)
    M = pd.DataFrame(rows)
    # (2) graded DK-line rows
    G = pd.read_csv(os.path.join(ROOT, "challenger_v3", "raw", "graded_ok.csv.gz")); G["_date"] = G._date.astype(str)
    G["gameDate"] = G._date.str[:4] + "-" + G._date.str[4:6] + "-" + G._date.str[6:]
    G = G[(G.gameDate >= EVAL_FROM) & (G.gameDate <= "2026-12-05") & (G.actual != G.line)].reset_index(drop=True)
    pn = panel.set_index(["nhl_id", "gameId"])
    gl = []
    for d in sorted(G.gameDate.unique()):
        g = G[G.gameDate == d].copy()
        jj = g.merge(panel[["nhl_id", "gameId"] + [c for c in panel.columns if c not in ("nhl_id", "gameId", "mu", "shots", "gameDate", "playerId")]].drop_duplicates(["nhl_id", "gameId"]), on=["nhl_id", "gameId"], how="inner")
        jj["season"] = jj.season.astype(int)
        out, _ = C.score_date(d, jj, panel[panel.gameDate < d], hist, tg, S)
        gl.append(pd.concat([jj[["gameDate", "gameId", "nhl_id", "player", "line", "over", "under", "nv_over", "actual"]].reset_index(drop=True), out.reset_index(drop=True)], axis=1))
    GL = pd.concat(gl, ignore_index=True); GL["y"] = (GL.actual > GL.line).astype(int)
    GL.to_csv(os.path.join(RES, "graded_line_preds.csv.gz"), index=False, float_format="%.6g")
    brow = []
    for c in PC:
        p = GL[c].values; over = p >= GL.nv_over.values
        price = np.where(over, GL.over.astype(float), GL.under.astype(float)); ps = np.where(over, p, 1 - p); nvs = np.where(over, GL.nv_over, 1 - GL.nv_over)
        hit = np.where(over, GL.y == 1, GL.y == 0); dec = np.where(price < 0, 1 + 100 / np.abs(price), 1 + price / 100)
        r = {"variant": c[2:], "n": len(GL), "logloss": round(ll(p, GL.y.values), 4)}
        for k, sel in (("nv5", (price >= -150) & (ps - nvs >= 0.05)), ("ev5", (price >= -150) & (ps * dec - 1 >= 0.05))):
            u = np.where(hit[sel], dec[sel] - 1, -1.0)
            r[f"{k}_n"] = int(sel.sum()); r[f"{k}_W-L"] = f"{int(hit[sel].sum())}-{int((~hit[sel]).sum())}"; r[f"{k}_units"] = round(float(u.sum()), 2)
        brow.append(r)
    B = pd.DataFrame(brow)
    # (3) majority ledger sides
    led = pd.read_csv(os.path.join(ROOT, "majority", "graded_sides.csv")); led = led[led.result.isin(["W", "L"]) & led.nhl_id.notna()].copy()
    led["gameDate"] = led.date.astype(str).str[:4] + "-" + led.date.astype(str).str[4:6] + "-" + led.date.astype(str).str[6:]
    led = led[(led.gameDate >= EVAL_FROM) & (led.gameDate <= "2026-12-05")]
    gl = []
    for d in sorted(led.gameDate.unique()):
        g = led[led.gameDate == d].copy(); g["nhl_id"] = g.nhl_id.astype(int); g["gameId"] = g.gameId.astype(int)
        jj = g.merge(panel[["nhl_id", "gameId"] + [c for c in panel.columns if c not in ("nhl_id", "gameId", "shots", "gameDate", "playerId")]].drop_duplicates(["nhl_id", "gameId"]), on=["nhl_id", "gameId"], how="inner", suffixes=("", "_p"))
        jj["season"] = jj.season.astype(int); jj["nv_over"] = np.nan
        out, _ = C.score_date(d, jj, panel[panel.gameDate < d], hist, tg, S)
        gl.append(pd.concat([jj[["gameDate", "player", "side", "line", "agrees_n", "price", "units", "result", "in_band"]].reset_index(drop=True), out.reset_index(drop=True)], axis=1))
    MS = pd.concat(gl, ignore_index=True)
    MS.to_csv(os.path.join(RES, "majority_side_preds.csv"), index=False, float_format="%.6g")
    # v4 / champion probability of the side's win; compare with the posted price's break-even
    def side_p(c): return np.where(MS.side == "OVER", MS[c], 1 - MS[c])
    be = np.where(MS.price < 0, -MS.price / (-MS.price + 100), 100 / (MS.price + 100))
    mrows = []
    for lab, base in (("5+ of 7", MS.agrees_n >= 5), ("4 of 7", MS.agrees_n == 4)):
        for c in ("p_champ", "p_v4"):
            ps = side_p(c)
            for tag, sel in (("model beats price (p_side > break-even)", ps > be), ("model does not beat price", ps <= be)):
                s = MS[base & sel]; w = int((s.result == "W").sum()); l = int((s.result == "L").sum())
                mrows.append({"list": lab, "model": c[2:], "split": tag, "sides": len(s), "W-L": f"{w}-{l}", "units": round(float(s.units.sum()), 2)})
    MR = pd.DataFrame(mrows)
    co = {k: round(v, 3) for k, v in pd.DataFrame([p["stage1"] for p in prm]).iloc[-1].items()}
    txt = ["# challenger v4: IN-SAMPLE sanity backtest (paper only)", "",
           f"Evaluation dates {EVAL_FROM}..2026-12-05, walk-forward fits (train 2026-10-11 .. day before). **IN-SAMPLE for design choices; forward rows from 2026-12-07 are the only test.**", "",
           "## 1. Every skater-game, synthetic lines 1.5/2.5/3.5 (mu_A >= 0.9), logloss / Brier (lower is better)", "", M.to_markdown(index=False), "",
           "## 2. Graded DK-line rows (v3-style flat 1u in-band bets: nv5 = side edge >= 5 pts vs no-vig, ev5 = EV >= 5%)", "", B.to_markdown(index=False), "",
           "## 3. Majority sides (ledger), by whether the model's probability beats the posted price", "", MR.to_markdown(index=False), "",
           f"Latest-date fitted coefficients: stage1 {co}; stage2 {({k: round(v, 3) for k, v in prm[-1]['stage2'].items()})}; stage3 (a,b,c) {[round(x, 3) for x in prm[-1]['stage3_abc']]}.", ""]
    open(os.path.join(RES, "RESULTS.md"), "w").write("\n".join(txt)); print("\n".join(txt))


if __name__ == "__main__":
    main()

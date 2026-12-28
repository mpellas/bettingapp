#!/usr/bin/env python3
"""NHL SOG challenger v4 core (PAPER ONLY, display/shadow only; read-only on the frozen champion c3ab760178).

Starts from the v3 structure (champion mu -> layer A league-level rescale) and adds, in order, each a separate variant:
  A   v3 layer A: mu x (league shots/team-game this season to date / league level of the seasons the player's games come from),
      clip 0.80-1.10. This is the league-baseline drift (31.6 shots/team-game in 2021-22 -> ~27.4 now).
  R   recency: Poisson GLM stage on log(mu_A) offset with ln((r10+.3)/(mu_A+.3)), ln((r5+.3)/(mu_A+.3)) and
      ln((season-to-date+.3)/(mu_A+.3)) (season shrunk to mu_A below 5 games). Tester1's correction: the model-ahead losers are where
      the champion leaned on longer-run numbers, so recent and current-season rates get weight, learned walk-forward (ridge).
  RS  pregame ice time: today's DailyFaceoff line slot / PP unit (stored D snapshots) vs the player's usual slot
      (mode of his prior <=10 stored DFO slots if >=3 observations, else TOI rank in his team's game roster / DFO lineup;
      usual PP1 = PP1 in >=50% of the stored slots, else top-5 PP TOI on the team). line_up/line_down/pp_gain/pp_loss, ridge.
  H   hot streak as its own input: line-level logistic on the NB probability, logit P(X>=k) = a + b*logit(p_RS,k) + c*(hits5_k/5 - p_RS,k),
      hits5_k = games of the last 5 with shots >= k (pooled over k = 2..5, i.e. lines 1.5..4.5). v4 = H.
Every fit uses only rows dated strictly before the prediction date and only 2026-27 games from train_from (the champion's out-of-sample period).
"""
import glob, json, os, sys
import numpy as np
import pandas as pd
from scipy import optimize
from scipy.special import expit, logit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "challenger_v3"))
import v3core as V3                      # read-only reuse: panel, factor A, NB helpers
CFG = json.load(open(os.path.join(HERE, "config.json")))
K = V3.K_CHAMP
p_ge, thr_of_line = V3.p_ge, V3.thr_of_line
S1_COLS = ["x_r10", "x_r5", "x_cs"]
S2_COLS = ["line_up", "line_down", "pp_gain", "pp_loss"]
SP_COLS = ["x_oppd_chg", "x_oppd_lvl"]
VARIANTS = ["champ", "A", "R", "RS", "RSP", "v4"]


def lg(p):
    return logit(np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6))


# ------------------------------------------------------------------ full game logs (toi, pp toi) read-only
def load_logs():
    L = pd.concat([pd.read_pickle(f) for f in sorted(glob.glob(os.path.join(ROOT, "data", "s202[56].pkl")))]).drop_duplicates(["playerId", "gameId"])
    L = L.sort_values(["gameDate", "gameId"]).reset_index(drop=True)
    L["toi"] = L.timeOnIcePerGame / 60.0
    L["pptoi"] = L.ppTimeOnIce.fillna(0) / 60.0
    L["D"] = (L.positionCode == "D").astype(int)
    return L[["playerId", "gameId", "gameDate", "season", "teamAbbrev", "opponentTeamAbbrev", "homeRoad", "shots", "toi", "pptoi", "D"]]


# ------------------------------------------------------------------ form features (strictly prior games)
def add_form(logs, queries=None):
    """Rolling prior-game features for every real row of logs, plus placeholder rows for `queries`
    (DataFrame [playerId, gameDate, season, teamAbbrev]; shots NaN) so tomorrow's rows get features through the last real game."""
    L = logs[["playerId", "gameId", "gameDate", "season", "teamAbbrev", "shots", "toi", "pptoi", "D"]].copy()
    L["_q"] = 0
    if queries is not None and len(queries):
        Q = queries.copy(); Q["gameId"] = -1 - np.arange(len(Q)); Q["shots"] = np.nan; Q["toi"] = np.nan; Q["pptoi"] = np.nan; Q["D"] = 0; Q["_q"] = 1
        L = pd.concat([L, Q[L.columns]], ignore_index=True)
    L = L.sort_values(["playerId", "gameDate", "gameId"]).reset_index(drop=True)
    g = L.groupby("playerId", sort=False)
    sh = g.shots.shift(1)
    L["_s"] = sh
    gs = L.groupby("playerId", sort=False)["_s"]
    L["r5"] = gs.transform(lambda s: s.rolling(5, min_periods=3).mean())
    L["r10"] = gs.transform(lambda s: s.rolling(10, min_periods=5).mean())
    for k in CFG["stage3_thresholds"]:
        L[f"_h{k}"] = (L._s >= k).astype(float).where(L._s.notna())
        L[f"hits5_{k}"] = L.groupby("playerId", sort=False)[f"_h{k}"].transform(lambda s: s.rolling(5, min_periods=5).sum())
    # current-season to date (prior games only)
    gps = L.groupby(["playerId", "season"], sort=False)["_s"]
    L["cs_sum"] = gps.transform(lambda s: s.fillna(0).cumsum())
    L["cs_n"] = gps.transform(lambda s: s.notna().astype(int).cumsum())
    L["toi_r10"] = L.groupby("playerId", sort=False).toi.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    L["pptoi_r10"] = L.groupby("playerId", sort=False).pptoi.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    keep = ["playerId", "gameId", "gameDate", "r5", "r10", "cs_sum", "cs_n", "toi_r10", "pptoi_r10"] + [f"hits5_{k}" for k in CFG["stage3_thresholds"]]
    return L[keep + ["_q", "teamAbbrev", "D"]]


def stage1_x(df, muA):
    c = CFG["form_shrink"]
    m = np.asarray(muA, float)
    n = df.cs_n.values.astype(float); mn = CFG["season_min_games"]
    cs_mean = np.where(n > 0, df.cs_sum.values / np.maximum(n, 1), m)
    cs = np.where(n >= mn, cs_mean, (cs_mean * n + (mn - n) * m) / mn)
    r10 = np.where(np.isfinite(df.r10.values), df.r10.values, m)
    r5 = np.where(np.isfinite(df.r5.values), df.r5.values, m)
    out = pd.DataFrame({"x_r10": np.log((r10 + c) / (m + c)), "x_r5": np.log((r5 + c) / (m + c)), "x_cs": np.log((cs + c) / (m + c))}, index=df.index)
    return out


# ------------------------------------------------------------------ ridge Poisson with offset
def fit_poisson(X, y, off_mu, l2, intercept=True):
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.log(np.asarray(off_mu, float))
    Z = np.column_stack([np.ones(len(X)), X]) if intercept else X
    pen = np.ones(Z.shape[1]) * l2
    if intercept: pen[0] = 0.5
    def f(b):
        eta = np.clip(off + Z @ b, -6, 4); mu = np.exp(eta)
        loss = (mu - y * eta).sum() + (pen * b * b).sum()
        grad = Z.T @ (mu - y) + 2 * pen * b
        return loss, grad
    r = optimize.minimize(f, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B")
    return r.x


def apply_poisson(b, X, mu, intercept=True):
    X = np.asarray(X, float)
    Z = np.column_stack([np.ones(len(X)), X]) if intercept else X
    return np.asarray(mu, float) * np.exp(np.clip(Z @ b, -1, 1))


# ------------------------------------------------------------------ stage 3: hot streak logistic
def fit_hot(p_by_k, hits_by_k, y_by_k, l2):
    """pooled over thresholds. arrays already stacked. Returns (a, b, c)."""
    x, h, y = (np.asarray(a, float) for a in (p_by_k, hits_by_k, y_by_k))
    lx = lg(x); hz = h / 5.0 - x
    def f(t):
        eta = t[0] + t[1] * lx + t[2] * hz
        p = np.clip(expit(eta), 1e-7, 1 - 1e-7)
        loss = -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum() + l2 * (t[0] ** 2 + (t[1] - 1) ** 2 + t[2] ** 2)
        g = expit(eta) - y
        grad = np.array([g.sum() + 2 * l2 * t[0], (g * lx).sum() + 2 * l2 * (t[1] - 1), (g * hz).sum() + 2 * l2 * t[2]])
        return loss, grad
    r = optimize.minimize(f, [0.0, 1.0, 0.0], jac=True, method="L-BFGS-B")
    return tuple(float(v) for v in r.x)


def apply_hot(t, p, hits):
    p = np.asarray(p, float)
    return expit(t[0] + t[1] * lg(p) + t[2] * (np.asarray(hits, float) / 5.0 - p))


# ------------------------------------------------------------------ DFO slots: stored D snapshots
TIER = {"f1": 1, "f2": 1, "f3": 2, "f4": 3, "d1": 1, "d2": 2, "d3": 3}


def load_slots():
    p = os.path.join(HERE, "dfo_slots.csv")
    S = pd.read_csv(p, dtype={"gdate": str}) if os.path.exists(p) else pd.DataFrame(columns=["gdate", "team", "nhl_id", "ev", "pp"])
    S = S[S.nhl_id.notna()].copy(); S["nhl_id"] = S.nhl_id.astype(int)
    S["tier"] = S.ev.map(TIER); S["pp1"] = (S.pp.fillna("") == "pp1").astype(int)
    S["date_iso"] = S.gdate.str[:4] + "-" + S.gdate.str[4:6] + "-" + S.gdate.str[6:]
    return S.sort_values(["nhl_id", "gdate"]).drop_duplicates(["nhl_id", "gdate"], keep="last")


def slot_features(rows, S, logsF):
    """rows: DataFrame [nhl_id, gameDate(iso), teamAbbrev, D, toi_r10, pptoi_r10, gameId?]. Adds usual_line_tier, usual_pp1, today_tier,
    today_pp1, usual_src, line_up, line_down, pp_gain, pp_loss (0 when today's DFO slot is not stored)."""
    rows = rows.copy()
    today = S.set_index(["nhl_id", "date_iso"])
    hist_by_pid = {pid: g for pid, g in S.groupby("nhl_id")}
    tt, tp, ut, up, src = [], [], [], [], []
    # TOI-rank fallback: rank within (team, date) roster over players present in `rows` (game roster / pass roster)
    rk = rows.copy()
    rk["_grp"] = rk.D.astype(int)
    rk["toi_rank"] = rk.groupby(["teamAbbrev", "gameDate", "_grp"]).toi_r10.rank(ascending=False, method="first")
    rk["pp_rank"] = rk.groupby(["teamAbbrev", "gameDate"]).pptoi_r10.rank(ascending=False, method="first")
    for i, r in enumerate(rk.itertuples(index=False)):
        key = (int(r.nhl_id), r.gameDate)
        t = today.loc[key] if key in today.index else None
        tt.append(float(t.tier) if t is not None else np.nan); tp.append(float(t.pp1) if t is not None else np.nan)
        h = hist_by_pid.get(int(r.nhl_id))
        if h is not None:
            h = h[h.date_iso < r.gameDate].tail(CFG["usual_slot_window"])
        if h is not None and len(h) >= CFG["usual_slot_min_obs"]:
            ut.append(float(h.tier.mode().iloc[0])); up.append(float(h.pp1.mean() >= 0.5)); src.append("dfo_hist")
        else:
            rn = r.toi_rank
            if pd.isna(rn): ut.append(np.nan); up.append(np.nan); src.append("none")
            else:
                if r.D: tier = 1 if rn <= 2 else 2 if rn <= 4 else 3
                else: tier = 1 if rn <= 6 else 2 if rn <= 9 else 3
                ut.append(float(tier)); up.append(float(r.pp_rank <= 5) if pd.notna(r.pp_rank) else np.nan); src.append("toi_rank")
    rows["today_tier"], rows["today_pp1"], rows["usual_tier"], rows["usual_pp1"], rows["usual_src"] = tt, tp, ut, up, src
    has = rows.today_tier.notna() & rows.usual_tier.notna()
    d = (rows.usual_tier - rows.today_tier).where(has, 0.0)            # +: promoted (lower tier number today)
    rows["line_up"] = d.clip(lower=0, upper=2); rows["line_down"] = (-d).clip(lower=0, upper=2)
    hp = rows.today_pp1.notna() & rows.usual_pp1.notna()
    pd_ = (rows.today_pp1 - rows.usual_pp1).where(hp, 0.0)
    rows["pp_gain"] = pd_.clip(lower=0); rows["pp_loss"] = (-pd_).clip(lower=0)
    rows["slot_known"] = has.astype(int)
    return rows


# ------------------------------------------------------------------ score one date
def score_date(d_iso, rows, panel_tr, hist_slim, tg, slotS):
    """rows: DataFrame with [nhl_id, line, mu, nv_over, gameDate, season, form cols, slot cols]. panel_tr: training panel rows dated < d
    with form + slot features and fA_panel. Returns (out DataFrame of probabilities/mu columns, params dict)."""
    rows = rows.copy()
    q = pd.DataFrame({"playerId": rows.nhl_id.values, "gameDate": d_iso, "season": rows.season.values})
    fA, refA, lnow = V3.factor_A(hist_slim[hist_slim.gameDate < d_iso], q, tg[tg.gameDate < d_iso])
    rows["fA"] = fA; rows["mu_A"] = rows.mu.values * fA
    tr = panel_tr[(panel_tr.gameDate >= CFG["train_from"]) & (panel_tr.gameDate < d_iso) & (panel_tr.n_prior_ok == 1)].copy()
    tr["mu_A"] = tr.mu * tr.fA_panel
    tr = tr[tr.mu_A >= 0.3]
    params = {"n_train": int(len(tr))}
    # stage 1
    if len(tr) >= 1500:
        X1 = stage1_x(tr, tr.mu_A.values)
        b1 = fit_poisson(X1.values, tr.shots.values, tr.mu_A.values, CFG["stage1_l2"])
        tr["mu_R"] = apply_poisson(b1, X1.values, tr.mu_A.values)
        rows["mu_R"] = apply_poisson(b1, stage1_x(rows, rows.mu_A.values).values, rows.mu_A.values)
    else:
        b1 = np.zeros(1 + len(S1_COLS)); tr["mu_R"] = tr.mu_A; rows["mu_R"] = rows.mu_A
    params["stage1"] = dict(zip(["b0"] + S1_COLS, map(float, b1)))
    # stage 2 (only rows with a stored DFO slot for that game)
    s2 = tr[tr.slot_known == 1]
    if len(s2) >= 800:
        b2 = fit_poisson(s2[S2_COLS].values, s2.shots.values, s2.mu_R.values, CFG["stage2_l2"], intercept=False)
        tr["mu_RS"] = apply_poisson(b2, tr[S2_COLS].values, tr.mu_R.values, intercept=False)
        rows["mu_RS"] = apply_poisson(b2, rows[S2_COLS].values, rows.mu_R.values, intercept=False)
        params["n_slot_train"] = int(len(s2)); params["n_slot_changed"] = int(((s2[S2_COLS] > 0).any(axis=1)).sum())
    else:
        b2 = np.zeros(len(S2_COLS)); tr["mu_RS"] = tr.mu_R; rows["mu_RS"] = rows.mu_R
    params["stage2"] = dict(zip(S2_COLS, map(float, b2)))
    # stage P: opponent D-unit (pairing) feature, rows whose opponent D projection is stored (oppd_known)
    tr["mu_RSP"] = tr.mu_RS; rows["mu_RSP"] = rows.mu_RS; bP = np.zeros(len(SP_COLS))
    if "oppd_known" in tr.columns:
        sp = tr[tr.oppd_known == 1]
        if len(sp) >= 800:
            bP = fit_poisson(sp[SP_COLS].values, sp.shots.values, sp.mu_RS.values, CFG["stageP_l2"], intercept=False)
            tr["mu_RSP"] = np.where(tr.oppd_known == 1, apply_poisson(bP, tr[SP_COLS].values, tr.mu_RS.values, intercept=False), tr.mu_RS)
            rows["mu_RSP"] = np.where(rows.oppd_known.fillna(0) == 1, apply_poisson(bP, rows[SP_COLS].fillna(0).values, rows.mu_RS.values, intercept=False), rows.mu_RS)
            params["n_oppd_train"] = int(len(sp))
    params["stageP"] = dict(zip(SP_COLS, map(float, bP)))
    base = "mu_RSP" if CFG.get("use_pairing") else "mu_RS"
    # stage 3 on synthetic thresholds (panel rows, every skater-game)
    ths = CFG["stage3_thresholds"]
    P, Hh, Y = [], [], []
    for k in ths:
        P.append(p_ge(tr[base].values, k)); Hh.append(tr[f"hits5_{k}"].values); Y.append((tr.shots.values >= k).astype(float))
    P, Hh, Y = np.concatenate(P), np.concatenate(Hh), np.concatenate(Y)
    ok = np.isfinite(Hh)
    t3 = fit_hot(P[ok], Hh[ok], Y[ok], CFG["stage3_l2"]) if ok.sum() >= 3000 else (0.0, 1.0, 0.0)
    params["stage3_abc"] = list(t3)
    kthr = thr_of_line(rows.line.values)
    out = pd.DataFrame(index=rows.index)
    out["p_champ"] = p_ge(rows.mu.values, kthr)
    out["p_A"] = p_ge(rows.mu_A.values, kthr)
    out["p_R"] = p_ge(rows.mu_R.values, kthr)
    out["p_RS"] = p_ge(rows.mu_RS.values, kthr)
    out["p_RSP"] = p_ge(rows.mu_RSP.values, kthr)
    hits = np.array([rows[f"hits5_{int(k)}"].iloc[i] if int(k) in ths else np.nan for i, k in enumerate(kthr)], float)
    h_ok = np.isfinite(hits) & (kthr <= max(ths))
    pbase = out.p_RSP if CFG.get("use_pairing") else out.p_RS
    pv = pbase.values.copy()
    pv[h_ok] = apply_hot(t3, pbase.values[h_ok], hits[h_ok])
    out["p_v4"] = pv
    out["hits5"] = hits
    for c in ("fA", "mu_A", "mu_R", "mu_RS", "mu_RSP"):
        out[c] = rows[c].values
    return out, params

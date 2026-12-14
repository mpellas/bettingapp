#!/usr/bin/env python3
"""NHL SOG challenger v3 core (paper only; read-only on the champion c3ab760178).

Layers on top of the champion's own mu (never retrains it):
  A  league-level rescale of mu: L_now(d) / ref, ref = league shots per team-game of the seasons the
     player's prior games come from (50% last 30 prior games, 50% career prior games; the current
     season's level is its to-date level before d). Only games before d.
  B  dispersion by home/away x line: per (home/away, threshold k) Platt recalibration of the NB
     P(X >= k) from the champion's NB(k=21.86) at the layer's mu; fit on the all-skater panel
     (2026-27 games from Oct 11, champion out-of-sample, mu >= 0.9) before d.
  Bnb diagnostic: NB dispersion k refit separately for home and away (cannot go under Poisson).
  C  per-arena (home team) shot-count factor on mu: residual ratio sum(actual)/sum(mu) of every
     skater in games at that arena, relative to the league ratio, 2025-26 at weight 0.5 + 2026-27,
     shrunk toward 1 with 15 games of prior weight. Before d only.
  D  line x model-lean Platt patch on top of ABC, fit on graded DK line rows before d.
Every fit uses only data dated strictly before the prediction date d.
"""
import glob, json, os, sys
import numpy as np
import pandas as pd
from scipy import stats, optimize
from scipy.special import expit, logit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, "config.json")))
RAW = os.path.join(HERE, "raw")
K_CHAMP = json.load(open(os.path.join(ROOT, "models", f"model_{CFG['base_model_hash']}.json")))["k"]


# ---------------------------------------------------------------- panel (champion mu for every skater-game)
def build_panel_from_data():
    """Champion mu for every skater-game of 2025-26 and 2026-27 (n_prior >= 5), via the frozen
    features.py + model file (read-only). Also returns the slim history needed for factor A."""
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        sys.path.insert(0, ROOT)
        import features as FE
        import lightgbm as lgb
        h = open("models/CURRENT").read().strip()
        assert h == CFG["base_model_hash"], f"models/CURRENT is {h}, expected {CFG['base_model_hash']}"
        meta = json.load(open(f"models/model_{h}.json"))
        m = lgb.Booster(model_file=f"models/model_{h}.txt")
        df = FE.load()
        hist = df[["playerId", "gameId", "gameDate", "season", "teamAbbrev", "opponentTeamAbbrev", "homeRoad", "shots"]].copy()
        df = FE.feats(df)
        df = df[(df.n_prior >= 5) & (df.season >= 2025)].copy()
        df["mu"] = m.predict(df[meta["features"]])
    finally:
        os.chdir(cwd)
    panel = df[["playerId", "gameId", "gameDate", "season", "teamAbbrev", "opponentTeamAbbrev", "homeRoad", "shots", "mu"]].copy()
    panel["home"] = (panel.homeRoad == "H").astype(int)
    panel["arena"] = np.where(panel.home == 1, panel.teamAbbrev, panel.opponentTeamAbbrev)
    panel = panel.drop(columns=["homeRoad"]).sort_values(["gameDate", "gameId", "playerId"]).reset_index(drop=True)
    hist = hist.sort_values(["gameDate", "gameId", "playerId"]).reset_index(drop=True)
    return panel, hist


# ---------------------------------------------------------------- A: league level
def team_game_shots(hist):
    tg = hist.groupby(["gameId", "gameDate", "season", "teamAbbrev"], as_index=False).shots.sum()
    return tg


def season_levels(tg):
    return tg.groupby("season").shots.mean().to_dict()


def level_to_date(tg, season, d_iso):
    t = tg[(tg.season == season) & (tg.gameDate < d_iso)]
    return float(t.shots.mean()) if len(t) else np.nan


def factor_A(hist, queries, tg=None):
    """queries: DataFrame [playerId, gameDate (iso str), season]. Returns np.array factor (clipped), ref, lnow.
    Uses only the player's games with gameDate < query date, and league levels before that date."""
    tg = team_game_shots(hist) if tg is None else tg
    full = season_levels(tg)
    w30, wc = CFG["A_ref_weights"]["last30"], CFG["A_ref_weights"]["career"]
    lo, hi = CFG["A_clip"]
    # cache league to-date levels per (season, date)
    tg_sorted = tg.sort_values("gameDate")
    cache = {}
    def lnow(season, d):
        key = (season, d)
        if key not in cache:
            cache[key] = level_to_date(tg_sorted, season, d)
        return cache[key]
    seasons = sorted(set(hist.season.unique()) | set(queries.season.unique()))
    sidx = {s: j for j, s in enumerate(seasons)}
    hp = hist[["playerId", "gameDate", "season"]].sort_values(["playerId", "gameDate"])
    groups = {}
    for pid, g in hp.groupby("playerId", sort=False):
        oh = np.zeros((len(g) + 1, len(seasons)))
        oh[np.arange(1, len(g) + 1), [sidx[s] for s in g.season.values]] = 1
        groups[pid] = (g.gameDate.values, np.cumsum(oh, axis=0))
    out_f, out_ref, out_now = [], [], []
    for pid, d, s in zip(queries.playerId.values, queries.gameDate.values, queries.season.values):
        ln = lnow(s, d)
        if pid not in groups or not np.isfinite(ln):
            out_f.append(1.0); out_ref.append(np.nan); out_now.append(ln); continue
        dates, cum = groups[pid]
        i = int(np.searchsorted(dates, d, side="left"))
        if i == 0:
            out_f.append(1.0); out_ref.append(np.nan); out_now.append(ln); continue
        L = np.nan_to_num(np.array([ln if x == s else full.get(x, np.nan) for x in seasons], dtype=float))
        car = cum[i]; l30 = cum[i] - cum[max(i - 30, 0)]
        ref = w30 * (l30 @ L) / l30.sum() + wc * (car @ L) / car.sum()
        out_f.append(float(np.clip(ln / ref, lo, hi))); out_ref.append(ref); out_now.append(ln)
    return np.array(out_f), np.array(out_ref), np.array(out_now)


# ---------------------------------------------------------------- NB helpers
def p_ge(mu, kthr, k=K_CHAMP):
    """P(X >= kthr) under NB(mean mu, size k)."""
    mu = np.asarray(mu, float)
    return 1 - stats.nbinom.cdf(np.asarray(kthr) - 1, k, k / (k + mu))


def thr_of_line(line):
    return (np.floor(np.asarray(line, float)) + 1).astype(int)


def platt_fit(x, y, l2, center=(0.0, 1.0)):
    def loss(th):
        p = np.clip(expit(th[0] + th[1] * x), 1e-7, 1 - 1e-7)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum() + l2 * ((th[0] - center[0]) ** 2 + (th[1] - center[1]) ** 2)
    r = optimize.minimize(loss, list(center), method="L-BFGS-B", bounds=[(-2, 2), (0.2, 3.0)])
    return float(r.x[0]), float(r.x[1])


def lg(p):
    return logit(np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6))


# ---------------------------------------------------------------- B: home/away x threshold recalibration
def fit_B(train, mu_col):
    """train: panel rows (date < d). Returns {(home, kthr): (a, b, n)}."""
    t = train[(train.gameDate >= CFG["panel_min_date_B"]) & (train[mu_col] >= CFG["panel_min_mu"])]
    out = {}
    for home in (0, 1):
        th = t[t.home == home]
        for kthr in CFG["B_thresholds"]:
            n = len(th)
            if n < CFG["B_min_rows"]:
                continue
            x = lg(p_ge(th[mu_col].values, kthr))
            y = (th.shots.values >= kthr).astype(float)
            a, b = platt_fit(x, y, CFG["B_l2"])
            out[(home, kthr)] = (a, b, n)
    return out


def apply_B(params, mu, home, line):
    kthr = thr_of_line(line)
    p = p_ge(mu, kthr)
    out = p.copy()
    for i in range(len(out)):
        ab = params.get((int(home[i]), int(kthr[i])))
        if ab is not None:
            out[i] = expit(ab[0] + ab[1] * lg(p[i]))
    return out


def fit_Bnb(train, mu_col):
    t = train[(train.gameDate >= CFG["panel_min_date_B"]) & (train[mu_col] >= CFG["panel_min_mu"])]
    out = {}
    for home in (0, 1):
        th = t[t.home == home]
        if len(th) < CFG["B_min_rows"]:
            continue
        y, mu = th.shots.values, th[mu_col].values
        r = optimize.minimize_scalar(lambda k: -stats.nbinom.logpmf(y, k, k / (k + mu)).sum(), bounds=(0.5, 1000), method="bounded")
        out[home] = (float(r.x), len(th))
    return out


def apply_Bnb(params, mu, home, line):
    kthr = thr_of_line(line)
    ks = np.array([params.get(int(h), (K_CHAMP, 0))[0] for h in home])
    mu = np.asarray(mu, float)
    return 1 - stats.nbinom.cdf(kthr - 1, ks, ks / (ks + mu))


# ---------------------------------------------------------------- C: arena factor
def fit_C(train, mu_col):
    w = train.season.astype(str).map(CFG["C_seasons_weight"]).fillna(0.0).values
    t = train.assign(_w=w)
    t = t[t._w > 0]
    if t.empty:
        return {}
    tot = (t.shots * t._w).sum() / (t[mu_col] * t._w).sum()
    g = t.groupby("arena").apply(lambda x: pd.Series({
        "act": (x.shots * x._w).sum(), "mu": (x[mu_col] * x._w).sum(),
        "games": (x.drop_duplicates("gameId")._w).sum()}), include_groups=False)
    m = CFG["C_shrink_games"]
    lo, hi = CFG["C_clip"]
    out = {}
    for arena, r in g.iterrows():
        ratio = (r.act / r.mu) / tot
        f = 1 + (ratio - 1) * r.games / (r.games + m)
        out[arena] = (float(np.clip(f, lo, hi)), float(r.games))
    return out


def apply_C(params, arena):
    return np.array([params.get(a, (1.0, 0))[0] for a in arena])


# ---------------------------------------------------------------- D: line x lean patch (graded DK lines)
def line_bucket(line):
    l = np.asarray(line, float)
    return np.where(l <= 1.5, "1.5", np.where(l <= 2.5, "2.5", "3.5+"))


def fit_D(train_p, train_nv, train_line, train_y):
    out = {}
    train_p, train_nv, train_line, train_y = (np.asarray(a, float) for a in (train_p, train_nv, train_line, train_y))
    lean = np.where(train_p > train_nv, "OVER", "UNDER")
    lb = line_bucket(train_line)
    for b in ("1.5", "2.5", "3.5+"):
        for s in ("OVER", "UNDER"):
            sel = (lb == b) & (lean == s)
            if sel.sum() < CFG["D_min_rows"]:
                continue
            a, bb = platt_fit(lg(train_p[sel]), train_y[sel].astype(float), CFG["D_l2"])
            out[(b, s)] = (a, bb, int(sel.sum()))
    return out


def apply_D(params, p, nv, line):
    lean = np.where(p > nv, "OVER", "UNDER")
    lb = line_bucket(line)
    out = np.asarray(p, float).copy()
    for i in range(len(out)):
        ab = params.get((lb[i], lean[i]))
        if ab is not None:
            out[i] = expit(ab[0] + ab[1] * lg(out[i]))
    return out


# ---------------------------------------------------------------- variants for one prediction date
VARIANTS = ["champ", "A", "A_Bnb", "AB", "AC", "ABC", "ABCD"]


def score_date(d_iso, rows, panel, hist, tg, graded_hist=None):
    """rows: DataFrame for prediction date d with [nhl_id, line, mu, nv_over, home, arena].
    panel: champion mu panel (any dates; filtered < d here). graded_hist: prior graded rows with
    columns [p_ABC, nv_over, line, y] dated < d (for D). Returns (DataFrame of p_* columns, params dict)."""
    rows = rows.copy()
    tr = panel[panel.gameDate < d_iso].copy()
    q = pd.DataFrame({"playerId": rows.nhl_id.values, "gameDate": d_iso, "season": int(d_iso[:4]) if d_iso[5:7] >= "09" else int(d_iso[:4]) - 1})
    fA, refA, lnow = factor_A(hist[hist.gameDate < d_iso], q, tg[tg.gameDate < d_iso])
    rows["fA"], rows["refA"], rows["lnow"] = fA, refA, lnow
    rows["mu_A"] = rows.mu.values * fA
    # training panel at the same layers (panel rows' own A factors are precomputed in column fA_panel)
    tr["mu_A"] = tr.mu * tr.fA_panel
    pC = fit_C(tr, "mu_A")
    tr["mu_AC"] = tr.mu_A * apply_C(pC, tr.arena.values)
    pB = fit_B(tr, "mu_A")
    pBnb = fit_Bnb(tr, "mu_A")
    pBC = fit_B(tr, "mu_AC")
    rows["fC"] = apply_C(pC, rows.arena.values)
    rows["mu_AC"] = rows.mu_A * rows.fC
    home, line = rows.home.values, rows.line.values
    kthr = thr_of_line(line)
    out = pd.DataFrame(index=rows.index)
    out["p_champ"] = p_ge(rows.mu.values, kthr)
    out["p_A"] = p_ge(rows.mu_A.values, kthr)
    out["p_A_Bnb"] = apply_Bnb(pBnb, rows.mu_A.values, home, line)
    out["p_AB"] = apply_B(pB, rows.mu_A.values, home, line)
    out["p_AC"] = p_ge(rows.mu_AC.values, kthr)
    out["p_ABC"] = apply_B(pBC, rows.mu_AC.values, home, line)
    pD = {}
    if graded_hist is not None and len(graded_hist):
        pD = fit_D(graded_hist.p_ABC.values, graded_hist.nv_over.values, graded_hist.line.values, graded_hist.y.values)
    out["p_ABCD"] = apply_D(pD, out.p_ABC.values, rows.nv_over.values, line)
    for c in ("fA", "refA", "lnow", "mu_A", "fC", "mu_AC"):
        out[c] = rows[c].values
    params = {"B": {f"{'H' if h else 'A'}_ge{k}": v for (h, k), v in pB.items()},
              "BC": {f"{'H' if h else 'A'}_ge{k}": v for (h, k), v in pBC.items()},
              "Bnb": {("H" if h else "A"): v for h, v in pBnb.items()},
              "C": pC, "D": {f"{b}_{s}": v for (b, s), v in pD.items()}}
    return out, params


def add_panel_A(panel, hist):
    """Precompute factor A for every panel row (its own game date; only earlier games used)."""
    tg = team_game_shots(hist)
    q = panel[["playerId", "gameDate", "season"]]
    f, ref, ln = factor_A(hist, q, tg)
    panel = panel.copy()
    panel["fA_panel"] = f
    return panel, tg

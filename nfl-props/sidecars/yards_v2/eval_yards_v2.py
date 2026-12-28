"""NFL Yards v2 Sidecar Challenger — Strict Walk-Forward Calibration & Tail-Damping Evaluation.

Paper only. Reads frozen 2025 ESPN BET predictions and 2026 wk5-11 tracked parquets read-only.
Never touches frozen models, preregs, track.py, or pregame.py.

Candidates (all fit strictly on (season, week) < t):
  B0_market       : p_mkt_over (no-vig market)
  B1_frozen_raw   : p_over_D / p_over_model (frozen 2026_wk5-18 raw model)
  B2_frozen_hier  : existing frozen hier_stacker (sigma_a=0.02, sigma_b=0.1, tau=0.05, sigma_c0=0.1)
  C1_temp_shrink  : Market-anchored linear logit shrinkage per market (a_m = 0, ridge on c_m)
  C2_tail_damp    : Market-anchored tanh tail-damped shrinkage (a_m = 0, tau_cap = logit(0.65) = 0.619)
  C3_tail_damp_a  : C2_tail_damp + mildly regularized per-market intercept (sigma_a = 0.08)
  C4_rec_only     : C2_tail_damp on rec_yds only (pass_yds & rush_yds = market)
  C5_hinge_tail   : Market-anchored 2-slope hinge (body |delta| <= 0.619, tail max(|delta|-0.619, 0))
"""
from __future__ import annotations

import glob
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path("/workspace/nfl-props")
OUT_DIR = ROOT / "sidecars" / "yards_v2"
MARKETS = ("pass_yds", "rec_yds", "rush_yds")
TAU_CAP = float(np.log(0.65 / 0.35))  # 0.6190392... pre-specified from 65% tail threshold


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def expit(z):
    z = np.asarray(z, float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def am_to_imp(o):
    o = np.asarray(o, float)
    return np.where(o > 0, 100.0 / (o + 100.0), -o / (-o + 100.0))


def am_to_dec(o):
    o = np.asarray(o, float)
    return np.where(o > 0, 1.0 + o / 100.0, 1.0 + 100.0 / (-o))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def game_cluster_ci(diff_vals, game_ids, n_boot=4000, seed=42):
    """Game-clustered bootstrap 95% CI for mean(diff_vals)."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"d": diff_vals, "g": game_ids})
    groups = [g["d"].values for _, g in df.groupby("g", sort=True)]
    G = len(groups)
    if G < 2:
        m = float(np.mean(diff_vals))
        return m, m, m
    sums = np.array([x.sum() for x in groups])
    cnts = np.array([len(x) for x in groups])
    idx = rng.integers(0, G, size=(n_boot, G))
    means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return float(np.mean(diff_vals)), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


# ── Fitters (all MAP logistic regression, strictly on training arrays) ──────────

def fit_c1_temp(xm, xd, y, sigma_c=0.25):
    """logit p = xm + c * (xd - xm), c ~ N(0, sigma_c^2)."""
    delta = xd - xm
    def f(th):
        c = th[0]
        z = xm + c * delta
        p = expit(z)
        nll = np.sum(np.logaddexp(0.0, z) - y * z) + (c ** 2) / (2.0 * sigma_c ** 2)
        g = np.sum((p - y) * delta) + c / (sigma_c ** 2)
        return nll, np.array([g])
    res = minimize(f, np.array([0.0]), jac=True, method="L-BFGS-B")
    return float(res.x[0])


def fit_c2_tanh(xm, xd, y, tau=TAU_CAP, sigma_c=0.35):
    """logit p = xm + c * tau * tanh((xd - xm) / tau), c ~ N(0, sigma_c^2)."""
    phi = tau * np.tanh((xd - xm) / tau)
    def f(th):
        c = th[0]
        z = xm + c * phi
        p = expit(z)
        nll = np.sum(np.logaddexp(0.0, z) - y * z) + (c ** 2) / (2.0 * sigma_c ** 2)
        g = np.sum((p - y) * phi) + c / (sigma_c ** 2)
        return nll, np.array([g])
    res = minimize(f, np.array([0.0]), jac=True, method="L-BFGS-B")
    return float(res.x[0])


def fit_c3_tanh_bias(xm, xd, y, tau=TAU_CAP, sigma_a=0.08, sigma_c=0.35):
    """logit p = a + xm + c * tau * tanh((xd - xm) / tau)."""
    phi = tau * np.tanh((xd - xm) / tau)
    def f(th):
        a, c = th[0], th[1]
        z = a + xm + c * phi
        p = expit(z)
        nll = (np.sum(np.logaddexp(0.0, z) - y * z)
               + (a ** 2) / (2.0 * sigma_a ** 2)
               + (c ** 2) / (2.0 * sigma_c ** 2))
        ga = np.sum(p - y) + a / (sigma_a ** 2)
        gc = np.sum((p - y) * phi) + c / (sigma_c ** 2)
        return nll, np.array([ga, gc])
    res = minimize(f, np.array([0.0, 0.0]), jac=True, method="L-BFGS-B")
    return float(res.x[0]), float(res.x[1])


def fit_c5_hinge(xm, xd, y, tau=TAU_CAP, sigma_b=0.35, sigma_t=0.20):
    """logit p = xm + c_body * clip(delta, -tau, tau) + c_tail * (delta - clip(delta, -tau, tau))."""
    delta = xd - xm
    body = np.clip(delta, -tau, tau)
    tail = delta - body
    def f(th):
        cb, ct = th[0], th[1]
        z = xm + cb * body + ct * tail
        p = expit(z)
        nll = (np.sum(np.logaddexp(0.0, z) - y * z)
               + (cb ** 2) / (2.0 * sigma_b ** 2)
               + (ct ** 2) / (2.0 * sigma_t ** 2))
        gb = np.sum((p - y) * body) + cb / (sigma_b ** 2)
        gt = np.sum((p - y) * tail) + ct / (sigma_t ** 2)
        return nll, np.array([gb, gt])
    res = minimize(f, np.array([0.0, 0.0]), jac=True, method="L-BFGS-B")
    return float(res.x[0]), float(res.x[1])


def fit_hier_frozen(mk_idx, xm, xd, y, n_m=3):
    """Exact replica of frozen calibration.fit_hier for reproducing B2_frozen_hier on 2025 too."""
    M = n_m
    sa, sb, tau, sc0 = 0.02, 0.1, 0.05, 0.1
    oh = np.eye(M)[mk_idx]
    X = np.column_stack([oh, xm, oh * xd[:, None], np.zeros(len(y))])
    th0 = np.r_[np.zeros(M), 1.0, np.zeros(M), 0.0]

    def f(th):
        z = X @ th
        p = expit(z)
        nll = np.sum(np.logaddexp(0.0, z) - y * z)
        g = X.T @ (p - y)
        a, b, c, c0 = th[:M], th[M], th[M + 1:2 * M + 1], th[-1]
        pv = ((a @ a) / (2 * sa ** 2) + (b - 1) ** 2 / (2 * sb ** 2)
              + ((c - c0) @ (c - c0)) / (2 * tau ** 2) + c0 ** 2 / (2 * sc0 ** 2))
        pg = np.r_[a / sa ** 2, (b - 1) / sb ** 2, (c - c0) / tau ** 2,
                   -(c - c0).sum() / tau ** 2 + c0 / sc0 ** 2]
        return nll + pv, g + pg

    return minimize(f, th0, jac=True, method="L-BFGS-B").x


# ── Walk-forward runner (strictly (season, week) < t) ───────────────────────────

def run_walkforward(eval_df: pd.DataFrame, history_df: pd.DataFrame | None = None):
    """Returns dict of {model_name: p_over Series aligned to eval_df.index} and coef log."""
    mk_map = {m: i for i, m in enumerate(MARKETS)}
    all_df = pd.concat([history_df, eval_df], ignore_index=True) if history_df is not None and len(history_df) else eval_df.copy()
    all_df["_t"] = all_df["season"] * 100 + all_df["week"]
    eval_t = eval_df["season"] * 100 + eval_df["week"]

    # Training pool: non-push settled rows with valid probs
    tr = all_df[all_df["over_hit"].notna() & (~all_df["push"].astype(bool))].copy()
    tr_xm = logit(tr["p_mkt_over"].values)
    tr_xd = logit(tr["p_over_raw"].values)
    tr_y = tr["over_hit"].astype(float).values
    tr_t = tr["_t"].values
    tr_mk = tr["market"].values
    tr_mi = tr["market"].map(mk_map).values

    names = ["B0_market", "B1_frozen_raw", "B2_frozen_hier",
             "C1_temp_shrink", "C2_tail_damp", "C3_tail_damp_a", "C4_rec_only", "C5_hinge_tail"]
    preds = {k: pd.Series(np.nan, index=eval_df.index, dtype=float) for k in names}
    preds["B0_market"] = eval_df["p_mkt_over"].astype(float).copy()
    preds["B1_frozen_raw"] = eval_df["p_over_raw"].astype(float).copy()

    coef_rows = []
    for t in sorted(eval_t.unique()):
        idx = eval_df.index[eval_t == t]
        sub = eval_df.loc[idx]
        xm_e = logit(sub["p_mkt_over"].values)
        xd_e = logit(sub["p_over_raw"].values)
        delta_e = xd_e - xm_e
        phi_e = TAU_CAP * np.tanh(delta_e / TAU_CAP)
        body_e = np.clip(delta_e, -TAU_CAP, TAU_CAP)
        tail_e = delta_e - body_e
        mk_e = sub["market"].values
        mi_e = sub["market"].map(mk_map).values

        m_all = tr_t < t
        n_tr = int(m_all.sum())

        # B2_frozen_hier
        if n_tr == 0:
            preds["B2_frozen_hier"].loc[idx] = sub["p_mkt_over"].values
        else:
            th = fit_hier_frozen(tr_mi[m_all], tr_xm[m_all], tr_xd[m_all], tr_y[m_all], len(MARKETS))
            M = len(MARKETS)
            z = th[:M][mi_e] + th[M] * xm_e + th[M + 1:2 * M + 1][mi_e] * xd_e
            preds["B2_frozen_hier"].loc[idx] = expit(z)

        # Per-market challengers
        p_c1 = np.empty(len(sub))
        p_c2 = np.empty(len(sub))
        p_c3 = np.empty(len(sub))
        p_c4 = np.empty(len(sub))
        p_c5 = np.empty(len(sub))

        for mname in MARKETS:
            emask = (mk_e == mname)
            if not np.any(emask):
                continue
            tmask = m_all & (tr_mk == mname)
            nm = int(tmask.sum())
            if nm == 0:
                p_c1[emask] = sub["p_mkt_over"].values[emask]
                p_c2[emask] = sub["p_mkt_over"].values[emask]
                p_c3[emask] = sub["p_mkt_over"].values[emask]
                p_c4[emask] = sub["p_mkt_over"].values[emask]
                p_c5[emask] = sub["p_mkt_over"].values[emask]
                continue
            c1 = fit_c1_temp(tr_xm[tmask], tr_xd[tmask], tr_y[tmask])
            c2 = fit_c2_tanh(tr_xm[tmask], tr_xd[tmask], tr_y[tmask])
            a3, c3 = fit_c3_tanh_bias(tr_xm[tmask], tr_xd[tmask], tr_y[tmask])
            cb5, ct5 = fit_c5_hinge(tr_xm[tmask], tr_xd[tmask], tr_y[tmask])

            p_c1[emask] = expit(xm_e[emask] + c1 * delta_e[emask])
            p_c2[emask] = expit(xm_e[emask] + c2 * phi_e[emask])
            p_c3[emask] = expit(a3 + xm_e[emask] + c3 * phi_e[emask])
            p_c4[emask] = p_c2[emask] if mname == "rec_yds" else sub["p_mkt_over"].values[emask]
            p_c5[emask] = expit(xm_e[emask] + cb5 * body_e[emask] + ct5 * tail_e[emask])

            coef_rows.append({
                "t": int(t), "market": mname, "n_train": nm,
                "c1": c1, "c2_tanh": c2, "a3": a3, "c3_tanh": c3,
                "c5_body": cb5, "c5_tail": ct5,
            })

        preds["C1_temp_shrink"].loc[idx] = p_c1
        preds["C2_tail_damp"].loc[idx] = p_c2
        preds["C3_tail_damp_a"].loc[idx] = p_c3
        preds["C4_rec_only"].loc[idx] = p_c4
        preds["C5_hinge_tail"].loc[idx] = p_c5

    return preds, pd.DataFrame(coef_rows)


# ── Load datasets ───────────────────────────────────────────────────────────────

def load_2025_real():
    r25 = pd.read_parquet(ROOT / "data/cache/preds/preds_cfe6d96714_6ddb05f9_f78fc34e_2025.parquet")
    df = r25[r25["line"].notna() & r25["actual"].notna() & (~r25["line_simulated"])].copy()
    df["push"] = (df["actual"] == df["line"])
    df = df[~df["push"]].copy()
    df["over_hit"] = (df["actual"] > df["line"]).astype(float)
    io = am_to_imp(df["over_price"])
    iu = am_to_imp(df["under_price"])
    df["p_mkt_over"] = np.where(df["over_price"].notna() & df["under_price"].notna(), io / (io + iu), 0.5)
    df["p_over_raw"] = df["p_over_model"].clip(1e-4, 1.0 - 1e-4)
    return df.reset_index(drop=True)


def load_2026_track():
    files = sorted(glob.glob(str(ROOT / "data/track/2026_wk*.parquet")))
    dfs = [pd.read_parquet(f) for f in files]
    tr = pd.concat(dfs, ignore_index=True)
    tr = tr[tr["week"] >= 5].copy()
    ins = tr[tr["in_scope"] & (tr["status"] == "settled")].copy()
    ins["p_over_raw"] = ins["p_over_D"].clip(1e-4, 1.0 - 1e-4)
    ins["push"] = ins["push"].astype(bool)
    ins["over_hit"] = ins["over_hit"].astype(float)
    return ins.reset_index(drop=True)


def eval_suite(df: pd.DataFrame, preds: dict[str, pd.Series], label: str, has_clv: bool = False):
    y = df["over_hit"].values
    gids = df["game_id"].values
    raw_ll_i = -(y * np.log(np.clip(preds["B1_frozen_raw"].values, 1e-6, 1-1e-6))
                 + (1 - y) * np.log(np.clip(1 - preds["B1_frozen_raw"].values, 1e-6, 1-1e-6)))
    hier_ll_i = -(y * np.log(np.clip(preds["B2_frozen_hier"].values, 1e-6, 1-1e-6))
                  + (1 - y) * np.log(np.clip(1 - preds["B2_frozen_hier"].values, 1e-6, 1-1e-6)))

    print(f"\n==================== {label} (n={len(df)}, games={df['game_id'].nunique()}) ====================")
    print(f"{'Model':16s} | {'LL':7s} | {'dLL vs Raw [95% CI]':27s} | {'dLL vs Hier [95% CI]':27s} | {'Brier':7s} | {'max_p':5s}")
    summary = {}
    for name, ps in preds.items():
        p = np.clip(ps.values, 1e-6, 1 - 1e-6)
        ll_i = -(y * np.log(p) + (1 - y) * np.log(1 - p))
        ll = float(np.mean(ll_i))
        br = brier(p, y)
        dr, dr_lo, dr_hi = game_cluster_ci(ll_i - raw_ll_i, gids)
        dh, dh_lo, dh_hi = game_cluster_ci(ll_i - hier_ll_i, gids)
        max_p = float(np.maximum(p, 1 - p).max())
        print(f"{name:16s} | {ll:.5f} | {dr:+.5f} [{dr_lo:+.5f},{dr_hi:+.5f}] | {dh:+.5f} [{dh_lo:+.5f},{dh_hi:+.5f}] | {br:.5f} | {max_p:.3f}")
        summary[name] = {
            "ll": ll, "brier": br,
            "dll_vs_raw": [dr, dr_lo, dr_hi],
            "dll_vs_hier": [dh, dh_lo, dh_hi],
            "max_p_side": max_p,
        }

    # By market LL
    print(f"\n--- {label}: LogLoss by market ---")
    for mk in MARKETS:
        m = (df["market"].values == mk)
        line = f"  {mk:9s} (n={m.sum():4d}): "
        parts = [f"{k[:6]}={logloss(preds[k].values[m], y[m]):.5f}" for k in preds]
        print(line + " | ".join(parts))

    # Flat-unit ROI & CLV at multiple EV / prob thresholds
    print(f"\n--- {label}: Flat-unit ROI & z-CLV (side = argmax EV; 1u risk per bet) ---")
    dec_o = am_to_dec(df["over_price"].values)
    dec_u = am_to_dec(df["under_price"].values)
    for name in ["B1_frozen_raw", "B2_frozen_hier", "C1_temp_shrink", "C2_tail_damp", "C3_tail_damp_a", "C4_rec_only", "C5_hinge_tail"]:
        p = preds[name].values
        ev_o = p * dec_o - 1.0
        ev_u = (1.0 - p) * dec_u - 1.0
        pick_o = ev_o >= ev_u
        ev_best = np.where(pick_o, ev_o, ev_u)
        hit = np.where(pick_o, y, 1.0 - y)
        dec = np.where(pick_o, dec_o, dec_u)
        profit = np.where(hit == 1.0, dec - 1.0, -1.0)
        # Signed z-CLV aligned to THIS model's picked side (if available)
        if has_clv:
            # q_side_close is close prob of frozen model_side; reconstruct q_over_close
            q_over_c = np.where(df["model_side"].values == "over", df["q_side_close"].values, 1.0 - df["q_side_close"].values)
            p_mkt_o = df["p_mkt_over"].values
            z_over = q_over_c - p_mkt_o
            z_pick = np.where(pick_o, z_over, -z_over)

        # Report: (a) ALL leans (top-side, i.e. p != p_mkt), (b) EV > 0, (c) Top-20% by |p - p_mkt|
        lean = np.abs(p - df["p_mkt_over"].values)
        q80 = np.quantile(lean[lean > 1e-9], 0.80) if np.any(lean > 1e-9) else 1.0
        masks = [
            ("all_lean", lean > 1e-9),
            ("EV>0", ev_best > 0.0),
            ("top20%", lean >= q80),
        ]
        row_str = f"  {name:15s}:"
        for mlab, mm in masks:
            n = int(mm.sum())
            if n == 0:
                row_str += f" | {mlab}: n=0"
                continue
            w = int(hit[mm].sum())
            roi = float(profit[mm].mean())
            u_net = float(profit[mm].sum())
            clv_s = f" zCLV={np.nanmean(z_pick[mm]):+.4f}" if has_clv else ""
            row_str += f" | {mlab}: {w}-{n-w} ({w/n:.1%}) {u_net:+.2f}u ({roi:+.1%}){clv_s}"
        print(row_str)

    return summary


def leakage_test(df25: pd.DataFrame, df26: pd.DataFrame):
    """Strict zero-leakage test: flip future weeks' actuals & lines; verify week t predictions are 0.0 diff."""
    preds_orig, _ = run_walkforward(df26, df25)
    max_diffs = {}
    for target_wk in [5, 8, 11]:
        df26_pert = df26.copy()
        fut = df26_pert["week"] >= target_wk
        df26_pert.loc[fut, "over_hit"] = 1.0 - df26_pert.loc[fut, "over_hit"]
        # Also perturb strictly > target_wk raw probs
        fut_strict = df26_pert["week"] > target_wk
        df26_pert.loc[fut_strict, "p_over_raw"] = 1.0 - df26_pert.loc[fut_strict, "p_over_raw"]
        preds_pert, _ = run_walkforward(df26_pert, df25)
        wk_mask = (df26["week"] == target_wk)
        for k in preds_orig:
            d = float(np.max(np.abs(preds_orig[k].loc[wk_mask] - preds_pert[k].loc[wk_mask])))
            max_diffs[k] = max(max_diffs.get(k, 0.0), d)
    print("\n=== STRICT ZERO-LEAKAGE TEST (perturb week >= t outcomes & week > t features) ===")
    for k, d in max_diffs.items():
        print(f"  {k:16s}: max_abs_diff = {d:.12f}")
    assert all(d == 0.0 for d in max_diffs.values()), f"LEAKAGE DETECTED: {max_diffs}"
    print("  PASS: 0.0 diff across all models and tested weeks.")
    return max_diffs


def main():
    df25 = load_2025_real()
    df26 = load_2026_track()

    # 1. Walk-forward on 2025 (no prior history; week 2 -> 18)
    preds25, coefs25 = run_walkforward(df25, history_df=None)
    s25 = eval_suite(df25, preds25, "2025 REAL ESPN BET OOS WALK-FORWARD", has_clv=False)

    # 2. Walk-forward on 2026 wk5-11 (history = 2025 real ESPN BET + strictly earlier 2026 weeks)
    preds26, coefs26 = run_walkforward(df26, history_df=df25)
    s26 = eval_suite(df26, preds26, "2026 WK5-11 IN-SCOPE OOS WALK-FORWARD", has_clv=True)

    # Verify our replica of B2_frozen_hier matches the track's stored p_over closely
    diff_hier = float(np.max(np.abs(preds26["B2_frozen_hier"].values - df26["p_over"].values)))
    print(f"\nCheck B2_frozen_hier vs track p_over max_abs_diff: {diff_hier:.6f} (small diff expected from wk4 12-row history)")

    # Print final week-11 learned coefficients
    print("\n=== Learned coefficients entering 2026 Week 11 ===")
    print(coefs26[coefs26["t"] == 202611].to_string(index=False))

    # 3. Calibration table on 2026 wk5-11 by raw p_side bin: compare Raw vs Hier vs C2_tail_damp vs C3_tail_damp_a vs C5_hinge
    print("\n=== 2026 WK5-11 Calibration by RAW p_side bin (showing upper-tail 65%+ fix) ===")
    y = df26["over_hit"].values
    p_raw = df26["p_over_raw"].values
    side_over = p_raw >= 0.5
    p_side_raw = np.where(side_over, p_raw, 1.0 - p_raw)
    hit_side = np.where(side_over, y, 1.0 - y)
    bins = [0.50, 0.55, 0.60, 0.65, 0.70, 1.01]
    labels = ["50-55%", "55-60%", "60-65%", "65-70%", "70%+"]
    bcol = pd.cut(p_side_raw, bins=bins, labels=labels, right=False)
    print(f"{'Raw Bin':8s} | {'n':4s} | {'Actual':6s} | {'Raw':6s} | {'Hier':6s} | {'C1':6s} | {'C2_tanh':7s} | {'C3_bias':7s} | {'C5_hng':6s}")
    for lab in labels:
        m = (bcol == lab)
        if not np.any(m):
            continue
        def ps_m(k):
            pk = preds26[k].values
            return float(np.mean(np.where(side_over[m], pk[m], 1.0 - pk[m])))
        print(f"{lab:8s} | {int(m.sum()):4d} | {hit_side[m].mean():.4f} | {ps_m('B1_frozen_raw'):.4f} | "
              f"{ps_m('B2_frozen_hier'):.4f} | {ps_m('C1_temp_shrink'):.4f} | {ps_m('C2_tail_damp'):.4f} | "
              f"{ps_m('C3_tail_damp_a'):.4f} | {ps_m('C5_hinge_tail'):.4f}")

    # 4. Strict zero-leakage test
    leak = leakage_test(df25, df26)

    # Forward-only post-Nov-26 slice (week >= 12) when available
    fwd_mask = df26["week"] >= 12
    s_fwd = None
    if fwd_mask.any():
        df_fwd = df26[fwd_mask].reset_index(drop=True)
        preds_fwd = {k: v[fwd_mask].reset_index(drop=True) for k, v in preds26.items()}
        s_fwd = eval_suite(df_fwd, preds_fwd, "2026 WK12+ FORWARD SHADOW OOS", has_clv=True)

    # Save JSON summary & predictions for Tester1 cross-check
    out_json = {"2025_oos": s25, "2026_oos": s26, "2026_fwd_wk12plus": s_fwd, "leakage_max_diff": leak}
    (OUT_DIR / "walkforward_results.json").write_text(json.dumps(out_json, indent=2))
    coefs26.to_csv(OUT_DIR / "coefs_2026_wf.csv", index=False)
    out26 = df26[["season", "week", "game_id", "player_id", "player_name", "market", "line_D",
                  "over_price", "under_price", "p_over_raw", "p_mkt_over", "p_over", "over_hit", "z_clv"]].copy()
    for k, s in preds26.items():
        out26[f"p_{k}"] = s.values
    out26.to_parquet(OUT_DIR / "preds_2026_wf.parquet", index=False)
    print(f"\nSaved artifacts to {OUT_DIR}")


if __name__ == "__main__":
    main()

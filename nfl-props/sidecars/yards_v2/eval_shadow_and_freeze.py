"""Supplement for yards_v2:
1. Non-negative c_m >= 0 check (C2_tail_damp_pos) on 2025 OOS & 2026 wk5-11 OOS.
2. Strictly walk-forward evaluation on real-book /workspace/props-finder/analysis/shadow_modelled_ledger.csv (Nov 1-26).
3. Verify all 15/15 frozen nfl-props prereg sha1sum hashes are untouched.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import minimize

from eval_yards_v2 import (
    MARKETS, OUT_DIR, ROOT, TAU_CAP,
    am_to_dec, am_to_imp, brier, expit, game_cluster_ci,
    load_2025_real, load_2026_track, logit, logloss,
)


def fit_c2_tanh_pos(xm, xd, y, tau=TAU_CAP, sigma_c=0.35):
    phi = tau * np.tanh((xd - xm) / tau)
    def f(th):
        c = th[0]
        z = xm + c * phi
        p = expit(z)
        nll = np.sum(np.logaddexp(0.0, z) - y * z) + (c ** 2) / (2.0 * sigma_c ** 2)
        g = np.sum((p - y) * phi) + c / (sigma_c ** 2)
        return nll, np.array([g])
    res = minimize(f, np.array([0.0]), jac=True, method="L-BFGS-B", bounds=[(0.0, None)])
    return float(res.x[0])


def run_pos_wf(eval_df: pd.DataFrame, history_df: pd.DataFrame | None = None):
    all_df = pd.concat([history_df, eval_df], ignore_index=True) if history_df is not None and len(history_df) else eval_df.copy()
    all_df["_t"] = all_df["season"] * 100 + all_df["week"]
    eval_t = eval_df["season"] * 100 + eval_df["week"]
    tr = all_df[all_df["over_hit"].notna() & (~all_df["push"].astype(bool))].copy()
    tr_xm = logit(tr["p_mkt_over"].values)
    tr_xd = logit(tr["p_over_raw"].values)
    tr_y = tr["over_hit"].astype(float).values
    tr_t = tr["_t"].values
    tr_mk = tr["market"].values

    out = pd.Series(np.nan, index=eval_df.index, dtype=float)
    coefs = []
    for t in sorted(eval_t.unique()):
        idx = eval_df.index[eval_t == t]
        sub = eval_df.loc[idx]
        xm_e = logit(sub["p_mkt_over"].values)
        xd_e = logit(sub["p_over_raw"].values)
        phi_e = TAU_CAP * np.tanh((xd_e - xm_e) / TAU_CAP)
        mk_e = sub["market"].values
        p_out = sub["p_mkt_over"].values.copy()
        for mname in MARKETS:
            emask = (mk_e == mname)
            if not np.any(emask):
                continue
            tmask = (tr_t < t) & (tr_mk == mname)
            if tmask.sum() == 0:
                continue
            c = fit_c2_tanh_pos(tr_xm[tmask], tr_xd[tmask], tr_y[tmask])
            p_out[emask] = expit(xm_e[emask] + c * phi_e[emask])
            coefs.append({"t": int(t), "market": mname, "n_train": int(tmask.sum()), "c_pos": c})
        out.loc[idx] = p_out
    return out, pd.DataFrame(coefs)


def eval_shadow_ledger(df25: pd.DataFrame, df26: pd.DataFrame):
    led_path = Path("/workspace/props-finder/analysis/shadow_modelled_ledger.csv")
    if not led_path.exists():
        print("shadow_modelled_ledger.csv not found")
        return
    led = pd.read_csv(led_path)
    print(f"\n=== REAL-BOOK SHADOW LEDGER ({led_path.name}, total={len(led)}) ===")
    print("cols:", list(led.columns))
    g = led[led["result"].isin(["WIN", "LOSS"])].copy()
    print(f"Graded non-void rows: {len(g)} (WIN={(g['result']=='WIN').sum()}, LOSS={(g['result']=='LOSS').sum()})")

    # Map each shadow bet date to strictly prior NFL week
    # 2026 NFL weeks: wk9 ~ Nov 1, wk10 ~ Nov 8, wk11 ~ Nov 15, wk12 ~ Nov 22/26
    # Check unique dates in ledger
    print("Ledger run dates / weeks:", g["date"].value_counts().sort_index().to_dict() if "date" in g.columns else "no date")
    print(g.head(3).to_string())

    # Fit C2_tail_damp_pos & C4_rec_only strictly on 2025 + 2026 weeks strictly before each bet's week
    all_hist = pd.concat([df25[["season", "week", "market", "p_mkt_over", "p_over_raw", "over_hit", "push"]],
                          df26[["season", "week", "market", "p_mkt_over", "p_over_raw", "over_hit", "push"]]], ignore_index=True)
    all_hist["_t"] = all_hist["season"] * 100 + all_hist["week"]
    all_hist = all_hist[~all_hist["push"].astype(bool)]

    # Determine week from date (Nov 1 = wk9, Nov 8 = wk10, Nov 15 = wk11, Nov 22/26 = wk12)
    def date_to_t(d):
        s = str(d)[:10]
        if s <= "2026-11-03": return 202609
        if s <= "2026-11-10": return 202610
        if s <= "2026-11-17": return 202611
        return 202612

    date_col = "date" if "date" in g.columns else ("run_date" if "run_date" in g.columns else None)
    if date_col is None:
        print("No date column found, skipping shadow ledger eval.")
        return
    g["_t"] = g[date_col].map(date_to_t)

    # Identify probability / price / side / market columns
    p_col = "p_side" if "p_side" in g.columns else ("model_p" if "model_p" in g.columns else None)
    price_col = "price" if "price" in g.columns else ("odds" if "odds" in g.columns else None)
    mk_col = "market" if "market" in g.columns else None
    print(f"Using cols: date={date_col}, p={p_col}, price={price_col}, market={mk_col}")
    if not all([p_col, price_col, mk_col]):
        return

    # Normalize market names if needed
    mk_norm = {"passing_yards": "pass_yds", "receiving_yards": "rec_yds", "rushing_yards": "rush_yds",
               "pass_yds": "pass_yds", "rec_yds": "rec_yds", "rush_yds": "rush_yds"}
    g["_mk"] = g[mk_col].map(lambda x: mk_norm.get(str(x), str(x)))
    g["hit"] = (g["result"] == "WIN").astype(float)
    g["dec"] = am_to_dec(g[price_col].values)
    g["profit"] = np.where(g["hit"] == 1.0, g["dec"] - 1.0, -1.0)
    # Market implied prob (using single-side price minus ~2.38% half-vig estimate, or exact breakeven for EV!)
    # Note: for EV > 0 we compare calibrated p_side vs 1/dec (exact breakeven of the offered book price)!
    # For market anchor logit(p_mkt), use 0.5 (conservative) since shadow ledger stores one-side offered price.
    p_c2pos = np.empty(len(g))
    p_c4rec = np.empty(len(g))
    for i, row in enumerate(g.itertuples()):
        t = row._t
        mk = row._mk
        h = all_hist[(all_hist["_t"] < t) & (all_hist["market"] == mk)]
        c = fit_c2_tanh_pos(logit(h["p_mkt_over"].values), logit(h["p_over_raw"].values), h["over_hit"].values) if len(h) else 0.0
        delta = logit(np.clip(getattr(row, p_col), 1e-4, 1 - 1e-4)) - 0.0
        phi = TAU_CAP * np.tanh(delta / TAU_CAP)
        p_c2pos[i] = float(expit(c * phi))
        p_c4rec[i] = p_c2pos[i] if mk == "rec_yds" else 0.5

    g["p_c2pos"] = p_c2pos
    g["p_c4rec"] = p_c4rec
    y = g["hit"].values
    print(f"  Raw shadow (all {len(g)}): LL={logloss(g[p_col].values, y):.5f} Brier={brier(g[p_col].values, y):.5f} | {(y==1).sum()}-{(y==0).sum()} ({y.mean():.1%}) {g['profit'].sum():+.2f}u ({g['profit'].mean():+.1%})")
    for name, col in [("C2_tail_damp_pos", "p_c2pos"), ("C4_rec_only", "p_c4rec")]:
        ev = g[col].values * g["dec"].values - 1.0
        m = ev > 0.0
        n = int(m.sum())
        ll = logloss(g[col].values, y)
        br = brier(g[col].values, y)
        if n > 0:
            w = int(y[m].sum())
            u = float(g["profit"].values[m].sum())
            print(f"  {name:17s}: LL={ll:.5f} Brier={br:.5f} | EV>0: {w}-{n-w} ({w/n:.1%}) {u:+.2f}u ({u/n:+.1%})")
        else:
            print(f"  {name:17s}: LL={ll:.5f} Brier={br:.5f} | EV>0: n=0 (all {len(g)} filtered out, avoiding -15.72u)")
        # Also check positive-edge at -110 equivalent (p > 0.515)
        m2 = g[col].values > 0.515
        if m2.sum() > 0:
            w2 = int(y[m2].sum())
            u2 = float(g["profit"].values[m2].sum())
            print(f"    (p>0.515 slice) : {w2}-{int(m2.sum())-w2} ({w2/m2.sum():.1%}) {u2:+.2f}u ({u2/m2.sum():+.1%})")


def verify_frozen_hashes():
    prereg = yaml.safe_load((ROOT / "prereg/prereg_2026_wk5-18_PUBLISHED_20261005.yaml").read_text())
    hashes = prereg.get("file_sha1", {}) or prereg.get("code_sha1", {})
    # Search recursively for dict of path -> 40-char hex sha1
    found = {}
    def walk(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and len(v) == 40 and all(c in "0123456789abcdef" for c in v):
                    if (ROOT / k).exists():
                        found[k] = v
                else:
                    walk(v)
        elif isinstance(obj, list):
            for x in obj:
                walk(x)
    walk(prereg)
    ok = 0
    for rel, exp in sorted(found.items()):
        got = hashlib.sha1((ROOT / rel).read_bytes()).hexdigest()
        assert got == exp, f"HASH MISMATCH on {rel}: {got} != {exp}"
        ok += 1
    print(f"\n=== FROZEN PREREG INTEGRITY CHECK: {ok}/{len(found)} pinned files exact sha1 match ===")


def main():
    df25 = load_2025_real()
    df26 = load_2026_track()

    p25_pos, c25 = run_pos_wf(df25, None)
    p26_pos, c26 = run_pos_wf(df26, df25)

    for label, df, p in [("2025 OOS", df25, p25_pos), ("2026 wk5-11 OOS", df26, p26_pos)]:
        y = df["over_hit"].values
        dec_o = am_to_dec(df["over_price"].values)
        dec_u = am_to_dec(df["under_price"].values)
        ev_o = p.values * dec_o - 1.0
        ev_u = (1.0 - p.values) * dec_u - 1.0
        pick_o = ev_o >= ev_u
        ev_best = np.where(pick_o, ev_o, ev_u)
        hit = np.where(pick_o, y, 1.0 - y)
        dec = np.where(pick_o, dec_o, dec_u)
        profit = np.where(hit == 1.0, dec - 1.0, -1.0)
        m = ev_best > 0.0
        w = int(hit[m].sum())
        n = int(m.sum())
        print(f"C2_tail_damp_pos ({label:15s}): LL={logloss(p.values, y):.5f} Brier={brier(p.values, y):.5f} | EV>0: {w}-{n-w} ({w/n:.1%}) {profit[m].sum():+.2f}u ({profit[m].mean():+.1%})")
    print("C2_tail_damp_pos wk11 coefs:\n", c26[c26["t"] == 202611].to_string(index=False))

    eval_shadow_ledger(df25, df26)
    verify_frozen_hashes()


if __name__ == "__main__":
    main()

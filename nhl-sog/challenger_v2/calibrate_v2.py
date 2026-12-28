#!/usr/bin/env python3
"""NHL SOG v2 Calibration/Shrinkage Sidecar (paper-only, read-only on champion)."""
import argparse, glob, json, os
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = os.path.dirname(os.path.abspath(__file__))
NHL_ROOT = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, "frozen_config.json")))


def load_ok(graded_dir):
    files = sorted(glob.glob(os.path.join(graded_dir, "2026*.csv")))
    dfs = []
    for f in files:
        d = pd.read_csv(f)
        d["_date"] = os.path.basename(f).replace(".csv", "")
        dfs.append(d)
    raw = pd.concat(dfs, ignore_index=True)
    ok = raw[raw["status"] == "OK"].copy()
    ok = ok.sort_values(["_date", "gameId", "nhl_id"]).reset_index(drop=True)
    ok["y"] = (ok["actual"] > ok["line"]).astype(float)
    return ok


def fit_shrink_wc(tr_lnv, tr_diff, tr_y, l2=0.002):
    def loss(th):
        p = np.clip(expit(tr_lnv + th[0] * tr_diff + th[1]), 1e-7, 1 - 1e-7)
        return -(tr_y * np.log(p) + (1 - tr_y) * np.log(1 - p)).mean() + l2 * (th[0] ** 2 + th[1] ** 2)
    res = minimize(loss, [0.3, 0.0], bounds=[tuple(CFG["bounds_w"]), tuple(CFG["bounds_c"])])
    return float(res.x[0]), float(res.x[1])


def fit_shrink_w0(tr_lnv, tr_diff, tr_y, l2=0.002):
    def loss(th):
        p = np.clip(expit(tr_lnv + th[0] * tr_diff), 1e-7, 1 - 1e-7)
        return -(tr_y * np.log(p) + (1 - tr_y) * np.log(1 - p)).mean() + l2 * (th[0] ** 2)
    res = minimize(loss, [0.3], bounds=[tuple(CFG["bounds_w"])])
    return float(res.x[0])


def walk_forward(ok):
    l_m = logit(np.clip(ok["p_model_over"].values, 1e-5, 1 - 1e-5))
    l_nv = logit(np.clip(ok["nv_over"].values, 1e-5, 1 - 1e-5))
    p_wc = np.full(len(ok), np.nan)
    p_w0 = np.full(len(ok), np.nan)
    params = []
    for d in sorted(ok["_date"].unique()):
        tr = ok["_date"] < d
        te = ok["_date"] == d
        if tr.sum() < CFG["min_warmup_ok_rows"]:
            continue
        w, c = fit_shrink_wc(l_nv[tr], l_m[tr] - l_nv[tr], ok.loc[tr, "y"].values, CFG["l2_reg"])
        w0 = fit_shrink_w0(l_nv[tr], l_m[tr] - l_nv[tr], ok.loc[tr, "y"].values, CFG["l2_reg"])
        p_wc[te] = expit(l_nv[te] + w * (l_m[te] - l_nv[te]) + c)
        p_w0[te] = expit(l_nv[te] + w0 * (l_m[te] - l_nv[te]))
        params.append({"date": d, "n_tr": int(tr.sum()), "w": w, "c": c, "w_only": w0})
    p_35 = expit(l_nv + 0.35 * (l_m - l_nv))
    p_50 = expit(l_nv + 0.50 * (l_m - l_nv))
    return p_wc, p_w0, p_35, p_50, pd.DataFrame(params)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graded-dir", default=os.path.join(NHL_ROOT, "graded"))
    args = ap.parse_args()
    ok = load_ok(args.graded_dir)
    p_wc, p_w0, p_35, p_50, params = walk_forward(ok)
    oos = np.isfinite(p_wc)
    sub = ok[oos].reset_index(drop=True)
    y = sub["y"].values
    def ll(p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()
    def br(p):
        return ((p - y) ** 2).mean()
    print(f"OK total={len(ok)}, OOS={len(sub)} ({sub['_date'].min()}..{sub['_date'].max()})")
    for name, p in [
        ("champ_c3ab760178", sub["p_model_over"].values),
        ("dk_nv", sub["nv_over"].values),
        ("wf_shrink_w_only", p_w0[oos]),
        ("wf_shrink_w_c", p_wc[oos]),
        ("fixed_shrink_35", p_35[oos]),
        ("fixed_shrink_50", p_50[oos]),
    ]:
        print(f"  {name:<18} LL={ll(p):.4f} Brier={br(p):.4f}")
    last = params.iloc[-1]
    print(f"Latest fit ({last['date']}, n_tr={int(last['n_tr'])}): w={last['w']:.3f}, c={last['c']:+.3f} | w_only={last['w_only']:.3f}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Forward-only daily OOS log for the NHL SOG v2 shrink challenger (paper only).

Reads official /workspace/nhl-sog/graded/ (read-only) and calibrate_v2.py (import only).
Does not modify calibrate_v2.py, frozen_config.json, or FROZEN.sha1.

For each date >= 20261127 present as OK rows in graded/ with walk-forward predictions
(min_warmup already satisfied), appends daily LogLoss, Brier, and in-band (DK price >= -150,
plus money allowed) W-L & flat 1u ROI at (a) true book EV >= 5% and (b) no-vig edge >= 5%,
for wf_shrink_w_only and wf_shrink_w_c.

Usage: python3 forward_daily.py [--graded-dir DIR]
Idempotent: replaces the row for a date if that date is rerun; leaves earlier rows alone.
"""
import argparse, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import calibrate_v2 as v2

LOG = os.path.join(HERE, "forward_log.csv")
FORWARD_FROM = "20261127"


def dec(a):
    a = float(a)
    return 1 + a / 100.0 if a > 0 else 1 + 100.0 / -a


def ll_br(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    ll = float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
    br = float(((p - y) ** 2).mean())
    return ll, br


def band_record(p, df, kind):
    """kind: 'nv_edge' ( |p-nv| >= 0.05 ) or 'book_ev' ( p_side * dec(price) - 1 >= 0.05 )."""
    y = df["y"].values
    nv = df["nv_over"].values
    over_px, under_px = df["over"].values, df["under"].values
    edge_o = p - nv
    side_over = edge_o >= 0
    price = np.where(side_over, over_px, under_px)
    hit = np.where(side_over, y == 1, y == 0).astype(float)
    u = np.where(hit == 1, np.where(price < 0, 100.0 / np.abs(price), price / 100.0), -1.0)
    in_band = (price >= -150) & np.isfinite(price)
    if kind == "nv_edge":
        sel = in_band & (np.abs(edge_o) >= 0.05)
    else:
        p_side = np.where(side_over, p, 1 - p)
        ev = p_side * np.array([dec(x) if np.isfinite(x) else np.nan for x in price]) - 1
        sel = in_band & (ev >= 0.05)
    n = int(sel.sum())
    if n == 0:
        return 0, 0, 0, 0.0, ""
    w = int(hit[sel].sum())
    l = n - w
    units = float(u[sel].sum())
    return n, w, l, round(units, 2), round(units / n, 4)


def metrics_row(date, n_ok, n_tr, w, c, w_only, p_w0, p_wc, sub):
    y = sub["y"].values
    row = {"date": date, "n_ok": int(n_ok), "n_tr": int(n_tr), "w": round(float(w), 6) if np.isfinite(w) else "",
           "c": round(float(c), 6) if np.isfinite(c) else "", "w_only": round(float(w_only), 6) if np.isfinite(w_only) else ""}
    for name, p in (("w_only", p_w0), ("w_c", p_wc)):
        ll, br = ll_br(p, y)
        row[f"{name}_ll"] = round(ll, 6)
        row[f"{name}_brier"] = round(br, 6)
        for kind, key in (("book_ev", "ev5"), ("nv_edge", "nv5")):
            n, W, L, units, roi = band_record(p, sub, kind)
            row[f"{name}_{key}_n"] = n
            row[f"{name}_{key}_W"] = W
            row[f"{name}_{key}_L"] = L
            row[f"{name}_{key}_units"] = units
            row[f"{name}_{key}_roi"] = roi
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graded-dir", default=os.path.join(v2.NHL_ROOT, "graded"))
    args = ap.parse_args()
    ok = v2.load_ok(args.graded_dir)
    p_wc, p_w0, p_35, p_50, params = v2.walk_forward(ok)
    oos = np.isfinite(p_wc)
    sub = ok[oos].copy()
    # Overall print, same shape as calibrate_v2.main (for the nightly log).
    if len(sub):
        y_all = sub["y"].values

        def _ll(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return -(y_all * np.log(p) + (1 - y_all) * np.log(1 - p)).mean()

        def _br(p):
            return ((p - y_all) ** 2).mean()

        print(f"OK total={len(ok)}, OOS={len(sub)} ({sub['_date'].min()}..{sub['_date'].max()})")
        for name, p in [
            ("champ_c3ab760178", sub["p_model_over"].values),
            ("dk_nv", sub["nv_over"].values),
            ("wf_shrink_w_only", p_w0[oos]),
            ("wf_shrink_w_c", p_wc[oos]),
            ("fixed_shrink_35", p_35[oos]),
            ("fixed_shrink_50", p_50[oos]),
        ]:
            print(f"  {name:<18} LL={_ll(p):.4f} Brier={_br(p):.4f}")
        if len(params):
            last = params.iloc[-1]
            print(f"Latest fit ({last['date']}, n_tr={int(last['n_tr'])}): w={last['w']:.3f}, c={last['c']:+.3f} | w_only={last['w_only']:.3f}")
    else:
        print(f"OK total={len(ok)}, OOS=0 (warmup not met)")

    param_by = {r["date"]: r for r in params.to_dict("records")} if len(params) else {}
    new_rows = []
    dates = sorted(ok.loc[oos, "_date"].unique())
    for d in dates:
        if str(d) < FORWARD_FROM:
            continue
        te = (ok["_date"] == d) & oos
        if not te.any():
            continue
        sub_d = ok[te].copy()
        pr = param_by.get(d, {})
        new_rows.append(metrics_row(
            d, len(sub_d), pr.get("n_tr", ""),
            pr.get("w", np.nan), pr.get("c", np.nan), pr.get("w_only", np.nan),
            p_w0[te], p_wc[te], sub_d,
        ))

    cols = [
        "date", "n_ok", "n_tr", "w", "c", "w_only",
        "w_only_ll", "w_only_brier",
        "w_only_ev5_n", "w_only_ev5_W", "w_only_ev5_L", "w_only_ev5_units", "w_only_ev5_roi",
        "w_only_nv5_n", "w_only_nv5_W", "w_only_nv5_L", "w_only_nv5_units", "w_only_nv5_roi",
        "w_c_ll", "w_c_brier",
        "w_c_ev5_n", "w_c_ev5_W", "w_c_ev5_L", "w_c_ev5_units", "w_c_ev5_roi",
        "w_c_nv5_n", "w_c_nv5_W", "w_c_nv5_L", "w_c_nv5_units", "w_c_nv5_roi",
    ]
    incoming = pd.DataFrame(new_rows, columns=cols)
    if os.path.exists(LOG):
        old = pd.read_csv(LOG, dtype={"date": str})
        if len(incoming):
            old = old[~old["date"].astype(str).isin(set(incoming["date"].astype(str)))]
            out = pd.concat([old, incoming], ignore_index=True)
        else:
            out = old
    else:
        out = incoming
    if len(out):
        out = out.sort_values("date").reset_index(drop=True)
    out.to_csv(LOG, index=False)
    if len(incoming):
        print(f"forward_log appended {len(incoming)} day(s): {', '.join(incoming['date'].astype(str))}")
        print(incoming.to_string(index=False))
    else:
        print(f"forward_log: no new dates >= {FORWARD_FROM} in official graded/")
    # Cumulative forward in-band counts (for the 100-side bar), all days in the log.
    if len(out):
        for name, ncol in (
            ("wf_shrink_w_only ev>=5%", "w_only_ev5_n"),
            ("wf_shrink_w_only nv-edge>=5%", "w_only_nv5_n"),
            ("wf_shrink_w_c ev>=5%", "w_c_ev5_n"),
            ("wf_shrink_w_c nv-edge>=5%", "w_c_nv5_n"),
        ):
            n = int(out[ncol].fillna(0).sum()) if ncol in out.columns else 0
            w = int(out[ncol.replace("_n", "_W")].fillna(0).sum()) if ncol.replace("_n", "_W") in out.columns else 0
            l = int(out[ncol.replace("_n", "_L")].fillna(0).sum()) if ncol.replace("_n", "_L") in out.columns else 0
            u = float(out[ncol.replace("_n", "_units")].fillna(0).sum()) if ncol.replace("_n", "_units") in out.columns else 0.0
            print(f"  cum {name}: n={n} {w}-{l} {u:+.2f}u")


if __name__ == "__main__":
    main()

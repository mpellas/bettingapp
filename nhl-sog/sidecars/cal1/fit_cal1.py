"""Fit and walk-forward backtest the paper-only c3ab760178+cal1 recalibration sidecar.

Model (4 parameters, strictly on top of frozen champion mu):
  mu_cal = exp(a0 + a1 * log(mu))
  k_cal  = exp(b0 + b1 * log(mu_cal))
  p_over = 1 - NB_cdf(floor(line); mu_cal, k_cal)

Zero leakage: walk-forward fits ONLY on slates strictly before each test slate.
Never modifies live picks, official card, or frozen files.
Usage: python3 sidecars/cal1/fit_cal1.py
"""
import datetime as dt, glob, json, os, sys
import numpy as np, pandas as pd
from scipy import optimize, stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
os.chdir(ROOT)

EPS = 1e-6


def nb_p_over(mu, line, params):
    a0, a1, b0, b1 = params
    log_mu = np.log(np.clip(mu, 0.05, 20.0))
    mu_cal = np.exp(np.clip(a0 + a1 * log_mu, -3.0, 3.0))
    k_cal = np.exp(np.clip(b0 + b1 * np.log(mu_cal), -2.0, 6.0))
    p = 1.0 - stats.nbinom.cdf(np.floor(line), k_cal, k_cal / (k_cal + mu_cal))
    return np.clip(p, EPS, 1.0 - EPS), mu_cal, k_cal


def log_loss(y, p):
    p = np.clip(p, EPS, 1.0 - EPS)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier(y, p):
    return float(np.mean((y - p) ** 2))


def fit_params(mu, line, y, k_base, reg=1e-3):
    x0 = np.array([0.0, 1.0, np.log(k_base), 0.0], dtype=float)
    def obj(params):
        p, _, _ = nb_p_over(mu, line, params)
        ll = -np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
        pen = reg * float(np.sum((params - x0) ** 2))
        return ll + pen
    res = optimize.minimize(obj, x0, method="BFGS")
    return res.x


def load_graded():
    dfs = []
    for f in sorted(glob.glob("graded/2026[01][0-9][0-9][0-9].csv")):
        d = os.path.basename(f)[:8]
        if d in ("20261012", "20261013"):
            continue
        df = pd.read_csv(f)
        df["slate"] = d
        df["rebuilt"] = False
        dfs.append(df)
    for f in sorted(glob.glob("graded/rebuilt/2026*_rebuilt.csv")):
        d = os.path.basename(f)[:8]
        df = pd.read_csv(f)
        df["slate"] = d
        df["rebuilt"] = True
        dfs.append(df)
    G = pd.concat(dfs, ignore_index=True)
    G = G[(G.status == "OK") & G.actual.notna() & G.mu.notna() & G.nv_over.notna() & G.p_model_over.notna()].copy()
    G["y"] = (G.actual > G.line).astype(float)
    G = G.sort_values(["slate", "gameId", "nhl_id", "line"]).drop_duplicates(["slate", "gameId", "nhl_id", "line"]).reset_index(drop=True)
    return G


def main():
    h = open("models/CURRENT").read().strip()
    k_base = float(json.load(open(f"models/model_{h}.json"))["k"])
    G = load_graded()
    slates = sorted(G.slate.unique())

    # Strictly time-ordered expanding-window walk-forward (refit every slate once >= 1500 prior rows exist)
    oos_rows = []
    for s in slates:
        tr = G[G.slate < s]
        te = G[G.slate == s]
        if len(tr) < 1500 or len(te) == 0:
            continue
        params = fit_params(tr.mu.values, tr.line.values, tr.y.values, k_base)
        p_cal, mu_cal, k_cal = nb_p_over(te.mu.values, te.line.values, params)
        t = te[["slate", "gameId", "nhl_id", "line", "mu", "p_model_over", "nv_over", "actual", "y", "rebuilt"]].copy()
        t["p_cal1_over"] = p_cal
        t["mu_cal1"] = mu_cal
        t["k_cal1"] = k_cal
        oos_rows.append(t)

    OOS = pd.concat(oos_rows, ignore_index=True)
    # Fit final production-paper parameters on all available graded rows through today
    final_params = fit_params(G.mu.values, G.line.values, G.y.values, k_base)
    params_doc = {
        "model_version": f"{h}+cal1",
        "base_model_hash": h,
        "base_k": k_base,
        "fitted_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "n_fit_rows": int(len(G)),
        "fit_date_range": [str(G.slate.min()), str(G.slate.max())],
        "includes_rebuilt_oct_nov": True,
        "a0": float(final_params[0]),
        "a1": float(final_params[1]),
        "b0": float(final_params[2]),
        "b1": float(final_params[3]),
        "reg": 1e-3,
    }
    json.dump(params_doc, open(os.path.join(HERE, "params.json"), "w"), indent=2, sort_keys=True)

    ll_champ = log_loss(OOS.y.values, OOS.p_model_over.values)
    ll_cal1 = log_loss(OOS.y.values, OOS.p_cal1_over.values)
    ll_dk = log_loss(OOS.y.values, OOS.nv_over.values)
    br_champ = brier(OOS.y.values, OOS.p_model_over.values)
    br_cal1 = brier(OOS.y.values, OOS.p_cal1_over.values)
    br_dk = brier(OOS.y.values, OOS.nv_over.values)

    # Forward-only subset (rebuilt == False) inside OOS
    OOS_fwd = OOS[~OOS.rebuilt]
    ll_champ_f = log_loss(OOS_fwd.y.values, OOS_fwd.p_model_over.values)
    ll_cal1_f = log_loss(OOS_fwd.y.values, OOS_fwd.p_cal1_over.values)
    ll_dk_f = log_loss(OOS_fwd.y.values, OOS_fwd.nv_over.values)

    lines_md = [
        "# c3ab760178+cal1 — Paper-Only Recalibration Backtest",
        "",
        f"Generated {params_doc['fitted_utc']}. **Paper-only sidecar**: never alters live picks, official card, or gates.",
        "",
        "## Specification",
        "- Mean correction: `mu_cal = exp(a0 + a1 * log(mu))`",
        "- Volume-scaled NB dispersion: `k_cal = exp(b0 + b1 * log(mu_cal))`",
        "- Regularized MLE (L2 = `1e-3` toward frozen champion `a0=0, a1=1, b0=log(k_base), b1=0`).",
        f"- Full-sample fitted params ({len(G)} rows, {G.slate.min()}..{G.slate.max()}): `a0={final_params[0]:+.4f}`, `a1={final_params[1]:.4f}`, `b0={final_params[2]:.4f}` (base `log(k)={np.log(k_base):.4f}`), `b1={final_params[3]:+.4f}`.",
        "",
        "## Strictly Out-of-Sample Walk-Forward Results (Zero Leakage)",
        f"- Evaluation window: **{OOS.slate.min()}..{OOS.slate.max()}** ({len(OOS)} graded lines across {OOS.slate.nunique()} slates; each slate fit strictly on `slate < test_slate` with >=1,500 prior rows).",
        "",
        "| Model | OOS Log-Loss | OOS Brier | Forward-Only Log-Loss |",
        "|---|---:|---:|---:|",
        f"| Champion (`{h}`) | {ll_champ:.5f} | {br_champ:.5f} | {ll_champ_f:.5f} |",
        f"| **Recalibrated (`{h}+cal1`)** | **{ll_cal1:.5f}** ({ll_cal1 - ll_champ:+.5f}) | **{br_cal1:.5f}** ({br_cal1 - br_champ:+.5f}) | **{ll_cal1_f:.5f}** ({ll_cal1_f - ll_champ_f:+.5f}) |",
        f"| DK No-Vig | {ll_dk:.5f} | {br_dk:.5f} | {ll_dk_f:.5f} |",
        "",
        "## Calibration by Shot Line (OOS Walk-Forward)",
        "| Line | n | Champion P(Over) | cal1 P(Over) | DK No-Vig | Actual Over | Champ Err | cal1 Err |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ln in (1.5, 2.5, 3.5):
        x = OOS[OOS.line == ln]
        if not len(x): continue
        pc, p1, pk, pa = x.p_model_over.mean(), x.p_cal1_over.mean(), x.nv_over.mean(), x.y.mean()
        lines_md.append(f"| {ln} | {len(x)} | {pc*100:.2f}% | {p1*100:.2f}% | {pk*100:.2f}% | {pa*100:.2f}% | {(pc-pa)*100:+.2f}pp | {(p1-pa)*100:+.2f}pp |")

    lines_md += [
        "",
        "## Calibration by Predicted-Mean Bucket (OOS Walk-Forward)",
        "| Predicted `mu` Bucket | n | Champion P(Over) | cal1 P(Over) | DK No-Vig | Actual Over | Champ Err | cal1 Err |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    bins = [(-np.inf, 1.7, "<1.7"), (1.7, 2.1, "1.7-2.1"), (2.1, 2.6, "2.1-2.6"), (2.6, np.inf, ">=2.6")]
    for lo, hi, lab in bins:
        x = OOS[(OOS.mu >= lo) & (OOS.mu < hi)]
        if not len(x): continue
        pc, p1, pk, pa = x.p_model_over.mean(), x.p_cal1_over.mean(), x.nv_over.mean(), x.y.mean()
        lines_md.append(f"| {lab} | {len(x)} | {pc*100:.2f}% | {p1*100:.2f}% | {pk*100:.2f}% | {pa*100:.2f}% | {(pc-pa)*100:+.2f}pp | {(p1-pa)*100:+.2f}pp |")

    open(os.path.join(HERE, "BACKTEST.md"), "w").write("\n".join(lines_md) + "\n")

    readme = [
        "# sidecars/cal1 (`c3ab760178+cal1`)",
        "",
        "Paper-only recalibration sidecar on top of the frozen NHL SOG champion (`c3ab760178`).",
        "Applies a 4-parameter log-linear mean correction + volume-scaled Negative Binomial dispersion.",
        "**Never touches live picks, official cards, gates, or frozen files.**",
        "",
        "- `fit_cal1.py`: Refits `params.json` and runs strictly time-ordered walk-forward validation (`BACKTEST.md`).",
        "- `log_cal1.py`: Forward paper logger wired as a non-fatal step in `window_pass.sh`; appends `c3ab760178+cal1` probabilities to `forward_picks.csv`.",
        "- `params.json`: Current fitted parameters.",
        "- `BACKTEST.md`: Out-of-sample walk-forward log-loss, Brier score, and calibration tables.",
    ]
    open(os.path.join(HERE, "README.md"), "w").write("\n".join(readme) + "\n")
    print("\n".join(lines_md))


if __name__ == "__main__":
    main()

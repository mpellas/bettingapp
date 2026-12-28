"""Forward paper logger for c3ab760178+cal1. Non-fatal sidecar; never modifies live picks or gates.
Usage: python3 sidecars/cal1/log_cal1.py YYYYMMDD [HHMM] [--dry-run]
"""
import datetime as dt, json, os, sys
import numpy as np, pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
os.chdir(ROOT)
LEDGER = os.path.join(HERE, "forward_picks.csv")
PARAMS = os.path.join(HERE, "params.json")
EPS = 1e-6


def score_df(df, params):
    a0, a1, b0, b1 = params["a0"], params["a1"], params["b0"], params["b1"]
    mu = df["mu"].astype(float).values
    line = df["line"].astype(float).values
    log_mu = np.log(np.clip(mu, 0.05, 20.0))
    mu_cal = np.exp(np.clip(a0 + a1 * log_mu, -3.0, 3.0))
    k_cal = np.exp(np.clip(b0 + b1 * np.log(mu_cal), -2.0, 6.0))
    p_cal = np.clip(1.0 - stats.nbinom.cdf(np.floor(line), k_cal, k_cal / (k_cal + mu_cal)), EPS, 1.0 - EPS)
    out = pd.DataFrame({
        "logged_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "model_version": params["model_version"],
        "slate": df["_slate"],
        "pass_tag": df["_pass_tag"],
        "event": df["event"].astype(str),
        "gameId": df["gameId"].astype(int),
        "game": df["game"],
        "nhl_id": df["nhl_id"].astype(int),
        "player": df["player"],
        "line": line,
        "over": df["over"],
        "under": df["under"],
        "nv_over": df["nv_over"],
        "mu_champ": mu,
        "p_champ_over": df["p_model_over"],
        "mu_cal1": np.round(mu_cal, 4),
        "k_cal1": np.round(k_cal, 4),
        "p_cal1_over": np.round(p_cal, 6),
        "edge_cal1_over": np.round(p_cal - df["nv_over"].astype(float).values, 6),
    })
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if not args:
        sys.exit("Usage: python3 sidecars/cal1/log_cal1.py YYYYMMDD [HHMM] [--dry-run]")
    date = args[0]
    hhmm = args[1] if len(args) > 1 else ""
    src = f"picks/{date}_D_{hhmm}.csv" if hhmm and os.path.exists(f"picks/{date}_D_{hhmm}.csv") else f"picks/{date}_D.csv"
    if not os.path.exists(src):
        print(f"cal1: no picks file {src}; skipping")
        return
    if not os.path.exists(PARAMS):
        sys.exit(f"cal1: missing {PARAMS}; run fit_cal1.py first")
    params = json.load(open(PARAMS))
    df = pd.read_csv(src)
    if df.empty:
        print(f"cal1: empty picks file {src}; skipping")
        return
    df["_slate"] = date
    df["_pass_tag"] = hhmm or "D"
    scored = score_df(df, params)
    if dry:
        print(f"cal1 [dry-run]: {len(scored)} lines from {src} (mean p_champ={scored.p_champ_over.mean():.4f}, p_cal1={scored.p_cal1_over.mean():.4f})")
        return
    if os.path.exists(LEDGER):
        old = pd.read_csv(LEDGER, dtype={"slate": str, "pass_tag": str, "event": str})
        key = ["slate", "gameId", "nhl_id", "line"]
        merged = pd.concat([old, scored], ignore_index=True).drop_duplicates(key, keep="first")
        n_new = len(merged) - len(old)
    else:
        merged = scored
        n_new = len(scored)
    merged.to_csv(LEDGER, index=False)
    print(f"cal1: logged {n_new} new lines ({len(merged)} total) from {src} -> {os.path.relpath(LEDGER, ROOT)}")


if __name__ == "__main__":
    main()

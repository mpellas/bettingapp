import hashlib, json, os, glob
from pathlib import Path
import numpy as np
import pandas as pd

NFL = Path("/workspace/nfl-props")
PF = Path("/workspace/props-finder")

def sha1_file(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def game_clustered_bootstrap(df, col, n_boot=4000, seed=0):
    rng = np.random.default_rng(seed)
    groups = [g[col].to_numpy(dtype=float) for _, g in df.groupby("game_id")]
    n_g = len(groups)
    if n_g == 0:
        return np.nan, (np.nan, np.nan)
    sums = np.array([g.sum() for g in groups])
    cnts = np.array([len(g) for g in groups])
    idx = rng.integers(0, n_g, size=(n_boot, n_g))
    boot_means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    pt = float(sums.sum() / cnts.sum())
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return pt, (float(lo), float(hi))

print("=" * 72)
print("SECTION 2: WEEKS 5-11 POOLED TRACK (REBUILT FROM RAW PARQUETS)")
print("=" * 72)
track_dir = NFL / "data/track"
dfs = []
bet_dfs = []
wk_rows = []
for wk in range(5, 12):
    df = pd.read_parquet(track_dir / f"2026_wk{wk:02d}.parquet")
    df["week_file"] = wk
    dfs.append(df)
    sj = json.loads((track_dir / f"2026_wk{wk:02d}.summary.json").read_text())
    bf = track_dir / f"2026_wk{wk:02d}_bets.parquet"
    if bf.exists():
        bdf = pd.read_parquet(bf)
        if len(bdf):
            bdf["week_file"] = wk
            bet_dfs.append(bdf)
    settled = df[df["status"] == "settled"]
    in_sc = settled[settled["in_scope"] == True]
    voids = df[df["status"] == "void"]
    vr = voids["void_reason"].fillna("")
    no_c = (vr == "no closing snapshot C").sum()
    no_pre = vr.str.startswith("no pregame").sum()
    pulled = (vr == "pulled_before_close").sum()
    km = vr.str.startswith("kickoff_moved").sum()
    other_v = len(voids) - no_c - no_pre - pulled - km
    # hit rate on in_scope non-push
    np_sc = in_sc[in_sc["push"] != True]
    hr = np_sc["hit_main"].mean() if len(np_sc) else np.nan
    z = in_sc["z_clv"].mean() if len(in_sc) else np.nan
    # verify against summary.json
    assert len(df) == sj["n_lines_D"], f"wk{wk} n_lines_D mismatch"
    assert len(settled) == sj["n_scored"], f"wk{wk} n_scored mismatch"
    assert len(voids) == sj["n_void"], f"wk{wk} n_void mismatch"
    assert int(in_sc.shape[0]) == sj["z_clv"]["voids_excluded"]["n"], f"wk{wk} z_clv n mismatch"
    wk_rows.append(dict(
        wk=wk, n_D=len(df), settled=len(settled), in_scope=len(in_sc),
        oos=len(settled)-len(in_sc), void=len(voids),
        no_C=no_c, no_pre=no_pre, pulled=pulled, km=km, other_v=other_v,
        z_clv=round(z, 4), hit_pct=round(100*hr, 1), n_dec=len(np_sc)
    ))

wk_tbl = pd.DataFrame(wk_rows)
print(wk_tbl.to_string(index=False))

all_df = pd.concat(dfs, ignore_index=True)
settled = all_df[all_df["status"] == "settled"].copy()
in_sc = settled[settled["in_scope"] == True].copy()
voids = all_df[all_df["status"] == "void"].copy()

# Pooled z-CLV
pt_ex, ci_ex = game_clustered_bootstrap(in_sc, "z_clv", 4000, 0)
# voids_as_zero: in_scope settled + all voids (with z_clv=0) — check how track.py defines voids_as_zero!
vz_df = pd.concat([
    in_sc[["game_id", "z_clv"]],
    voids[["game_id"]].assign(z_clv=0.0)
], ignore_index=True)
pt_vz, ci_vz = game_clustered_bootstrap(vz_df, "z_clv", 4000, 0)
print(f"\nPooled z-CLV (voids_excluded, n={len(in_sc)}, games={in_sc['game_id'].nunique()}): {pt_ex:+.4f}, 95% CI [{ci_ex[0]:+.4f}, {ci_ex[1]:+.4f}]")
print(f"Pooled z-CLV (voids_as_zero, n={len(vz_df)}): {pt_vz:+.4f}, 95% CI [{ci_vz[0]:+.4f}, {ci_vz[1]:+.4f}]")
print(f"Prereg futility_week11 rule (pt < 0 AND upper95 < +0.02): TRIGGERED={pt_ex < 0 and ci_ex[1] < 0.02}")

# Hit rate & calibration on in_scope
in_sc["p_side"] = np.where(in_sc["model_side"] == "over", in_sc["p_over_model"], 1.0 - in_sc["p_over_model"])
dec = in_sc[in_sc["push"] != True].copy()
dec["y"] = dec["hit_main"].astype(float)
n_w = int(dec["y"].sum())
n_l = int(len(dec) - n_w)
n_p = int((in_sc["push"] == True).sum())
brier = float(np.mean((dec["p_side"] - dec["y"]) ** 2))
eps = 1e-12
p_clip = np.clip(dec["p_side"], eps, 1 - eps)
ll = float(-np.mean(dec["y"] * np.log(p_clip) + (1 - dec["y"]) * np.log(1 - p_clip)))
ll_gain_vs_50 = float(np.log(2) - ll)
print(f"\nPooled in-scope record (excl pushes): {n_w}-{n_l} ({n_p} pushes), hit={100*n_w/len(dec):.2f}% vs 52.38% (-110 BE)")
print(f"Mean predicted p_side: {100*dec['p_side'].mean():.2f}% (calibration gap actual-pred: {100*(dec['y'].mean()-dec['p_side'].mean()):+.2f} pts)")
print(f"Brier: {brier:.4f} (0.2500 = coinflip); LogLoss: {ll:.4f} (gain vs ln2: {ll_gain_vs_50:+.4f})")
print(f"Mean ll_gain_C (at closing line): {in_sc['ll_gain_C'].mean():+.4f}")

print("\nBy market (in-scope, excl pushes):")
for m, g in dec.groupby("market"):
    print(f"  {m:10s}: {int(g['y'].sum())}-{len(g)-int(g['y'].sum())} ({100*g['y'].mean():.1f}%), pred={100*g['p_side'].mean():.1f}%, z_clv={g['z_clv'].mean():+.4f}")

print("\nBy model_side (in-scope, excl pushes):")
for s, g in dec.groupby("model_side"):
    print(f"  {s:6s}: {int(g['y'].sum())}-{len(g)-int(g['y'].sum())} ({100*g['y'].mean():.1f}%), pred={100*g['p_side'].mean():.1f}%, z_clv={g['z_clv'].mean():+.4f}")

print("\nCalibration bins (p_side):")
bins = [0.50, 0.55, 0.60, 0.65, 0.70, 1.01]
dec["p_bin"] = pd.cut(dec["p_side"], bins=bins, right=False)
for b, g in dec.groupby("p_bin", observed=False):
    if len(g):
        print(f"  {str(b):14s}: n={len(g):3d}, hit={100*g['y'].mean():5.1f}%, pred={100*g['p_side'].mean():5.1f}%, gap={100*(g['y'].mean()-g['p_side'].mean()):+5.1f} pts, z_clv={g['z_clv'].mean():+.4f}")

# Top 20% lean
q80 = dec["abs_lean"].quantile(0.80)
top20 = dec[dec["abs_lean"] >= q80]
print(f"\nTop-20% lean (abs_lean >= {q80:.4f}, n={len(top20)}): {int(top20['y'].sum())}-{len(top20)-int(top20['y'].sum())} ({100*top20['y'].mean():.1f}%), pred={100*top20['p_side'].mean():.1f}%, z_clv={top20['z_clv'].mean():+.4f}")

# Bet track
if bet_dfs:
    all_bets = pd.concat(bet_dfs, ignore_index=True)
    print(f"\nBet track parquet rows across wk5-11: {len(all_bets)}")
    print("Bet track columns:", list(all_bets.columns))
    if "hit_main" in all_bets.columns:
        print(all_bets.groupby("week_file").size())
else:
    print("\nBet track: 0 rows across wk5-11")

# Void breakdown
print("\nPulled_before_close split (wk5-11):")
pbc = voids[voids["void_reason"] == "pulled_before_close"]
print(pbc["model_side"].value_counts(dropna=False))

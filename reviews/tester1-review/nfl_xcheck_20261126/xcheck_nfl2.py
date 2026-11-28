import hashlib, glob, os
import numpy as np, pandas as pd

# 1. Prereg sha1
prereg_sha = open('/workspace/nfl-props/prereg/prereg_2026_wk5-18_PUBLISHED_20261005.yaml.sha1').read().strip() if os.path.exists('/workspace/nfl-props/prereg/prereg_2026_wk5-18_PUBLISHED_20261005.yaml.sha1') else None
print("prereg files:", sorted(os.listdir('/workspace/nfl-props/prereg')))
got_prereg = hashlib.sha1(open('/workspace/nfl-props/prereg/prereg_2026_wk5-18_PUBLISHED_20261005.yaml','rb').read()).hexdigest()
print("prereg sha1:", got_prereg)

# 2. Pooled track wks 5-11
dfs = [pd.read_parquet(f'/workspace/nfl-props/data/track/2026_wk{w:02d}.parquet') for w in range(5, 12)]
T = pd.concat(dfs, ignore_index=True)
print("track cols:", T.columns.tolist())
vr = T['void_reason'].fillna('')
void = vr != ''
ins = (~void) & (T['in_model_universe'] == True)
S = T[ins].copy()
# Check column names for hit, p_side, z_clv
hit_col = [c for c in S.columns if 'hit' in c.lower()][0]
p_col = [c for c in S.columns if 'p_side' in c.lower()][0]
z_col = [c for c in S.columns if 'z_clv' in c.lower()][0]
print(f"Using cols: hit={hit_col}, p={p_col}, z={z_col}")
print(f"Total D={len(T)}, settled={(~void).sum()}, in_scope={len(S)}, out_scope={((~void)&~ins).sum()}, void={void.sum()}")
print(f"Hit: {int(S[hit_col].sum())}-{int((1-S[hit_col]).sum())} ({S[hit_col].mean():.4%}), pred={S[p_col].mean():.4%}, diff={S[hit_col].mean()-S[p_col].mean():+.4%}")
brier = ((S[p_col] - S[hit_col])**2).mean()
ll = -(S[hit_col]*np.log(S[p_col].clip(1e-6,1-1e-6)) + (1-S[hit_col])*np.log((1-S[p_col]).clip(1e-6,1-1e-6))).mean()
print(f"Brier={brier:.4f}, LogLoss={ll:.4f}, z_CLV mean={S[z_col].mean():+.4f}")
b65 = S[(S[p_col] >= 0.65) & (S[p_col] < 0.70)]
print(f"65-70% bin: n={len(b65)}, hit={b65[hit_col].mean():.4%} vs pred {b65[p_col].mean():.4%}")

# 3. Wk 12 Thanksgiving capture/pregame & inactives
d12 = pd.read_csv('/workspace/nfl-props/data/lines/snap_2026_wk12_D.csv')
c12 = pd.read_csv('/workspace/nfl-props/data/lines/snap_2026_wk12_C.csv')
print("\nwk12 D events:\n", d12.groupby(['event_id','commence_time']).size().to_string() if 'commence_time' in d12 else d12.iloc[:2].to_string())
print("wk12 C events:", c12.groupby('event_id').size().to_dict())
inact = sorted(glob.glob('/workspace/nfl-props/data/snapshots_inactives/*'))
print(f"snapshots_inactives: {len(inact)} files, latest={os.path.basename(inact[-1]) if inact else None}")
print("wk12 pregame files:", sorted(os.listdir('/workspace/nfl-props/data/predictions/2026_wk12')))

# 4. Spread forward picks
fp = pd.read_csv('/workspace/nfl-props/sidecars/spread_model/shadow/forward_picks.csv')
print("\nSpread forward_picks:\n", fp[['week','home_team','away_team','pick_side','pick_line','pick_price','edge_pts','status']].to_string(index=False) if 'edge_pts' in fp else fp.to_string(index=False))

# 5. Shadow-modelled ledger
sm = pd.read_csv('/workspace/props-finder/analysis/shadow_modelled_ledger.csv')
print("\nShadow-modelled ledger cols:", sm.columns.tolist())
rc = [c for c in sm.columns if 'result' in c.lower() or 'outcome' in c.lower() or 'wl' in c.lower()]
uc = [c for c in sm.columns if 'unit' in c.lower() or 'pnl' in c.lower() or 'profit' in c.lower()]
print("  rc=", rc, "uc=", uc)
if rc: print("  counts:", sm[rc[0]].value_counts(dropna=False).to_dict())
if uc: print("  units:", round(sm[uc[0]].sum(), 2))

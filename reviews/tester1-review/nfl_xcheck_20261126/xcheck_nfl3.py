import glob, os
import numpy as np, pandas as pd

dfs = [pd.read_parquet(f'/workspace/nfl-props/data/track/2026_wk{w:02d}.parquet') for w in range(5, 12)]
T = pd.concat(dfs, ignore_index=True)
S = T[T['in_scope'] == True].copy()
p_side = np.where(S['model_side'] == 'OVER', S['p_over_model'], 1 - S['p_over_model'])
hit = S['hit_main'].astype(float)
print(f"In-scope n={len(S)}, hit={int(hit.sum())}-{int((1-hit).sum())} ({hit.mean():.4%}), pred={p_side.mean():.4%}, diff={hit.mean()-p_side.mean():+.4%}")
brier = ((p_side - hit)**2).mean()
ll = -(hit*np.log(np.clip(p_side,1e-6,1-1e-6)) + (1-hit)*np.log(np.clip(1-p_side,1e-6,1-1e-6))).mean()
print(f"Brier={brier:.4f}, LogLoss={ll:.4f}, z_clv={S['z_clv'].mean():+.4f}")
for lo, hi in [(0.50,0.55),(0.55,0.60),(0.60,0.65),(0.65,0.70),(0.70,1.01)]:
    m = (p_side >= lo) & (p_side < hi)
    print(f"  bin [{lo:.2f},{hi:.2f}): n={m.sum()}, hit={hit[m].mean():.3%}, pred={p_side[m].mean():.3%}")

# Wk 12 Thanksgiving capture/pregame & inactives
d12 = pd.read_csv('/workspace/nfl-props/data/lines/snap_2026_wk12_D.csv')
c12 = pd.read_csv('/workspace/nfl-props/data/lines/snap_2026_wk12_C.csv')
print("\nwk12 D events:", d12.groupby(['event_id','kickoff_at_capture_utc']).size().to_dict() if 'kickoff_at_capture_utc' in d12 else d12.columns.tolist())
print("wk12 C events:", c12.groupby('event_id').size().to_dict())
inact = sorted(glob.glob('/workspace/nfl-props/data/snapshots_inactives/*'))
print(f"snapshots_inactives: {len(inact)} files, latest={os.path.basename(inact[-1]) if inact else None}")
print("wk12 pregame files:", sorted(os.listdir('/workspace/nfl-props/data/predictions/2026_wk12')))

# Spread forward picks
fp = pd.read_csv('/workspace/nfl-props/sidecars/spread_model/shadow/forward_picks.csv')
print("\nSpread forward_picks:\n", fp.to_string(index=False))

# Shadow-modelled ledger
sm = pd.read_csv('/workspace/props-finder/analysis/shadow_modelled_ledger.csv')
print("\nShadow-modelled ledger n=", len(sm), "cols=", sm.columns.tolist())
for c in sm.columns:
    if any(k in c.lower() for k in ['res','hit','out','unit','pnl','profit','status']):
        print(" ", c, sm[c].value_counts(dropna=False).to_dict() if sm[c].dtype == object else round(sm[c].sum(), 2))

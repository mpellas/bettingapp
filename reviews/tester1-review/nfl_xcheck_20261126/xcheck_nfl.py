import hashlib, glob, json, os
import numpy as np, pandas as pd

# 1. Freeze sha1 checks
print("=== 1. NFL FREEZE CHECKS ===")
p1 = '/workspace/nfl-props/prereg/PUBLISHED.sha1'
if os.path.exists(p1):
    ok1 = 0; tot1 = 0
    for line in open(p1):
        line = line.strip()
        if not line or line.startswith('#'): continue
        h, path = line.split(None, 1)
        full = os.path.join('/workspace/nfl-props', path.lstrip('./'))
        if not os.path.exists(full): full = os.path.join('/workspace/nfl-props/prereg', path)
        tot1 += 1
        if os.path.exists(full) and hashlib.sha1(open(full,'rb').read()).hexdigest() == h: ok1 += 1
        else: print("  MISMATCH:", h, path)
    print(f"PUBLISHED.sha1: {ok1}/{tot1} match")

for lbl, fp, base in [
    ('spread', '/workspace/nfl-props/sidecars/spread_model/models/FROZEN.sha1', '/workspace/nfl-props/sidecars/spread_model'),
    ('totals', '/workspace/nfl-props/sidecars/totals_model/models/FROZEN.sha1', '/workspace/nfl-props/sidecars/totals_model'),
]:
    if os.path.exists(fp):
        for line in open(fp):
            line = line.strip()
            if not line: continue
            h, rel = line.split(None, 1)
            got = hashlib.sha1(open(os.path.join(base, rel),'rb').read()).hexdigest()
            print(f"  {lbl} {rel}: match={got==h} ({got[:12]})")

# 2. Pooled weeks 5-11 track from raw parquets
print("\n=== 2. POOLED WKS 5-11 TRACK ===")
dfs = [pd.read_parquet(f'/workspace/nfl-props/data/track/2026_wk{w:02d}.parquet') for w in range(5, 12)]
T = pd.concat(dfs, ignore_index=True)
vr = T['void_reason'].fillna('')
void = vr != ''
ins = (~void) & (T['in_model_universe'] == True)
S = T[ins].copy()
print(f"Total D={len(T)}, settled={(~void).sum()}, in_scope={len(S)}, out_scope={((~void)&~ins).sum()}, void={void.sum()}")
print(f"Hit rate: {int(S.hit_D.sum())}-{int((1-S.hit_D).sum())} ({S.hit_D.mean():.4%}), mean p_side={S.p_side_D.mean():.4%}, diff={S.hit_D.mean()-S.p_side_D.mean():+.4%}")
brier = ((S.p_side_D - S.hit_D)**2).mean()
ll = -(S.hit_D*np.log(S.p_side_D.clip(1e-6,1-1e-6)) + (1-S.hit_D)*np.log((1-S.p_side_D).clip(1e-6,1-1e-6))).mean()
print(f"Brier={brier:.4f}, LogLoss={ll:.4f}, z_CLV mean={S.z_clv.mean():+.4f}")
# Bin 65-70%
b65 = S[(S.p_side_D >= 0.65) & (S.p_side_D < 0.70)]
print(f"65-70% bin: n={len(b65)}, hit={b65.hit_D.mean():.4%} vs pred {b65.p_side_D.mean():.4%}")

# 3. Wk 12 Thanksgiving capture/pregame & inactives
print("\n=== 3. WK 12 THANKSGIVING & INACTIVES ===")
d12 = pd.read_csv('/workspace/nfl-props/data/lines/snap_2026_wk12_D.csv')
c12_path = '/workspace/nfl-props/data/lines/snap_2026_wk12_C.csv'
c12 = pd.read_csv(c12_path) if os.path.exists(c12_path) else pd.DataFrame()
print("wk12 D events:", d12.groupby(['event_id','game_label','kickoff_utc']).size().to_string() if 'game_label' in d12 else d12.groupby(['event_id','kickoff_utc']).size().to_string())
if len(c12):
    print("wk12 C events:", c12.groupby('event_id').size().to_dict())
inact = sorted(glob.glob('/workspace/nfl-props/data/snapshots_inactives/*'))
print(f"snapshots_inactives: {len(inact)} files, latest={os.path.basename(inact[-1]) if inact else None}")

# 4. Spread forward ledger
print("\n=== 4. SPREAD FORWARD LEDGER ===")
fp = pd.read_csv('/workspace/nfl-props/sidecars/spread_model/shadow/forward_picks.csv')
print(fp[['week','game','pick_side','pick_line','pick_price','pick_edge','pick_result']].to_string(index=False))

# 5. Shadow-modelled ledger
print("\n=== 5. SHADOW-MODELLED LEDGER ===")
sm = pd.read_csv('/workspace/props-finder/analysis/shadow_modelled_ledger.csv')
print("shadow_modelled_ledger cols:", sm.columns.tolist())
print("result counts:", sm['result'].value_counts(dropna=False).to_dict(), "units=", round(sm['units'].sum(), 2))

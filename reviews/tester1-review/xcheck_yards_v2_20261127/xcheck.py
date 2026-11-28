import json, os, sys
import numpy as np, pandas as pd
from scipy.special import logit, expit

D = '/workspace/tester1-review/xcheck_yards_v2_20261127'
res = json.load(open(f'{D}/in/yards_v2/walkforward_results.json'))
print("walkforward_results keys:", list(res.keys()))

# 1. Check 2026 wk5-11 raw parquets directly against Tester2's numbers
dfs = [pd.read_parquet(f'/workspace/nfl-props/data/track/2026_wk{w:02d}.parquet') for w in range(5, 12)]
T = pd.concat(dfs, ignore_index=True)
S = T[(T['in_scope'] == True) & (T['void'] == False)].copy()
p_raw = np.clip(S['p_over_model'].values, 1e-6, 1-1e-6)
y = S['over_hit'].astype(float).values
ll_raw = -(y*np.log(p_raw) + (1-y)*np.log(1-p_raw)).mean()
br_raw = ((p_raw - y)**2).mean()
print(f"Raw 2026 wk5-11 rebuild: n={len(S)}, LL={ll_raw:.5f}, Brier={br_raw:.5f}")

# 2. Inspect yards_v2 predictions / saved outputs and run eval_yards_v2.py in isolated copy to verify reproducibility + leakage
sys.path.insert(0, f'{D}/in/yards_v2')
import eval_yards_v2 as ey
print("eval_yards_v2 attrs:", [a for a in dir(ey) if not a.startswith('_')])

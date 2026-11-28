import sys
import numpy as np, pandas as pd

D = '/workspace/tester1-review/xcheck_yards_v2_20261127'
sys.path.insert(0, f'{D}/in/yards_v2')
import eval_yards_v2 as ey

df25 = ey.load_2025_real()
df26 = ey.load_2026_track()
print(f"Loaded raw: 2025 n={len(df25)} ({df25['game_id'].nunique()} games), 2026 n={len(df26)} ({df26['game_id'].nunique()} games)")

preds26, coefs26 = ey.run_walkforward(df26, df25)
print("preds26 keys:", list(preds26.keys()))

df26_flip = df26.copy()
m_fut = df26_flip['week'] >= 10
df26_flip.loc[m_fut, 'over_hit'] = 1.0 - df26_flip.loc[m_fut, 'over_hit']
preds26_flip, _ = ey.run_walkforward(df26_flip, df25)
m_past = (df26['week'] < 10).values
max_leak = max(float(np.max(np.abs(preds26[k][m_past] - preds26_flip[k][m_past]))) for k in preds26)
print(f"Independent future-flip leakage test (wk10-11 flipped, checked wk5-9): max_diff = {max_leak:.12f}")

# Reproducibility vs saved preds_2026_wf.parquet
saved = pd.read_parquet(f'{D}/in/yards_v2/preds_2026_wf.parquet')
repro_diffs = {k: float(np.max(np.abs(preds26[k] - saved[f'p_{k}'].values))) for k in preds26 if f'p_{k}' in saved}
print("Repro max diffs vs saved parquet:", repro_diffs)

y = df26['over_hit'].values.astype(float)
over_dec = np.array([ey.am_to_dec(x) for x in df26['over_price'].values])
under_dec = np.array([ey.am_to_dec(x) for x in df26['under_price'].values])
print("\n=== INDEPENDENT 2026 WK5-11 METRICS (n=761) ===")
for k in preds26:
    p = np.clip(preds26[k], 1e-6, 1-1e-6)
    ll = -(y*np.log(p) + (1-y)*np.log(1-p)).mean()
    br = ((p - y)**2).mean()
    ev_o = p * over_dec - 1.0
    ev_u = (1.0 - p) * under_dec - 1.0
    best_o = ev_o >= ev_u
    best_ev = np.where(best_o, ev_o, ev_u)
    m = best_ev > 0
    hit = np.where(best_o, y == 1, y == 0).astype(float)
    dec = np.where(best_o, over_dec, under_dec)
    u = np.where(hit == 1, dec - 1.0, -1.0)
    rec = f"{int(hit[m].sum())}-{int((1-hit[m]).sum())} ({hit[m].mean():.1%}), {u[m].sum():+.2f}u ({u[m].mean():+.1%})" if m.sum() else "0 bets"
    print(f"  {k:<20} | LL={ll:.5f} Brier={br:.5f} | EV>0: {rec}")

# Check wk11 coefs
cdf = pd.DataFrame(coefs26) if not isinstance(coefs26, pd.DataFrame) else coefs26
print("\nLatest wk11 coefs:\n", cdf[cdf['week'] == 11].to_string(index=False))

# Independently verify shadow_modelled_ledger.csv with C4_rec_only
sys.path.insert(0, f'{D}/in/yards_v2')
import eval_shadow_and_freeze as esf
# Quick check of shadow_modelled_ledger.csv raw
sm = pd.read_csv('/workspace/props-finder/analysis/shadow_modelled_ledger.csv')
sm = sm[sm['result'].isin(['win','loss'])].copy()
print(f"\nshadow_modelled_ledger non-void: n={len(sm)}, {(sm['result']=='win').sum()}-{(sm['result']=='loss').sum()}, {pd.to_numeric(sm['units']).sum():+.2f}u")

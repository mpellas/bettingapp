import glob, os
import numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.special import logit, expit
from scipy.optimize import minimize

D = '/workspace/tester1-review/nhl_challenger_v2'
files = sorted(glob.glob(f'{D}/in/graded/2026*.csv'))
dfs = []
for f in files:
    d = pd.read_csv(f)
    d['_date'] = os.path.basename(f).replace('.csv','')
    dfs.append(d)
raw = pd.concat(dfs, ignore_index=True)
ok = raw[raw['status'] == 'OK'].copy().sort_values(['_date','gameId','nhl_id']).reset_index(drop=True)
ok['y'] = (ok['actual'] > ok['line']).astype(float)

# 1. Verify NegBin exact match
K0 = 21.864496795480857
p_nb_check = 1.0 - nbinom.cdf(np.floor(ok['line']), K0, K0 / (K0 + ok['mu']))
print(f"NegBin exact check max abs diff: {np.max(np.abs(p_nb_check - ok['p_model_over'])):.6f}")
print(f"All OK n={len(ok)}, mean mu={ok['mu'].mean():.4f}, mean actual={ok['actual'].mean():.4f}, ratio={ok['actual'].mean()/ok['mu'].mean():.4f}")

# Helper metrics
def metrics(p, df, name):
    p = np.clip(p, 1e-6, 1-1e-6)
    y = df['y'].values
    ll = -(y*np.log(p) + (1-y)*np.log(1-p)).mean()
    br = ((p - y)**2).mean()
    # Edge vs DK no-vig
    nv = df['nv_over'].values
    edge_o = p - nv
    edge_u = (1 - p) - (1 - nv) # = -edge_o
    side_over = edge_o >= 0
    edge = np.abs(edge_o)
    # Same-line z-CLV for model-picked side
    same_c = (df['line_C'] == df['line']) & df['nv_over_C'].notna()
    z_all = np.where(side_over, df['nv_over_C'] - nv, (1 - df['nv_over_C']) - (1 - nv))
    z_clv = np.nanmean(z_all[same_c])
    # Flat-unit ROI at DK D prices for edge >= 0.03 and edge >= 0.05 (in-band >= -150)
    price = np.where(side_over, df['over'].values, df['under'].values)
    hit = np.where(side_over, y == 1, y == 0).astype(float)
    u = np.where(hit == 1, np.where(price < 0, 100.0/np.abs(price), price/100.0), -1.0)
    
    out = f"{name:<24} | LL={ll:.4f} Brier={br:.4f} | mean_p={p.mean():.4f} (act={y.mean():.4f}) | zCLV={z_clv:+.4f}"
    for thr in [0.03, 0.05]:
        m = (edge >= thr) & (price >= -150) & np.isfinite(price)
        if m.sum() > 0:
            out += f" | e>={int(thr*100)}%: n={m.sum():4d} {int(hit[m].sum())}-{int((1-hit[m]).sum())} {u[m].sum():+6.2f}u ({u[m].mean():+.1%})"
        else:
            out += f" | e>={int(thr*100)}%: n=   0"
    print(out)

# Strict expanding-window walk-forward by date (fit ONLY on dates < d)
# Warmup: require >= 500 prior OK rows so early fits aren't wild
dates = sorted(ok['_date'].unique())
preds = {k: np.full(len(ok), np.nan) for k in [
    'champ', 'dk_nv', 'A_mu_scale', 'B_platt', 'C_mkt_shrink_wf', 'C_mkt_shrink_35', 'C_mkt_shrink_50', 'D_mu_plus_mkt_wf'
]}
wf_params = []

for d in dates:
    tr = ok[ok['_date'] < d]
    te_idx = ok['_date'] == d
    te = ok[te_idx]
    
    preds['champ'][te_idx] = te['p_model_over'].values
    preds['dk_nv'][te_idx] = te['nv_over'].values
    
    # Fixed market-shrinkage (0 free params, valid from day 1)
    l_m = logit(np.clip(te['p_model_over'].values, 1e-5, 1-1e-5))
    l_nv = logit(np.clip(te['nv_over'].values, 1e-5, 1-1e-5))
    preds['C_mkt_shrink_35'][te_idx] = expit(l_nv + 0.35 * (l_m - l_nv))
    preds['C_mkt_shrink_50'][te_idx] = expit(l_nv + 0.50 * (l_m - l_nv))
    
    if len(tr) < 500:
        continue
    
    # A: Expanding mu_scale (EB shrinkage toward 1.0 with prior 200 rows)
    ratio = (tr['actual'].sum() + 200 * tr['mu'].mean()) / (tr['mu'].sum() + 200 * tr['mu'].mean())
    mu_te = te['mu'].values * ratio
    preds['A_mu_scale'][te_idx] = 1.0 - nbinom.cdf(np.floor(te['line'].values), K0, K0 / (K0 + mu_te))
    
    # B: Platt scaling on logit(p_model_over)
    tr_lm = logit(np.clip(tr['p_model_over'].values, 1e-5, 1-1e-5))
    tr_y = tr['y'].values
    def loss_platt(th):
        p = expit(th[0] + th[1] * tr_lm)
        return -(tr_y*np.log(np.clip(p,1e-7,1-1e-7)) + (1-tr_y)*np.log(np.clip(1-p,1e-7,1-1e-7))).mean() + 0.001*(th[0]**2 + (th[1]-1)**2)
    res_b = minimize(loss_platt, [0.0, 0.8], method='BFGS')
    preds['B_platt'][te_idx] = expit(res_b.x[0] + res_b.x[1] * l_m)
    
    # C: Walk-forward market-anchored shrinkage: logit(nv) + w*(logit(m)-logit(nv)) + c
    tr_lnv = logit(np.clip(tr['nv_over'].values, 1e-5, 1-1e-5))
    tr_diff = tr_lm - tr_lnv
    def loss_c(th):
        p = expit(tr_lnv + th[0] * tr_diff + th[1])
        return -(tr_y*np.log(np.clip(p,1e-7,1-1e-7)) + (1-tr_y)*np.log(np.clip(1-p,1e-7,1-1e-7))).mean() + 0.002*(th[0]**2 + th[1]**2)
    res_c = minimize(loss_c, [0.3, 0.0], bounds=[(0.0, 1.0), (-0.3, 0.3)])
    preds['C_mkt_shrink_wf'][te_idx] = expit(l_nv + res_c.x[0] * (l_m - l_nv) + res_c.x[1])
    
    # D: mu_scale first, then market-anchored shrinkage (fit on mu_scale probs)
    mu_tr = tr['mu'].values * ratio
    p_tr_a = np.clip(1.0 - nbinom.cdf(np.floor(tr['line'].values), K0, K0 / (K0 + mu_tr)), 1e-5, 1-1e-5)
    tr_diff_d = logit(p_tr_a) - tr_lnv
    def loss_d(th):
        p = expit(tr_lnv + th[0] * tr_diff_d + th[1])
        return -(tr_y*np.log(np.clip(p,1e-7,1-1e-7)) + (1-tr_y)*np.log(np.clip(1-p,1e-7,1-1e-7))).mean() + 0.002*(th[0]**2 + th[1]**2)
    res_d = minimize(loss_d, [0.3, 0.0], bounds=[(0.0, 1.0), (-0.3, 0.3)])
    l_te_a = logit(np.clip(preds['A_mu_scale'][te_idx], 1e-5, 1-1e-5))
    preds['D_mu_plus_mkt_wf'][te_idx] = expit(l_nv + res_d.x[0] * (l_te_a - l_nv) + res_d.x[1])
    
    wf_params.append((d, len(tr), ratio, res_b.x[0], res_b.x[1], res_c.x[0], res_c.x[1], res_d.x[0], res_d.x[1]))

# Evaluate strictly out-of-sample (rows with walk-forward predictions)
oos = np.isfinite(preds['A_mu_scale'])
ok_oos = ok[oos].reset_index(drop=True)
print(f"\n=== STRICT WALK-FORWARD OOS (n={len(ok_oos)}, {ok_oos['_date'].min()}..{ok_oos['_date'].max()}) ===")
for k in ['champ', 'dk_nv', 'A_mu_scale', 'B_platt', 'C_mkt_shrink_wf', 'C_mkt_shrink_35', 'C_mkt_shrink_50', 'D_mu_plus_mkt_wf']:
    metrics(preds[k][oos], ok_oos, k)

print(f"\n=== ALL 32 DATES (0-PARAM SHRINKAGE vs CHAMP vs DK NV, n={len(ok)}) ===")
for k in ['champ', 'dk_nv', 'C_mkt_shrink_35', 'C_mkt_shrink_50']:
    metrics(preds[k], ok, k)

print("\nWalk-forward learned params (last 5 dates):")
for row in wf_params[-5:]:
    print(f"  {row[0]} (n_tr={row[1]:4d}): mu_ratio={row[2]:.4f} | platt=({row[3]:+.3f}, {row[4]:.3f}) | mkt_wf=(w={row[5]:.3f}, c={row[6]:+.3f}) | D=(w={row[7]:.3f}, c={row[8]:+.3f})")

# Quintile calibration on OOS: champ vs B_platt vs C_mkt_shrink_wf vs dk_nv
print("\n=== OOS QUINTILE CALIBRATION (by champ p_model_over) ===")
q = pd.qcut(ok_oos['p_model_over'], 5)
tmp = ok_oos[['y','p_model_over','nv_over']].copy()
tmp['B_platt'] = preds['B_platt'][oos]
tmp['C_mkt_wf'] = preds['C_mkt_shrink_wf'][oos]
tmp['A_mu'] = preds['A_mu_scale'][oos]
print(tmp.groupby(q, observed=True).mean().round(4).to_string())

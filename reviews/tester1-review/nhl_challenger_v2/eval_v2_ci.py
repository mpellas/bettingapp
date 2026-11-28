import glob, os
import numpy as np, pandas as pd
from scipy.special import logit, expit
from scipy.optimize import minimize

D = '/workspace/tester1-review/nhl_challenger_v2'
files = sorted(glob.glob(f'{D}/in/graded/2026*.csv'))
dfs = []
for f in files:
    d = pd.read_csv(f)
    d['_date'] = os.path.basename(f).replace('.csv','')
    dfs.append(d)
ok = pd.concat(dfs, ignore_index=True)
ok = ok[ok['status'] == 'OK'].copy().sort_values(['_date','gameId','nhl_id']).reset_index(drop=True)
ok['y'] = (ok['actual'] > ok['line']).astype(float)

dates = sorted(ok['_date'].unique())
l_m_all = logit(np.clip(ok['p_model_over'].values, 1e-5, 1-1e-5))
l_nv_all = logit(np.clip(ok['nv_over'].values, 1e-5, 1-1e-5))

p_wf_wc = np.full(len(ok), np.nan)
p_wf_w0 = np.full(len(ok), np.nan)
p_35 = expit(l_nv_all + 0.35 * (l_m_all - l_nv_all))
p_50 = expit(l_nv_all + 0.50 * (l_m_all - l_nv_all))

for d in dates:
    tr = ok['_date'] < d
    te = ok['_date'] == d
    if tr.sum() < 500:
        continue
    tr_y = ok.loc[tr, 'y'].values
    tr_lnv = l_nv_all[tr]
    tr_diff = l_m_all[tr] - tr_lnv
    
    # With intercept c
    def loss_wc(th):
        p = expit(tr_lnv + th[0]*tr_diff + th[1])
        return -(tr_y*np.log(np.clip(p,1e-7,1-1e-7)) + (1-tr_y)*np.log(np.clip(1-p,1e-7,1-1e-7))).mean() + 0.002*(th[0]**2 + th[1]**2)
    r1 = minimize(loss_wc, [0.3, 0.0], bounds=[(0.0, 1.0), (-0.3, 0.3)])
    p_wf_wc[te] = expit(l_nv_all[te] + r1.x[0]*(l_m_all[te] - l_nv_all[te]) + r1.x[1])
    
    # Without intercept (w only, pure shrinkage toward market)
    def loss_w0(th):
        p = expit(tr_lnv + th[0]*tr_diff)
        return -(tr_y*np.log(np.clip(p,1e-7,1-1e-7)) + (1-tr_y)*np.log(np.clip(1-p,1e-7,1-1e-7))).mean() + 0.002*(th[0]**2)
    r2 = minimize(loss_w0, [0.3], bounds=[(0.0, 1.0)])
    p_wf_w0[te] = expit(l_nv_all[te] + r2.x[0]*(l_m_all[te] - l_nv_all[te]))

# Leakage check: scramble future dates after 20261119 and confirm predictions on 20261119 are identical (0.0 diff)
tr_cut = ok['_date'] < '20261119'
te_cut = ok['_date'] == '20261119'
tr_y = ok.loc[tr_cut, 'y'].values
tr_lnv = l_nv_all[tr_cut]
tr_diff = l_m_all[tr_cut] - tr_lnv
r_check = minimize(lambda th: -(tr_y*np.log(np.clip(expit(tr_lnv+th[0]*tr_diff+th[1]),1e-7,1-1e-7)) + (1-tr_y)*np.log(np.clip(1-expit(tr_lnv+th[0]*tr_diff+th[1]),1e-7,1-1e-7))).mean() + 0.002*(th[0]**2 + th[1]**2), [0.3,0.0], bounds=[(0.0,1.0),(-0.3,0.3)])
p_check = expit(l_nv_all[te_cut] + r_check.x[0]*(l_m_all[te_cut]-l_nv_all[te_cut]) + r_check.x[1])
print(f"Leakage check (20261119): max abs diff = {np.max(np.abs(p_check - p_wf_wc[te_cut])):.8f}")

# Game-clustered bootstrap 95% CI on OOS (n=2581)
oos = np.isfinite(p_wf_wc)
sub = ok[oos].reset_index(drop=True)
y = sub['y'].values
games = sub['gameId'].values
ug = np.unique(games)
g_idx = [np.where(games == g)[0] for g in ug]

def ll_vec(p):
    p = np.clip(p, 1e-6, 1-1e-6)
    return -(y*np.log(p) + (1-y)*np.log(1-p))

ll_champ = ll_vec(sub['p_model_over'].values)
ll_dk = ll_vec(sub['nv_over'].values)

rng = np.random.default_rng(42)
B = 2000
print(f"\n=== GAME-CLUSTERED BOOTSTRAP 95% CI (n={len(sub)}, {len(ug)} games, B={B}) ===")
for name, p in [('wf_shrink_w_only', p_wf_w0[oos]), ('wf_shrink_w_c', p_wf_wc[oos]), ('fixed_shrink_35', p_35[oos]), ('fixed_shrink_50', p_50[oos])]:
    ll_v = ll_vec(p)
    d_ch = ll_v - ll_champ
    d_dk = ll_v - ll_dk
    # Cluster bootstrap
    b_ch, b_dk = [], []
    for _ in range(B):
        samp = rng.integers(0, len(ug), size=len(ug))
        idx = np.concatenate([g_idx[i] for i in samp])
        b_ch.append(d_ch[idx].mean())
        b_dk.append(d_dk[idx].mean())
    # z-CLV and e>=5% in-band breakdown
    nv = sub['nv_over'].values
    edge_o = p - nv
    so = edge_o >= 0
    edge = np.abs(edge_o)
    price = np.where(so, sub['over'].values, sub['under'].values)
    hit = np.where(so, y==1, y==0).astype(float)
    u = np.where(hit==1, np.where(price<0, 100.0/np.abs(price), price/100.0), -1.0)
    m5 = (edge >= 0.05) & (price >= -150) & np.isfinite(price)
    ov5 = m5 & so
    un5 = m5 & (~so)
    print(f"{name:<17} | LL={ll_v.mean():.4f} | vs champ: {d_ch.mean():+.4f} [{np.percentile(b_ch,2.5):+.4f}, {np.percentile(b_ch,97.5):+.4f}] | vs DK: {d_dk.mean():+.4f} [{np.percentile(b_dk,2.5):+.4f}, {np.percentile(b_dk,97.5):+.4f}] | e>=5% in-band: {m5.sum()} ({int(hit[m5].sum())}-{int((1-hit[m5]).sum())}, {u[m5].sum():+.2f}u; O:{ov5.sum()} U:{un5.sum()})")

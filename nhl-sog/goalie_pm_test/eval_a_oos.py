"""Evaluation A walk-forward OOS: add goalie strength and +/- features on top of champion and DK no-vig (paper only)."""
import pandas as pd, numpy as np
from scipy.optimize import minimize
OUT = '/workspace/nhl-sog/goalie_pm_test'
L = pd.read_csv(f'{OUT}/lines_features.csv', dtype={'event': str}, low_memory=False)
L['y'] = (L.actual > L.line).astype(int)
lgt = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
L['lo_champ'] = lgt(L.p_model_over); L['lo_nv'] = lgt(L.nv_over)
# features, centered; missing -> 0 after centering (only sk_pm_season, 6 lines)
FE = {'csv': 'comb_sv_act', 'cgaa': 'comb_gaa_act', 'opp_sv': 'oppstarter_act_g_sv', 'own_sv': 'ownstarter_act_g_sv',
      'skpm10': 'sk_pm_l10', 'skpm_s': 'sk_pm_season', 'own_gd': 'own_team_gd_l10', 'opp_gd': 'opp_team_gd_season',
      'pace': 'comb_team_pace_season', 'csv_pre': 'comb_sv_pre'}
for k, c in FE.items():
    L[k] = L[c] - L[c].mean()
    L[k] = L[k].fillna(0.0)
L['pre_missing'] = L.comb_sv_pre.isna().astype(int)
L = L.sort_values(['gdate', 'event']).reset_index(drop=True)

def fit_logit(X, y, w):
    n, k = X.shape
    def f(b):
        p = 1 / (1 + np.exp(-(X @ b)))
        ll = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))) + 0.5 * w * np.sum(b[1:] ** 2)
        g = X.T @ (p - y); g[1:] += w * b[1:]
        return ll, g
    return minimize(f, np.zeros(k), jac=True, method='L-BFGS-B').x

G_ = ['csv', 'cgaa', 'opp_sv', 'own_sv']
P_ = ['skpm10', 'skpm_s', 'own_gd', 'opp_gd', 'pace']
MODELS = {
 'M1 champ recal': ['lo_champ'],
 'M2 champ + goalie': ['lo_champ'] + G_,
 'M3 champ + +/-': ['lo_champ'] + P_,
 'M4 champ + goalie + +/-': ['lo_champ'] + G_ + P_,
 'M7 champ + DK nv (free blend)': ['lo_champ', 'lo_nv'],
 'M8 champ + DK nv + goalie': ['lo_champ', 'lo_nv'] + G_,
 'M9 champ + DK nv + +/-': ['lo_champ', 'lo_nv'] + P_,
 'M10 champ + DK nv + goalie + +/-': ['lo_champ', 'lo_nv'] + G_ + P_,
 'M11 champ + DK nv + pregame combined SV% (+missing flag)': ['lo_champ', 'lo_nv', 'csv_pre', 'pre_missing'],
}
def walk(df, start):
    df = df.copy(); preds = {m: pd.Series(np.nan, index=df.index) for m in MODELS}; coefs = []
    blocks = []; cur = None
    for d in sorted(d for d in df.gdate.unique() if d >= start):
        wk = pd.Timestamp(str(d)).isocalendar()[:2]
        if wk != cur: blocks.append([]); cur = wk
        blocks[-1].append(d)
    for blk in blocks:
        tr = df[df.gdate < blk[0]]; te = df[df.gdate.isin(blk)]
        for m, fs in MODELS.items():
            b = fit_logit(np.c_[np.ones(len(tr)), tr[fs].values], tr.y.values, 1.0)
            preds[m].loc[te.index] = 1 / (1 + np.exp(-(np.c_[np.ones(len(te)), te[fs].values] @ b)))
            coefs.append(dict(model=m, block=blk[0], n_train=len(tr), **{f: v for f, v in zip(['intercept'] + fs, b)}))
    for m in MODELS: df['p_' + m] = preds[m]
    return df, pd.DataFrame(coefs)
ll_i = lambda y, p: -(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
br_i = lambda y, p: (y - p) ** 2

def leans(df, c):
    rows = []
    for side in ['OVER', 'UNDER']:
        p = df[c] if side == 'OVER' else 1 - df[c]
        nv = df.nv_over if side == 'OVER' else 1 - df.nv_over
        price = df.over if side == 'OVER' else df.under
        win = df.y if side == 'OVER' else 1 - df.y
        m = ((p - nv) >= 0.05) & (price >= -150)
        units = np.where(win == 1, np.where(price > 0, price / 100, 100 / -price), -1.0)
        rows.append(pd.DataFrame(dict(idx=df.index[m], event=df.event[m], side=side, win=win[m].values, units=units[m.values])))
    return pd.concat(rows)

rng = np.random.default_rng(11)
def gboot_mean_diff(ev, d, B=2000):
    g = pd.DataFrame(dict(e=ev, d=d)).groupby('e').d.agg(['sum', 'count'])
    idx = rng.integers(0, len(g), size=(B, len(g)))
    r = g['sum'].values[idx].sum(1) / g['count'].values[idx].sum(1)
    return np.percentile(r, [2.5, 97.5])
def roi_diff_ci(a, b, B=2000):
    # paired game bootstrap of ROI(a) - ROI(b); leans differ by model
    games = np.union1d(a.event.unique(), b.event.unique())
    ga = a.groupby('event').units.agg(['sum', 'count']).reindex(games, fill_value=0)
    gb = b.groupby('event').units.agg(['sum', 'count']).reindex(games, fill_value=0)
    idx = rng.integers(0, len(games), size=(B, len(games)))
    ra = ga['sum'].values[idx].sum(1) / np.maximum(ga['count'].values[idx].sum(1), 1)
    rb = gb['sum'].values[idx].sum(1) / np.maximum(gb['count'].values[idx].sum(1), 1)
    return np.percentile(ra - rb, [2.5, 97.5])
def roi_ci(a, B=2000):
    g = a.groupby('event').units.agg(['sum', 'count'])
    idx = rng.integers(0, len(g), size=(B, len(g)))
    return np.percentile(g['sum'].values[idx].sum(1) / g['count'].values[idx].sum(1), [2.5, 97.5])

A, co = walk(L, 20261101)
A = A[A.gdate >= 20261101].copy()
REF = {'frozen champion p_model': 'p_model_over', '25/75 audit blend': 'p_blend_audit_over', 'DK no-vig': 'nv_over'}
REF.update({m: 'p_' + m for m in MODELS})
rows = []; LN = {}
for name, c in REF.items():
    y = A.y.values; p = A[c].values
    s = leans(A, c); LN[name] = s
    lo, hi = roi_ci(s) if len(s) else (np.nan, np.nan)
    rows.append(dict(model=name, lines=len(A), games=A.event.nunique(), logloss=ll_i(y, p).mean(), brier=br_i(y, p).mean(),
                     lean_sides=len(s), lean_games=s.event.nunique(), lean_W=int(s.win.sum()), lean_L=int(len(s) - s.win.sum()),
                     lean_hit=s.win.mean() if len(s) else np.nan, lean_units=s.units.sum(), lean_roi=s.units.mean() if len(s) else np.nan,
                     lean_roi_lo=lo, lean_roi_hi=hi))
R = pd.DataFrame(rows)
# deltas vs references
dl = []
for name, c in REF.items():
    for ref in ['frozen champion p_model', '25/75 audit blend', 'M7 champ + DK nv (free blend)', 'M1 champ recal']:
        if name == ref: continue
        d_ll = ll_i(A.y.values, A[c].values) - ll_i(A.y.values, A[REF[ref]].values)
        d_br = br_i(A.y.values, A[c].values) - br_i(A.y.values, A[REF[ref]].values)
        a = gboot_mean_diff(A.event.values, d_ll); b = gboot_mean_diff(A.event.values, d_br)
        r_ = dict(model=name, ref=ref, d_logloss=d_ll.mean(), d_ll_lo=a[0], d_ll_hi=a[1], d_brier=d_br.mean(), d_br_lo=b[0], d_br_hi=b[1])
        if len(LN[name]) and len(LN[ref]):
            rc = roi_diff_ci(LN[name], LN[ref]); r_.update(d_lean_roi=LN[name].units.mean() - LN[ref].units.mean(), d_roi_lo=rc[0], d_roi_hi=rc[1])
        dl.append(r_)
D = pd.DataFrame(dl)
R.to_csv(f'{OUT}/eval_a_oos_results.csv', index=False); D.to_csv(f'{OUT}/eval_a_oos_deltas.csv', index=False)
co.to_csv(f'{OUT}/eval_a_oos_coefs.csv', index=False); A.to_csv(f'{OUT}/eval_a_oos_preds.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
print(R.round(5).to_string(index=False))
print(D[D.ref.isin(['frozen champion p_model', '25/75 audit blend', 'M7 champ + DK nv (free blend)'])].round(5).to_string(index=False))
print(co[co.model.isin(['M10 champ + DK nv + goalie + +/-', 'M4 champ + goalie + +/-'])].round(3).to_string(index=False))

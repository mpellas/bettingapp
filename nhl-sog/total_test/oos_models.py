"""Walk-forward out-of-sample test: add book game total (and steam) on top of the frozen champion probability.
Paper only. Reads total_test/lines.csv; writes total_test/oos_*.csv."""
import pandas as pd, numpy as np
from scipy.stats import norm
from scipy.optimize import minimize
OUT = '/workspace/nhl-sog/total_test'
L = pd.read_csv(f'{OUT}/lines.csv', low_memory=False, dtype={'event': str})
L['y'] = (L.actual > L.line).astype(int)
SDG = 2.36
imp = lambda line, nv: line + SDG * norm.ppf(np.clip(nv, 0.01, 0.99))
L['imp_open'] = imp(L.open_line, L.open_nv_over)
L['imp_pt'] = imp(L.pt_line, L.pt_nv_over)
L['steam'] = np.where(L.has_d, L.imp_pt - L.imp_open, 0.0)
L['has_d_i'] = L.has_d.astype(int)
lgt = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
L['lo_champ'] = lgt(L.p_model_over); L['lo_nv'] = lgt(L.nv_over); L['lo_cal'] = lgt(L.p_cal_over)
L['tot_c'] = L.imp_pt - 6.25
L['totline_c'] = L.pt_line - 6.0
L['totnv_c'] = L.pt_nv_over - 0.5
L = L.sort_values(['gdate', 'event']).reset_index(drop=True)

def fit_logit(X, y, w_pen, free_intercept=True):
    # X includes intercept column at 0 if free_intercept
    n, k = X.shape
    def f(b):
        z = X @ b; p = 1 / (1 + np.exp(-z))
        ll = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
        pen = 0.5 * w_pen * np.sum(b[1:] ** 2) if free_intercept else 0.5 * w_pen * np.sum(b ** 2)
        g = X.T @ (p - y)
        if free_intercept: g[1:] += w_pen * b[1:]
        else: g += w_pen * b
        return ll + pen, g
    r = minimize(f, np.zeros(k), jac=True, method='L-BFGS-B')
    return r.x

def predict(X, b): return 1 / (1 + np.exp(-(X @ b)))

MODELS = {
    'M1 champ recal (logit champ + intercept)': ['lo_champ'],
    'M2 champ + pick-time implied total': ['lo_champ', 'tot_c'],
    'M3 champ + total line + total juice': ['lo_champ', 'totline_c', 'totnv_c'],
    'M4 champ + implied total + steam': ['lo_champ', 'tot_c', 'steam'],
    'M5 DK nv recal': ['lo_nv'],
    'M6 DK nv + implied total + steam': ['lo_nv', 'tot_c', 'steam'],
    'M7 champ + DK nv (free blend)': ['lo_champ', 'lo_nv'],
    'M8 champ + DK nv + implied total + steam': ['lo_champ', 'lo_nv', 'tot_c', 'steam'],
}
PEN = 1.0

def walk(df, models, start_date, refit='week'):
    df = df.copy(); dates = sorted(df.gdate.unique())
    test_dates = [d for d in dates if d >= start_date]
    preds = {m: pd.Series(np.nan, index=df.index) for m in models}
    coefs = {m: [] for m in models}
    # blocks: by ISO week
    blocks = []; cur = None
    for d in test_dates:
        wk = pd.Timestamp(str(d)).isocalendar()[:2]
        if wk != cur: blocks.append([]); cur = wk
        blocks[-1].append(d)
    for blk in blocks:
        tr = df[df.gdate < blk[0]]; te = df[df.gdate.isin(blk)]
        for m, feats in models.items():
            X = np.c_[np.ones(len(tr)), tr[feats].values]
            b = fit_logit(X, tr.y.values, PEN)
            Xt = np.c_[np.ones(len(te)), te[feats].values]
            preds[m].loc[te.index] = predict(Xt, b)
            coefs[m].append((blk[0], len(tr)) + tuple(np.round(b, 4)))
    for m in models: df['p_' + m] = preds[m]
    return df, coefs

def ll(y, p):
    p = np.clip(p, 1e-12, 1 - 1e-12); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
def brier(y, p): return np.mean((y - p) ** 2)

def side_eval(df, pcol):
    """champion-lean rule on this probability: p_side - nv_side >= 0.05 and DK price >= -150."""
    rows = []
    for side in ['OVER', 'UNDER']:
        if side == 'OVER':
            p = df[pcol]; nv = df.nv_over; price = df.over; win = df.y
        else:
            p = 1 - df[pcol]; nv = 1 - df.nv_over; price = df.under; win = 1 - df.y
        m = ((p - nv) >= 0.05) & (price >= -150)
        units = np.where(win == 1, np.where(price > 0, price / 100, 100 / -price), -1.0)
        rows.append(pd.DataFrame(dict(event=df.event[m], side=side, win=win[m], units=units[m], price=price[m])))
    return pd.concat(rows)

def summarize(df, cols, label):
    out = []
    for name, c in cols.items():
        y = df.y.values; p = df[c].values
        s = side_eval(df, c)
        out.append(dict(period=label, model=name, lines=len(df), games=df.event.nunique(), logloss=ll(y, p), brier=brier(y, p),
                        lean_sides=len(s), lean_games=s.event.nunique(), lean_W=int(s.win.sum()), lean_L=int(len(s) - s.win.sum()),
                        lean_hit=s.win.mean() if len(s) else np.nan, lean_units=s.units.sum(), lean_roi=s.units.mean() if len(s) else np.nan))
    return pd.DataFrame(out)

results = []; allcoefs = []
# Period A: full season, OOS from Nov 1 (training from Oct 11)
A, cA = walk(L, MODELS, 20261101)
A = A[A.gdate >= 20261101]
colsA = {'frozen champion p_model': 'p_model_over', '25/75 audit blend': 'p_blend_audit_over', 'DK no-vig': 'nv_over'}
colsA.update({m: 'p_' + m for m in MODELS})
results.append(summarize(A, colsA, 'A: all games, OOS Nov 1-Dec 20'))
for m, v in cA.items():
    for row in v: allcoefs.append((('A'), m) + row)
# Period B: games with D-pass totals (steam known at pick time), OOS from Dec 1
Ld = L[L.has_d].copy()
B, cB = walk(Ld, MODELS, 20261201)
B = B[B.gdate >= 20261201]
results.append(summarize(B, colsA, 'B: D-pass-total games, OOS Dec 1-Dec 20'))
for m, v in cB.items():
    for row in v: allcoefs.append((('B'), m) + row)
R = pd.concat(results)
R.to_csv(f'{OUT}/oos_results.csv', index=False)
pd.DataFrame(allcoefs).to_csv(f'{OUT}/oos_coefs.csv', index=False)
A.to_csv(f'{OUT}/oos_preds_A.csv', index=False); B.to_csv(f'{OUT}/oos_preds_B.csv', index=False)
for _, r in R.iterrows():
    print(f"{r.period[:1]} {r.model:42s} lines={r.lines} ll={r.logloss:.5f} brier={r.brier:.5f} | leans {r.lean_W}-{r.lean_L} ({r.lean_sides}) hit={r.lean_hit:.3f} u={r.lean_units:+.2f} roi={r.lean_roi:+.3f}")
print('coefs (period, model, block start, n train, ...)')
for c in allcoefs:
    if c[1] in ('M2 champ + pick-time implied total', 'M4 champ + implied total + steam', 'M8 champ + DK nv + implied total + steam', 'M6 DK nv + implied total + steam'):
        print(c)

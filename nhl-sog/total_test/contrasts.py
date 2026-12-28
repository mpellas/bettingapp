"""Game-clustered bootstrap contrasts for the user's hypotheses."""
import pandas as pd, numpy as np
SD = pd.read_csv('sides_features.csv', low_memory=False, dtype={'event': str})
rng = np.random.default_rng(5)
def diff(a, b, col, B=3000):
    def agg(x):
        return x.groupby('event')[col].agg(['sum', 'size'])
    ta, tb = agg(a), agg(b)
    obs = a[col].mean() - b[col].mean(); vals = []
    for _ in range(B):
        ka = rng.choice(len(ta), len(ta)); kb = rng.choice(len(tb), len(tb))
        vals.append(ta['sum'].values[ka].sum() / ta['size'].values[ka].sum() - tb['sum'].values[kb].sum() / tb['size'].values[kb].sum())
    return obs, *np.percentile(vals, [2.5, 97.5])
SD['rdk'] = SD.win - SD.nv
subs = {'ALL': SD, 'lean': SD[SD.champ_lean], '5of7': SD[SD.five7], '5of7band': SD[SD.five7_inband]}
out = []
for sn, S in subs.items():
    for side in ['UNDER', 'OVER']:
        x = S[S.side == side]
        for col in ['units', 'rdk']:
            o, lo, hi = diff(x[x.b_pt == '>=6.5'], x[x.b_pt == '<=5.5'], col)
            out.append(dict(subset=sn, side=side, contrast='pick-time total >=6.5 minus <=5.5', metric='ROI' if col == 'units' else 'resid vs DK nv', diff=o, lo=lo, hi=hi, n_hi=(x.b_pt == '>=6.5').sum(), n_lo=(x.b_pt == '<=5.5').sum()))
            xd = x[x.has_d]
            o, lo, hi = diff(xd[xd.steam_cat == 'toward Over'], xd[xd.steam_cat != 'toward Over'], col)
            out.append(dict(subset=sn, side=side, contrast='steam toward Over minus other (D games)', metric='ROI' if col == 'units' else 'resid vs DK nv', diff=o, lo=lo, hi=hi, n_hi=(xd.steam_cat == 'toward Over').sum(), n_lo=(xd.steam_cat != 'toward Over').sum()))
R = pd.DataFrame(out); R.to_csv('contrasts.csv', index=False)
for _, r in R.iterrows():
    print(f"{r.subset:8s} {r.side:5s} {r.contrast:42s} {r.metric:15s} {r['diff']:+.3f} [{r.lo:+.3f},{r.hi:+.3f}] n {r.n_hi}/{r.n_lo}")

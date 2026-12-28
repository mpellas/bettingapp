import pandas as pd, numpy as np
OUT = '/workspace/nhl-sog/total_test'
rng = np.random.default_rng(11)
def llv(y, p):
    p = np.clip(p, 1e-12, 1 - 1e-12); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def boot_diff(df, a, b, B=2000):
    d = llv(df.y.values, df[a].values) - llv(df.y.values, df[b].values)
    t = pd.DataFrame(dict(event=df.event.values, d=d)).groupby('event').d.agg(['sum', 'size'])
    obs = d.mean(); vals = []
    idx = np.arange(len(t))
    for _ in range(B):
        s = rng.choice(idx, len(idx)); vals.append(t['sum'].values[s].sum() / t['size'].values[s].sum())
    return obs, *np.percentile(vals, [2.5, 97.5])
def lean_rows(df, c):
    rows = []
    for side in ['OVER', 'UNDER']:
        p = df[c] if side == 'OVER' else 1 - df[c]
        nv = df.nv_over if side == 'OVER' else 1 - df.nv_over
        price = df['over'] if side == 'OVER' else df['under']
        win = df['y'] if side == 'OVER' else 1 - df['y']
        m = (((p - nv) >= 0.05) & (price >= -150)).values
        units = np.where(win == 1, np.where(price > 0, price / 100, 100 / -price), -1.0)
        rows.append(pd.DataFrame(dict(event=df.event.values[m], gdate=df.gdate.values[m], player=df.player.values[m], line=df.line.values[m], side=side,
                                      win=np.asarray(win)[m], units=np.asarray(units)[m], price=np.asarray(price)[m], steam=df.steam.values[m], pt_line=df.pt_line.values[m])))
    return pd.concat(rows)

def boot_roi(s, B=2000):
    t = s.groupby('event').units.agg(['sum', 'size'])
    vals = []
    for _ in range(B):
        k = rng.choice(len(t), len(t)); vals.append(t['sum'].values[k].sum() / t['size'].values[k].sum())
    return np.percentile(vals, [2.5, 97.5])
for tag, start in [('A', None), ('B', None)]:
    df = pd.read_csv(f'{OUT}/oos_preds_{tag}.csv', low_memory=False, dtype={'event': str})
    print('=====', tag, 'lines', len(df), 'games', df.event.nunique(), df.gdate.min(), df.gdate.max())
    pairs = [('p_M2 champ + pick-time implied total', 'p_M1 champ recal (logit champ + intercept)'),
             ('p_M4 champ + implied total + steam', 'p_M1 champ recal (logit champ + intercept)'),
             ('p_M8 champ + DK nv + implied total + steam', 'p_M7 champ + DK nv (free blend)'),
             ('p_M6 DK nv + implied total + steam', 'p_M5 DK nv recal'),
             ('p_M1 champ recal (logit champ + intercept)', 'p_model_over'),
             ('p_blend_audit_over', 'p_model_over'),
             ('p_M7 champ + DK nv (free blend)', 'p_blend_audit_over')]
    for a, b in pairs:
        o, lo, hi = boot_diff(df, a, b)
        print(f'  logloss {a[2:]} minus {b[2:]}: {o:+.5f} [{lo:+.5f}, {hi:+.5f}]')
    for c in ['p_model_over', 'p_M1 champ recal (logit champ + intercept)', 'p_M7 champ + DK nv (free blend)', 'p_M8 champ + DK nv + implied total + steam', 'p_M4 champ + implied total + steam']:
        s = lean_rows(df, c)
        if len(s) == 0: continue
        lo, hi = boot_roi(s)
        by = s.groupby('side').agg(n=('win', 'size'), W=('win', 'sum'), u=('units', 'sum'))
        print(f'  leans {c[2:]}: {int(s.win.sum())}-{int(len(s)-s.win.sum())} n={len(s)} units={s.units.sum():+.2f} roi={s.units.mean():+.3f} [{lo:+.3f},{hi:+.3f}] by side: ' + '; '.join(f'{k} {int(v.W)}-{int(v.n-v.W)} {v.u:+.2f}u' for k, v in by.iterrows()))
        if 'M8' in c:
            s['mon'] = s.gdate.astype(str).str[:6]
            print('    M8 leans by month:', s.groupby('mon').agg(n=('win','size'), W=('win','sum'), u=('units','sum')).round(2).to_dict('index'))
            s['st'] = np.where(s.steam > 0.1, 'toward Over', np.where(s.steam < -0.1, 'toward Under', 'flat/none'))
            print('    M8 leans by steam:', s.groupby(['st','side']).agg(n=('win','size'), W=('win','sum'), u=('units','sum')).round(2).to_dict('index'))
            s.to_csv(f'{OUT}/oos_M8_leans_{tag}.csv', index=False)

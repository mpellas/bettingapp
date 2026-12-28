"""Evaluation B: do combined starting-goalie strength and team +/- predict game Over/Under vs the DK total? (paper only)"""
import pandas as pd, numpy as np, sys
from scipy.optimize import minimize
OUT = '/workspace/nhl-sog/goalie_pm_test'
G = pd.read_csv(f'{OUT}/games_features_all.csv')
GT = pd.read_csv('/workspace/nhl-sog/total_test/games_totals.csv', dtype={'event': str})
imp = lambda a: np.where(a > 0, 100 / (a + 100), -a / (-a + 100))
def units_at(price, win, push):
    u = np.where(win, np.where(price > 0, price / 100, 100 / -price), -1.0)
    return np.where(push, 0.0, u)
rng = np.random.default_rng(5)
def ci_mean(x, B=2000):
    x = np.asarray(x, float); idx = rng.integers(0, len(x), size=(B, len(x)))
    return np.percentile(x[idx].mean(1), [2.5, 97.5])

# ---------- 2026-27 graded games ----------
PRE = pd.read_csv(f'{OUT}/starters_pregame.csv')[['gameId', 'comb_sv_pre', 'comb_gaa_pre']].drop_duplicates('gameId')
A = GT.merge(G, on='gameId', how='left').merge(PRE, on='gameId', how='left')
print('2026 games', len(A), 'missing features', A.comb_sv_act.isna().sum(), 'dates', A.gdate.min(), A.gdate.max())
A['push_open'] = A.total_goals == A.open_line
A['over_open'] = A.total_goals > A.open_line
A['pt_push'] = A.total_goals == A.pt_line
FEATS = {'comb_sv_act': 'combined starter SV% (actual starters, prior)', 'comb_gaa_act': 'combined starter GAA (actual starters, prior)',
         'comb_sv_l10_act': 'combined starter SV% last 10 starts (actual)', 'comb_sv_pre': 'combined starter SV% (pregame DK-listed)',
         'comb_team_pace_season': 'combined team GF+GA per game, season', 'comb_team_pace_l10': 'combined team GF+GA per game, last 10',
         'comb_team_ga_season': 'combined team GA per game, season', 'abs_gd_diff_season': 'abs team GD difference, season'}
rows = []
for f, lab in FEATS.items():
    q = A[f].quantile([1/3, 2/3]).values
    A['b_' + f] = np.where(A[f].isna(), 'missing', np.where(A[f] <= q[0], 'low', np.where(A[f] <= q[1], 'mid', 'high')))
    for b in ['low', 'mid', 'high']:
        x = A[(A['b_' + f] == b) & ~A.push_open]
        if not len(x): continue
        uo = units_at(x.open_over.values, x.over_open.values, np.zeros(len(x), bool))
        uu = units_at(x.open_under.values, ~x.over_open.values, np.zeros(len(x), bool))
        lo_o, hi_o = ci_mean(uo); lo_u, hi_u = ci_mean(uu)
        rows.append(dict(sample='2026-27 graded games, DK open total', feature=f, label=lab, bucket=b, games=len(x), overs=int(x.over_open.sum()),
                         unders=int((~x.over_open).sum()), over_rate=x.over_open.mean(), mean_total_goals=x.total_goals.mean(), mean_line=x.open_line.mean(),
                         over_roi=uo.mean(), over_roi_lo=lo_o, over_roi_hi=hi_o, under_roi=uu.mean(), under_roi_lo=lo_u, under_roi_hi=hi_u,
                         tercile_lo=q[0], tercile_hi=q[1]))
R26 = pd.DataFrame(rows)
# baseline
x = A[~A.push_open]
print('baseline open: overs', int(x.over_open.sum()), 'unders', int((~x.over_open).sum()), 'pushes', int(A.push_open.sum()),
      'over ROI', units_at(x.open_over.values, x.over_open.values, np.zeros(len(x), bool)).mean().round(4),
      'under ROI', units_at(x.open_under.values, ~x.over_open.values, np.zeros(len(x), bool)).mean().round(4))
print('open line dist', A.open_line.value_counts().to_dict())

# ---------- 2025-26 history ----------
sys.path.insert(0, '/workspace/tester1-review/shot_attempts_20261109')
import teams as TM
T = pd.read_csv('/workspace/nhl-sog/cache_t1/espn_totals.csv', dtype={'event': str})
T = T[T['mode'] == 's2025'].copy()
T['home'] = [TM.T.get(TM.home_of(x), (None,))[0] for x in T.game]
T['gdate'] = (pd.to_datetime(T.start_utc, utc=True) - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
H = G[G.season == 20252026].copy(); H['gdate'] = pd.to_datetime(H.gameDate).dt.strftime('%Y-%m-%d')
print('hist totals', len(T), 'dup', T.duplicated(['home', 'gdate']).sum(), 'hist games', len(H), 'dup', H.duplicated(['home', 'gdate']).sum())
T = T.drop_duplicates(['home', 'gdate']); H = H.drop_duplicates(['home', 'gdate'])
Hh = H.merge(T[['home', 'gdate', 'open_total', 'close_total', 'provider']], on=['home', 'gdate'], how='left')
print('hist matched open', Hh.open_total.notna().sum())
# unmatched: check date offset +-1
Hh = Hh[Hh.open_total.notna()].copy()
rows = []
for f, lab in FEATS.items():
    if f == 'comb_sv_pre': continue
    q = Hh[f].quantile([1/3, 2/3]).values
    Hh['b_' + f] = np.where(Hh[f].isna(), 'missing', np.where(Hh[f] <= q[0], 'low', np.where(Hh[f] <= q[1], 'mid', 'high')))
    for b in ['low', 'mid', 'high']:
        x = Hh[(Hh['b_' + f] == b) & (Hh.total_goals != Hh.open_total)]
        if not len(x): continue
        ov = x.total_goals > x.open_total
        uo = np.where(ov, 100 / 110, -1.0); uu = np.where(~ov, 100 / 110, -1.0)
        lo_o, hi_o = ci_mean(uo); lo_u, hi_u = ci_mean(uu)
        rows.append(dict(sample='2025-26 history, DK/ESPN open total, ROI at assumed -110 (no juice stored)', feature=f, label=lab, bucket=b, games=len(x),
                         overs=int(ov.sum()), unders=int((~ov).sum()), over_rate=ov.mean(), mean_total_goals=x.total_goals.mean(), mean_line=x.open_total.mean(),
                         over_roi=uo.mean(), over_roi_lo=lo_o, over_roi_hi=hi_o, under_roi=uu.mean(), under_roi_lo=lo_u, under_roi_hi=hi_u, tercile_lo=q[0], tercile_hi=q[1]))
RH = pd.DataFrame(rows)
x = Hh[Hh.total_goals != Hh.open_total]; ov = x.total_goals > x.open_total
print('hist baseline: games', len(Hh), 'overs', int(ov.sum()), 'unders', int((~ov).sum()), 'pushes', int((Hh.total_goals == Hh.open_total).sum()), 'providers', Hh.provider.value_counts().to_dict())
R = pd.concat([R26, RH]); R.to_csv(f'{OUT}/eval_b_buckets.csv', index=False)

# ---------- correlations / walk-forward logistic on game over ----------
def fit(X, y, w=1.0):
    def f(b):
        p = 1 / (1 + np.exp(-(X @ b)))
        ll = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))) + 0.5 * w * np.sum(b[1:] ** 2)
        g = X.T @ (p - y); g[1:] += w * b[1:]
        return ll, g
    return minimize(f, np.zeros(X.shape[1]), jac=True, method='L-BFGS-B').x
ll_i = lambda y, p: -(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
def boot_d(d, B=2000):
    d = np.asarray(d); idx = rng.integers(0, len(d), size=(B, len(d))); return np.percentile(d[idx].mean(1), [2.5, 97.5])

res = []
# 2025-26: monthly walk-forward from Dec 2025, features + line
Hh['y'] = (Hh.total_goals > Hh.open_total).astype(int)
Hh = Hh[Hh.total_goals != Hh.open_total].sort_values('gdate').reset_index(drop=True)
Hh['month'] = Hh.gdate.str[:7]
GM = {
 'G0 intercept only': [],
 'G1 open total line': ['open_total'],
 'G2 line + combined starter SV% + GAA': ['open_total', 'comb_sv_act', 'comb_gaa_act'],
 'G3 line + combined team pace (season, l10)': ['open_total', 'comb_team_pace_season', 'comb_team_pace_l10'],
 'G4 line + goalie + pace': ['open_total', 'comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season', 'comb_team_pace_l10'],
}
for m in GM: Hh['p_' + m] = np.nan
for mo in sorted(Hh.month.unique()):
    if mo < '2025-12': continue
    tr = Hh[Hh.month < mo]; te = Hh[Hh.month == mo]
    for m, fs in GM.items():
        mu = tr[fs].mean() if fs else None; sd = tr[fs].std() if fs else None
        Xtr = np.c_[np.ones(len(tr)), ((tr[fs] - mu) / sd).fillna(0).values] if fs else np.ones((len(tr), 1))
        Xte = np.c_[np.ones(len(te)), ((te[fs] - mu) / sd).fillna(0).values] if fs else np.ones((len(te), 1))
        b = fit(Xtr, tr.y.values)
        Hh.loc[te.index, 'p_' + m] = 1 / (1 + np.exp(-(Xte @ b)))
E = Hh[Hh['p_G0 intercept only'].notna()]
for m in GM:
    p = E['p_' + m].values; y = E.y.values
    # bet rule: p_over > 0.5238 (break-even at -110) -> over; p_over < 0.4762 -> under
    bet_o = p > 0.5238; bet_u = p < 1 - 0.5238
    u = np.r_[np.where(y[bet_o] == 1, 100/110, -1.0), np.where(y[bet_u] == 0, 100/110, -1.0)]
    w = int((y[bet_o] == 1).sum() + (y[bet_u] == 0).sum())
    d = ll_i(y, p) - ll_i(y, E['p_G1 open total line'].values); c = boot_d(d)
    res.append(dict(sample='2025-26 OOS Dec 2025-Apr 2026', model=m, games=len(E), logloss=ll_i(y, p).mean(), brier=np.mean((y - p) ** 2),
                    d_ll_vs_line=d.mean(), d_ll_lo=c[0], d_ll_hi=c[1], bets=len(u), bet_W=w, bet_L=len(u) - w, bet_roi=u.mean() if len(u) else np.nan))
# 2026-27: weekly walk-forward from Nov 1 using market no-vig as offset baseline
A['y'] = A.over_open.astype(int)
A2 = A[~A.push_open].sort_values('gdate').reset_index(drop=True)
lgt = lambda p: np.log(p / (1 - p))
A2['lo_nv'] = lgt(A2.open_nv_over.clip(0.01, 0.99))
GM2 = {
 'H0 DK open no-vig (as is)': None,
 'H1 DK nv recal': ['lo_nv'],
 'H2 DK nv + combined starter SV% + GAA': ['lo_nv', 'comb_sv_act', 'comb_gaa_act'],
 'H3 DK nv + combined team pace (season, l10)': ['lo_nv', 'comb_team_pace_season', 'comb_team_pace_l10'],
 'H4 DK nv + goalie + pace': ['lo_nv', 'comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season', 'comb_team_pace_l10'],
}
for m in GM2: A2['p_' + m] = np.nan
A2['wk'] = pd.to_datetime(A2.gdate.astype(str)).dt.strftime('%G-%V')
for wk in sorted(A2.wk.unique()):
    te = A2[A2.wk == wk]
    if te.gdate.min() < 20261101: continue
    tr = A2[A2.gdate < te.gdate.min()]
    for m, fs in GM2.items():
        if fs is None:
            A2.loc[te.index, 'p_' + m] = te.open_nv_over.values; continue
        mu = tr[fs].mean(); sd = tr[fs].std().replace(0, 1)
        Z = lambda d: np.c_[np.ones(len(d)), ((d[fs] - mu) / sd).fillna(0).values]
        b = fit(Z(tr), tr.y.values)
        A2.loc[te.index, 'p_' + m] = 1 / (1 + np.exp(-(Z(te) @ b)))
E = A2[A2['p_H1 DK nv recal'].notna()]
for m in GM2:
    p = E['p_' + m].values; y = E.y.values
    eo = 1 / imp(E.open_over.values) * p - 1  # EV per unit of over
    eu = 1 / imp(E.open_under.values) * (1 - p) - 1
    bet_o = (eo > 0.02) & (eo >= eu); bet_u = (eu > 0.02) & ~bet_o
    uo = units_at(E.open_over.values, y == 1, np.zeros(len(E), bool)); uu = units_at(E.open_under.values, y == 0, np.zeros(len(E), bool))
    u = np.r_[uo[bet_o], uu[bet_u]]; w = int((uo[bet_o] > 0).sum() + (uu[bet_u] > 0).sum())
    d = ll_i(y, p) - ll_i(y, E['p_H0 DK open no-vig (as is)'].values); c = boot_d(d)
    res.append(dict(sample='2026-27 OOS Nov 1-Dec 20', model=m, games=len(E), logloss=ll_i(y, p).mean(), brier=np.mean((y - p) ** 2),
                    d_ll_vs_line=d.mean(), d_ll_lo=c[0], d_ll_hi=c[1], bets=len(u), bet_W=w, bet_L=len(u) - w, bet_roi=u.mean() if len(u) else np.nan))
RS = pd.DataFrame(res); RS.to_csv(f'{OUT}/eval_b_oos.csv', index=False)
A.to_csv(f'{OUT}/eval_b_games_2026.csv', index=False); Hh.to_csv(f'{OUT}/eval_b_games_2025.csv', index=False)
pd.set_option('display.width', 260); pd.set_option('display.max_rows', 500)
print(R[['sample', 'feature', 'bucket', 'games', 'overs', 'unders', 'over_rate', 'mean_total_goals', 'mean_line', 'over_roi', 'over_roi_lo', 'over_roi_hi', 'under_roi', 'under_roi_lo', 'under_roi_hi']].round(3).to_string(index=False))
print(RS.round(4).to_string(index=False))
# correlations with goals minus line
for nm, D, line in [('2026', A, 'open_line'), ('2025', Hh, 'open_total')]:
    D = D.copy(); D['resid'] = D.total_goals - D[line]
    print(nm, {f: round(D[[f, 'resid']].corr().iloc[0, 1], 3) for f in FEATS if f in D and D[f].notna().sum() > 10})

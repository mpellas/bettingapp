"""Extra checks for Evaluation B: pooled 2025-26 + 2026-27 buckets, DK-only 2025-26, decision-time totals, STL@FLA illustration."""
import pandas as pd, numpy as np
OUT = '/workspace/nhl-sog/goalie_pm_test'
A = pd.read_csv(f'{OUT}/eval_b_games_2026.csv', dtype={'event': str}); H = pd.read_csv(f'{OUT}/eval_b_games_2025.csv')
rng = np.random.default_rng(9)
def ci(x, B=4000):
    x = np.asarray(x, float); i = rng.integers(0, len(x), size=(B, len(x))); return np.percentile(x[i].mean(1), [2.5, 97.5])
def diffci(a, b, B=4000):
    a = np.asarray(a, float); b = np.asarray(b, float)
    return np.percentile(a[rng.integers(0, len(a), (B, len(a)))].mean(1) - b[rng.integers(0, len(b), (B, len(b)))].mean(1), [2.5, 97.5])
imp = lambda a: np.where(a > 0, 100 / (a + 100), -a / (-a + 100))
rows = []
# pooled: 2026 actual opening juice; 2025 assumed -110
A['uo'] = np.where(A.over_open, np.where(A.open_over > 0, A.open_over / 100, 100 / -A.open_over), -1.0)
A['uu'] = np.where(~A.over_open, np.where(A.open_under > 0, A.open_under / 100, 100 / -A.open_under), -1.0)
H['uo'] = np.where(H.y == 1, 100 / 110, -1.0); H['uu'] = np.where(H.y == 0, 100 / 110, -1.0)
A['provider'] = 'DraftKings'; A['src'] = '2026'; H['src'] = '2025'; H['over_open'] = H.y == 1
cols = ['src', 'comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season', 'over_open', 'uo', 'uu', 'provider']
P = pd.concat([A[cols], H[cols[:-1] + ['provider']].rename(columns={})], ignore_index=True)
samples = {'pooled 2025-26 + 2026-27': P, '2025-26 DK provider only': P[(P.src == '2025') & (P.provider == 'DraftKings')],
           '2025-26 all': P[P.src == '2025'], '2026-27': P[P.src == '2026']}
for sn, D in samples.items():
    for f in ['comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season']:
        q = D[f].quantile([1/3, 2/3]).values
        b = np.where(D[f] <= q[0], 'low', np.where(D[f] <= q[1], 'mid', 'high'))
        lo = D[b == 'low']; hi = D[b == 'high']
        d, (dl, dh) = lo.over_open.mean() - hi.over_open.mean(), diffci(lo.over_open, hi.over_open)
        rl, rh = ci(lo.uo)
        rows.append(dict(sample=sn, feature=f, n_low=len(lo), n_high=len(hi), over_rate_low=lo.over_open.mean(), over_rate_high=hi.over_open.mean(),
                         over_rate_low_minus_high=d, diff_lo=dl, diff_hi=dh, over_roi_low=lo.uo.mean(), over_roi_low_lo=rl, over_roi_low_hi=rh,
                         under_roi_high=hi.uu.mean()))
# decision-time total (D-pass if captured else open) for 2026
A['ypt'] = np.where(A.total_goals > A.pt_line, 1, np.where(A.total_goals < A.pt_line, 0, np.nan))
A['uo_pt'] = np.where(A.ypt == 1, np.where(np.where(A.has_d, A.d_over, A.open_over) > 0, np.where(A.has_d, A.d_over, A.open_over) / 100, 100 / -np.where(A.has_d, A.d_over, A.open_over)), -1.0)
D = A[A.ypt.notna()]
for f in ['comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season']:
    q = D[f].quantile([1/3, 2/3]).values
    b = np.where(D[f] <= q[0], 'low', np.where(D[f] <= q[1], 'mid', 'high'))
    lo = D[b == 'low']; hi = D[b == 'high']
    dl, dh = diffci(lo.ypt, hi.ypt); rl, rh = ci(lo.uo_pt)
    rows.append(dict(sample='2026-27 pick-time total (D-pass if captured, else open)', feature=f, n_low=len(lo), n_high=len(hi), over_rate_low=lo.ypt.mean(),
                     over_rate_high=hi.ypt.mean(), over_rate_low_minus_high=lo.ypt.mean() - hi.ypt.mean(), diff_lo=dl, diff_hi=dh,
                     over_roi_low=lo.uo_pt.mean(), over_roi_low_lo=rl, over_roi_low_hi=rh))
R = pd.DataFrame(rows); R.to_csv(f'{OUT}/eval_b_contrasts.csv', index=False)
pd.set_option('display.width', 250); print(R.round(3).to_string(index=False))
# STL @ FLA Dec 21 illustration
G = pd.read_csv(f'{OUT}/games_features_all.csv')
x = G[(G.gameDate == '2026-12-21') & (G.home == 'FLA') & (G.away == 'STL')]
c = ['gameId', 'away', 'home', 'away_goals', 'home_goals', 'away_act_actual_name', 'home_act_actual_name', 'away_act_g_sv', 'home_act_g_sv', 'comb_sv_act',
     'away_act_g_gaa', 'home_act_g_gaa', 'comb_gaa_act', 'comb_team_pace_season', 'away_team_gd_season', 'home_team_gd_season']
print(x[c].T.to_string())
for col in ['comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season']:
    ref = G[(G.season == 20262027) & (G.gameDate < '2026-12-21')][col]
    print(col, 'percentile among 2026-27 games before Dec 21:', round((ref < x[col].iloc[0]).mean(), 3), 'season median', round(ref.median(), 4))

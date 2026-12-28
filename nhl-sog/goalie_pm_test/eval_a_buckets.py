"""Evaluation A buckets: NHL SOG prop sides by combined goalie strength and +/- buckets (paper only)."""
import pandas as pd, numpy as np
OUT = '/workspace/nhl-sog/goalie_pm_test'
S = pd.read_csv('/workspace/nhl-sog/total_test/sides.csv', low_memory=False, dtype={'event': str})
F = pd.read_csv(f'{OUT}/lines_features.csv', dtype={'event': str}, low_memory=False)
feat = ['comb_sv_act', 'comb_gaa_act', 'comb_sv_l10_act', 'comb_sv_pre', 'comb_gaa_pre',
        'oppstarter_act_g_sv', 'ownstarter_act_g_sv', 'oppstarter_act_g_gaa', 'ownstarter_act_g_gaa',
        'sk_pm_l10', 'sk_pm_season', 'own_team_gd_season', 'opp_team_gd_season', 'own_team_gd_l10', 'opp_team_gd_l10',
        'comb_team_pace_season', 'comb_team_pace_l10', 'comb_team_ga_season']
F = F[['event', 'nhl_id', 'line'] + feat].drop_duplicates(['event', 'nhl_id', 'line'])
S = S.merge(F, on=['event', 'nhl_id', 'line'], how='left')
assert len(S) == 12258
S['push'] = S.actual == S.line
print('pushes', S.push.sum(), 'price missing', S.price.isna().sum(), 'in_band', S.in_band.sum())
S.to_csv(f'{OUT}/sides_features.csv', index=False)

# terciles defined on games (one row per game) so buckets are game-level; skater +/- terciles on lines
Gm = S.drop_duplicates('event')
def terc(series_games, col):
    q = series_games[col].quantile([1/3, 2/3]).values
    return q
BUCK = {
 'comb_sv_act': 'combined starter SV% (actual starters, prior, shrunk)',
 'comb_gaa_act': 'combined starter GAA (actual starters, prior, shrunk)',
 'comb_sv_pre': 'combined starter SV% (pregame DK-listed starters)',
 'oppstarter_act_g_sv': 'opposing starter SV% (actual)',
 'ownstarter_act_g_sv': 'own starter SV% (actual)',
 'sk_pm_l10': 'skater +/- per game, last 10',
 'sk_pm_season': 'skater +/- per game, season to date',
 'own_team_gd_season': 'own team goal diff per game, season',
 'opp_team_gd_season': 'opponent team goal diff per game, season',
 'own_team_gd_l10': 'own team goal diff per game, last 10',
 'comb_team_pace_season': 'combined team goals (GF+GA) per game, season',
 'comb_team_pace_l10': 'combined team goals (GF+GA) per game, last 10',
}
for c in BUCK:
    base = S.drop_duplicates(['event', 'nhl_id', 'line']) if c.startswith('sk_') else Gm
    q = terc(base, c)
    S['b_' + c] = np.where(S[c].isna(), 'missing', np.where(S[c] <= q[0], 'low', np.where(S[c] <= q[1], 'mid', 'high')))
    print(c, 'terciles', np.round(q, 4), S.drop_duplicates('event')['b_' + c].value_counts().to_dict() if not c.startswith('sk_') else S.drop_duplicates(['event','nhl_id','line'])['b_' + c].value_counts().to_dict())

rng = np.random.default_rng(7)
def boot_roi(x, B=1000):
    if len(x) == 0: return (np.nan, np.nan)
    g = x.groupby('event').units.agg(['sum', 'count'])
    idx = rng.integers(0, len(g), size=(B, len(g)))
    r = g['sum'].values[idx].sum(1) / g['count'].values[idx].sum(1)
    return tuple(np.percentile(r, [2.5, 97.5]))
def boot_diff(a, b, col='units', B=1000):
    ga = a.groupby('event')[col].agg(['sum', 'count']); gb = b.groupby('event')[col].agg(['sum', 'count'])
    games = np.union1d(ga.index, gb.index)
    ga = ga.reindex(games, fill_value=0); gb = gb.reindex(games, fill_value=0)
    idx = rng.integers(0, len(games), size=(B, len(games)))
    ra = ga['sum'].values[idx].sum(1) / np.maximum(ga['count'].values[idx].sum(1), 1)
    rb = gb['sum'].values[idx].sum(1) / np.maximum(gb['count'].values[idx].sum(1), 1)
    d = ra - rb
    return d.mean(), *np.percentile(d, [2.5, 97.5])

S['res_champ'] = S.win - S.p_champ
S['res_dk'] = S.win - S.nv
S['res_blend'] = S.win - S.p_blend
SUB = {'ALL sides': S, 'ALL sides in band (>=-150)': S[S.in_band],
       'champion leans': S[S.champ_lean], '5+ of 7': S[S.five7], '5+ of 7 in band': S[S.five7_inband]}
rows = []; con = []
for c, lab in BUCK.items():
    for sn, SS in SUB.items():
        for side in ['OVER', 'UNDER']:
            X = SS[SS.side == side]
            for b in ['low', 'mid', 'high']:
                x = X[X['b_' + c] == b]
                if len(x) == 0: continue
                lo, hi = boot_roi(x)
                rows.append(dict(feature=c, label=lab, subset=sn, side=side, bucket=b, sides=len(x), games=x.event.nunique(),
                                 W=int(x.win.sum()), L=int(len(x) - x.win.sum()), hit=x.win.mean(), units=x.units.sum(), roi=x.units.mean(),
                                 roi_lo=lo, roi_hi=hi, res_champ=x.res_champ.mean(), res_dk=x.res_dk.mean(), res_blend=x.res_blend.mean(),
                                 mean_price=x.price.mean()))
            hi_ = X[X['b_' + c] == 'high']; lo_ = X[X['b_' + c] == 'low']
            if len(hi_) and len(lo_):
                d, a, b2 = boot_diff(hi_, lo_)
                dr, ar, br = boot_diff(hi_, lo_, 'res_dk')
                con.append(dict(feature=c, label=lab, subset=sn, side=side, contrast='high minus low',
                                n_high=len(hi_), n_low=len(lo_), roi_high=hi_.units.mean(), roi_low=lo_.units.mean(),
                                roi_diff=hi_.units.mean() - lo_.units.mean(), roi_diff_lo=a, roi_diff_hi=b2,
                                hit_diff=hi_.win.mean() - lo_.win.mean(), resdk_diff=hi_.res_dk.mean() - lo_.res_dk.mean(), resdk_lo=ar, resdk_hi=br))
R = pd.DataFrame(rows); C = pd.DataFrame(con)
R.to_csv(f'{OUT}/eval_a_buckets.csv', index=False); C.to_csv(f'{OUT}/eval_a_contrasts.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
show = R[R.subset.isin(['ALL sides in band (>=-150)', 'champion leans', '5+ of 7 in band'])]
print(show[['feature', 'subset', 'side', 'bucket', 'sides', 'games', 'W', 'L', 'hit', 'roi', 'roi_lo', 'roi_hi', 'res_dk']].round(3).to_string(index=False))
print(C[C.subset.isin(['ALL sides in band (>=-150)', 'champion leans', '5+ of 7 in band'])].round(3).to_string(index=False))

"""Bucket analysis: SOG over/under results by book game total and total steam (paper only)."""
import pandas as pd, numpy as np
OUT = '/workspace/nhl-sog/total_test'
SD = pd.read_csv(f'{OUT}/sides.csv', low_memory=False, dtype={'event': str})
G = pd.read_csv(f'{OUT}/games_totals.csv', dtype={'event': str})
rng = np.random.default_rng(7)

# implied expected total: Normal approx, goals sd 2.36 (live graded games), P(over) = nv
SD_GOALS = 2.36
from scipy.stats import norm
def implied(line, nv):
    return line + SD_GOALS * norm.ppf(np.clip(nv, 0.01, 0.99))
SD['imp_open'] = implied(SD.open_line, SD.open_nv_over)
SD['imp_pt'] = implied(SD.pt_line, SD.pt_nv_over)
SD['imp_close'] = implied(SD.close_line, SD.close_nv_over)
# steam: D-pass implied minus open implied (only games with a D-pass gamelines snapshot = graded decision capture)
SD['steam'] = np.where(SD.has_d, SD.imp_pt - SD.imp_open, np.nan)
SD['steam_close'] = SD.imp_close - SD.imp_open   # descriptive only (after pick time)

def boot_ci(df, col, B=2000):
    if len(df) == 0: return (np.nan, np.nan)
    games = df.event.unique(); idx = {g: df.index[df.event == g] for g in games}
    vals = []
    for _ in range(B):
        pick = rng.choice(games, len(games))
        ii = np.concatenate([idx[g] for g in pick]); vals.append(df.loc[ii, col].mean())
    return tuple(np.percentile(vals, [2.5, 97.5]))

def summ(df, label, ci=False):
    n = len(df); w = int(df.win.sum())
    r = dict(group=label, sides=n, games=df.event.nunique(), W=w, L=n - w, hit=w / n if n else np.nan,
             units=df.units.sum(), roi=df.units.mean() if n else np.nan,
             res_champ=(df.win - df.p_champ).mean() if n else np.nan, res_dk=(df.win - df.nv).mean() if n else np.nan,
             res_blend=(df.win - df.p_blend).mean() if n else np.nan)
    if ci and n:
        lo, hi = boot_ci(df, 'units'); r['roi_lo'], r['roi_hi'] = lo, hi
        lo, hi = boot_ci(df, 'resid_dk_tmp') if 'resid_dk_tmp' in df else (np.nan, np.nan)
    return r
SD['resid_dk_tmp'] = SD.win - SD.nv

def bucket_line(x):
    return np.where(x <= 5.5, '<=5.5', np.where(x == 6.0, '6.0', '>=6.5'))
SD['b_open'] = bucket_line(SD.open_line)
SD['b_pt'] = bucket_line(SD.pt_line)
q = SD.drop_duplicates('event').imp_pt.quantile([1/3, 2/3]).values
SD['b_imp'] = np.where(SD.imp_pt <= q[0], f'low (<= {q[0]:.2f})', np.where(SD.imp_pt <= q[1], f'mid', f'high (> {q[1]:.2f})'))
THR = 0.10
SD['steam_cat'] = np.where(~SD.has_d, 'no D-pass total', np.where(SD.steam > THR, 'toward Over', np.where(SD.steam < -THR, 'toward Under', 'flat')))
SD['steam_close_cat'] = np.where(SD.steam_close > THR, 'toward Over', np.where(SD.steam_close < -THR, 'toward Under', 'flat'))
SD.loc[SD.imp_close.isna(), 'steam_close_cat'] = 'no close'

SUBSETS = {
    'ALL sides': SD,
    'ALL sides in band (>=-150)': SD[SD.in_band],
    'champion leans (champ>=5pts over DK nv, in band)': SD[SD.champ_lean],
    '5+ of 7 (any pass)': SD[SD.five7],
    '5+ of 7 in band': SD[SD.five7_inband],
}
out = []
def run(bucket_col, order, tag):
    for sname, S in SUBSETS.items():
        for side in ['OVER', 'UNDER']:
            for b in order:
                x = S[(S.side == side) & (S[bucket_col] == b)]
                if len(x) == 0: continue
                r = summ(x, b, ci=True); r.update(cut=tag, subset=sname, side=side); out.append(r)
run('b_open', ['<=5.5', '6.0', '>=6.5'], 'open total line')
run('b_pt', ['<=5.5', '6.0', '>=6.5'], 'pick-time total line (D-pass if captured, else open)')
run('b_imp', sorted(SD.b_imp.unique()), 'pick-time implied expected total terciles')
run('steam_cat', ['toward Over', 'flat', 'toward Under'], 'steam open->D-pass (pick-time)')
run('steam_close_cat', ['toward Over', 'flat', 'toward Under'], 'steam open->close (DESCRIPTIVE, after pick time)')
R = pd.DataFrame(out)
cols = ['cut', 'subset', 'side', 'group', 'sides', 'games', 'W', 'L', 'hit', 'units', 'roi', 'roi_lo', 'roi_hi', 'res_champ', 'res_dk', 'res_blend']
R = R[cols]
R.to_csv(f'{OUT}/bucket_results.csv', index=False)
# baselines
base = []
for sname, S in SUBSETS.items():
    for side in ['OVER', 'UNDER', 'BOTH']:
        x = S if side == 'BOTH' else S[S.side == side]
        r = summ(x, 'all', ci=True); r.update(subset=sname, side=side); base.append(r)
B = pd.DataFrame(base); B.to_csv(f'{OUT}/baseline_results.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
print(B[['subset', 'side', 'sides', 'games', 'W', 'L', 'hit', 'units', 'roi', 'roi_lo', 'roi_hi', 'res_champ', 'res_dk']].round(3).to_string(index=False))
print(R.round(3).to_string(index=False))
print('implied tercile cuts', q)
print(SD.drop_duplicates('event').steam_cat.value_counts())
print(SD.drop_duplicates('event').steam_close_cat.value_counts())
print(SD.drop_duplicates('event').steam.describe())
SD.to_csv(f'{OUT}/sides_features.csv', index=False)

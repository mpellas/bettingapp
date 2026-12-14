"""BACKTEST ONLY (not forward results). Tester2, Nov 29 2026 PT.
Wrapper around the frozen NFL spread sidecar (nfl_spread_power_rating_v1). Imports its functions read-only;
edits nothing in /workspace/nfl-props. Compares, for 2026 weeks 9-12:
  baseline  = frozen power-rating mu, frozen decide_side rules, same D lines/prices as the official research/forward runs
  inj_qb    = mu + walk-forward adjustment from nflverse injury report (via nflreadpy) + pregame-knowable QB flag
Pregame-knowable features only:
  qb_out  = team's starter from its most recent PRIOR game is listed Out/Doubtful on this week's final injury report
  inj_n   = count of non-QB players listed Out/Doubtful on this week's final injury report
Coefficients: ridge regression of (result - mu) on (home-away) feature diffs, fit only on REG games before the graded week
(2022 season onward). Leaky diagnostic (NOT a valid feature): qb_chg_actual from schedule QB names (overwritten post-game).
"""
import sys, json, math
import numpy as np, pandas as pd
SC = '/workspace/nfl-props/sidecars/spread_model'
sys.path.insert(0, SC)
from common import load_schedules, units, summarize_picks, franchise  # read-only
from model import fit_ratings, pred_margin, decide_side, grade_pick
from dlines import load_week_dc, d_is_usable
import train_and_backtest as tb

HERE = '/workspace/tester2-review/nflreadpy_20261129'
WEEKS = [9, 10, 11, 12]
RIDGE = 50.0          # fixed a priori, not tuned
TRAIN_FROM = 2022

sched = load_schedules()                                  # frozen model's own schedule file (ratings input)
fresh = pd.read_parquet(f'{HERE}/data/schedules.parquet')  # nflreadpy pull Nov 29 5:07 PM PT (results for grading wk12)
fresh = fresh[fresh.season == 2026][['game_id', 'home_score', 'away_score', 'result', 'home_qb_name', 'away_qb_name']]

# ---- injuries (final pre-game report status per player-week)
inj = pd.concat([pd.read_parquet(f'{HERE}/data/injuries_{y}.parquet') for y in range(2021, 2027)], ignore_index=True)
inj = inj[inj.game_type == 'REG']
inj['team'] = inj['team'].map(franchise)
inj['od'] = inj.report_status.isin(['Out', 'Doubtful'])
inj_n = inj[inj.od & (inj.position != 'QB')].groupby(['season', 'week', 'team']).size().rename('inj_n')
qb_od = inj[inj.od & (inj.position == 'QB')][['season', 'week', 'team', 'full_name']]
qb_od_set = set(zip(qb_od.season, qb_od.week, qb_od.team, qb_od.full_name))

# ---- team-game table from the full schedule (all seasons used for prior-starter lookup)
S = sched[sched.game_type == 'REG'].sort_values(['season', 'week'])
tg = pd.concat([
    S[['game_id', 'season', 'week', 'home_fran', 'home_qb_name']].rename(columns={'home_fran': 'team', 'home_qb_name': 'qb'}).assign(side='home'),
    S[['game_id', 'season', 'week', 'away_fran', 'away_qb_name']].rename(columns={'away_fran': 'team', 'away_qb_name': 'qb'}).assign(side='away')])
tg = tg.sort_values(['team', 'season', 'week'])
# prior starter = starter of the team's previous game (any season), which was final before this week
tg['qb_prev'] = tg.groupby('team')['qb'].shift(1)
tg['qb_out'] = [int((s, w, t, q) in qb_od_set) for s, w, t, q in zip(tg.season, tg.week, tg.team, tg.qb_prev)]
tg = tg.merge(inj_n, left_on=['season', 'week', 'team'], right_index=True, how='left').fillna({'inj_n': 0})
tg['qb_chg_actual'] = (tg.qb != tg.qb_prev).astype(int)   # LEAKY: schedule qb is the actual starter after the game
F = tg.pivot_table(index='game_id', columns='side', values=['qb_out', 'inj_n', 'qb_chg_actual'], aggfunc='first')
F.columns = [f'{a}_{b}' for a, b in F.columns]
F['d_qb_out'] = F.qb_out_home - F.qb_out_away
F['d_inj'] = F.inj_n_home - F.inj_n_away
F['d_qbchg'] = F.qb_chg_actual_home - F.qb_chg_actual_away

# ---- mu for every REG game 2022+ (walk-forward ratings per week; prior weeks only)
G = S[(S.season >= TRAIN_FROM)].copy()
fits = {}
for s, w in sorted(set(zip(G.season, G.week))):
    fits[(s, w)] = fit_ratings(sched, int(s), int(w))
G['mu'] = [pred_margin(fits[(s, w)], h, a, bool(n)) for s, w, h, a, n in zip(G.season, G.week, G.home_fran, G.away_fran, G.neutral)]
G = G.merge(F[['d_qb_out', 'd_inj', 'd_qbchg']], left_on='game_id', right_index=True, how='left')
G = G.merge(fresh[['game_id', 'result']].rename(columns={'result': 'result_fresh'}), on='game_id', how='left')
G['res'] = G.result.fillna(G.result_fresh)


def coefs(season, week, cols):
    tr = G[((G.season < season) | ((G.season == season) & (G.week < week))) & G.res.notna()]
    X = tr[cols].to_numpy(float); y = (tr.res - tr.mu).to_numpy(float)
    b = np.linalg.solve(X.T @ X + RIDGE * np.eye(len(cols)), X.T @ y)
    return dict(zip(cols, b)), len(tr)


# ---- D lines/prices exactly as the official runs: wk9-11 research loader (nfl_spread.csv), wk12 capture log (forward)
rg = tb.load_research_games(sched)
games = []
for w in WEEKS:
    if w <= 11:
        x = rg[rg.week == w]
        for r in x.itertuples():
            games.append(dict(game_id=r.game_id, week=w, espn=r.espn, line_D_home=r.line_D_home, ph=r.price_D_home, pa=r.price_D_away,
                              d_stale=bool(r.d_stale), d_hours=r.d_hours_before, line_close_home=r.line_close_home))
    else:
        dc = load_week_dc(2026, 12)
        for r in sched[(sched.season == 2026) & (sched.week == 12)].itertuples():
            info = dc.get(str(r.espn))
            ok, why = d_is_usable(info) if info else (False, 'no_D')
            if not info or not info.get('D'):
                continue
            D = info['D']
            games.append(dict(game_id=r.game_id, week=12, espn=str(r.espn), line_D_home=D['home']['line'], ph=D['home']['price'], pa=D['away']['price'],
                              d_stale=(why != 'ok'), d_hours=info.get('d_hours_before'), line_close_home=(info.get('C') or {}).get('home', {}).get('line')))
GM = pd.DataFrame(games).merge(G[['game_id', 'season', 'home_fran', 'away_fran', 'neutral', 'mu', 'd_qb_out', 'd_inj', 'd_qbchg', 'res']], on='game_id', how='left')
GM = GM.merge(fresh[['game_id', 'home_score', 'away_score']], on='game_id', how='left')

rows, coef_log = [], []
for w in WEEKS:
    fit = fits[(2026, w)]
    bA, nA = coefs(2026, w, ['d_qb_out', 'd_inj'])
    bL, _ = coefs(2026, w, ['d_qbchg', 'd_inj'])
    coef_log.append({'week': w, 'n_train': nA, **{f'b_{k}': round(v, 3) for k, v in bA.items()}, **{f'leaky_b_{k}': round(v, 3) for k, v in bL.items()}})
    for r in GM[GM.week == w].itertuples():
        spread_line = -float(r.line_D_home)
        for model, adj in [('baseline', 0.0), ('inj_qb', bA['d_qb_out'] * r.d_qb_out + bA['d_inj'] * r.d_inj),
                           ('LEAKY_qbname', bL['d_qbchg'] * r.d_qbchg + bL['d_inj'] * r.d_inj)]:
            mu = r.mu + adj
            dec = decide_side(mu, spread_line, fit.sigma, r.ph, r.pa)
            reason = dec['reason']
            if r.d_stale and reason not in ('missing_price',):
                reason_off = 'D_stale'
            else:
                reason_off = reason
            res = u = None
            if dec['pick_side'] and pd.notna(r.home_score):
                res, _, _ = grade_pick(dec['pick_side'], dec['pick_line'], r.home_score, r.away_score)
                u = units(res, dec['pick_price'])
            elif dec['pick_side']:
                res = 'PENDING'
            rows.append(dict(week=w, game_id=r.game_id, model=model, mu=round(mu, 3), adj=round(adj, 3), d_qb_out=r.d_qb_out, d_inj=r.d_inj,
                             spread_line_D=spread_line, d_stale=r.d_stale, reason_all_D=reason, reason_official=reason_off,
                             pick_side=dec['pick_side'], pick_line=dec['pick_line'], pick_price=dec['pick_price'], pick_edge=dec['pick_edge'],
                             pick_result=res, units=u))
P = pd.DataFrame(rows)
P['label'] = 'BACKTEST (not forward results)'
P.to_csv(f'{HERE}/partA_picks_wk9_12.csv', index=False)
pd.DataFrame(coef_log).to_csv(f'{HERE}/partA_coefs.csv', index=False)


def tab(P, reason_col):
    out = []
    for model in ['baseline', 'inj_qb', 'LEAKY_qbname']:
        for w in WEEKS + ['total']:
            d = P[(P.model == model) & (P[reason_col] == 'pick')]
            if w != 'total':
                d = d[d.week == w]
            g = d[d.pick_result.isin(['cover', 'loss', 'push'])]
            out.append(dict(model=model, week=w, n_picks=len(d), pending=int((d.pick_result == 'PENDING').sum()),
                            W=int((g.pick_result == 'cover').sum()), L=int((g.pick_result == 'loss').sum()), P=int((g.pick_result == 'push').sum()),
                            units=round(float(g.units.sum()), 2)))
    return pd.DataFrame(out)

T1 = tab(P, 'reason_official'); T1['set'] = 'official (stale D skipped)'
T2 = tab(P, 'reason_all_D'); T2['set'] = 'diagnostic (all D incl. stale)'
T = pd.concat([T1, T2]); T.to_csv(f'{HERE}/partA_results.csv', index=False)
print(pd.DataFrame(coef_log).to_string()); print(T.to_string())
# sanity: baseline official must reproduce the frozen research CSV (wk9-11) and forward ledger (wk12)
R = pd.read_csv(f'{SC}/backtest/research_2026_wk4_11.csv'); R = R[(R.week.between(9, 11)) & (R.reason == 'pick')]
L = pd.read_csv(f'{SC}/shadow/forward_picks.csv')
mine = P[(P.model == 'baseline') & (P.reason_official == 'pick')]
print('repro wk9-11:', sorted(R.game_id) == sorted(mine[mine.week <= 11].game_id), ' wk12:', sorted(L.game_id), sorted(mine[mine.week == 12].game_id))

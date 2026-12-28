"""Strictly as-of goalie-strength and +/- features (paper only).
Inputs (read-only): box/*.json (NHL gamecenter boxscores pulled into this folder), schedule.csv,
total_test/lines.csv, total_test/games_totals.csv, captures/*/extra (DK saves props = pregame goalie listing).
Every feature for a game uses only games with an earlier NHL game date (date-level shift-1: no same-day games).
Writes: games_features.csv, lines_features.csv, starters_pregame.csv."""
import pandas as pd, numpy as np, json, glob
OUT = '/workspace/nhl-sog/goalie_pm_test'; ROOT = '/workspace/nhl-sog'
K_SV = 300.0   # shrinkage: 300 shots of league-average SV%
K_GAA = 5.0    # shrinkage: 5 games of league-average GAA

sch = pd.read_csv(f'{OUT}/schedule.csv')
TB = pd.read_csv(f'{OUT}/team_box.csv'); GB = pd.read_csv(f'{OUT}/goalie_box.csv'); SB = pd.read_csv(f'{OUT}/skater_box.csv')
TB['gd'] = TB.gf - TB.ga; TB['pace'] = TB.gf + TB.ga
TB = TB.sort_values(['team', 'gameDate', 'gameId']).reset_index(drop=True)

# ---------- team prior form (date-level shift) ----------
def team_prior(TB):
    rows = []
    for team, g in TB.groupby('team'):
        g = g.sort_values(['gameDate', 'gameId'])
        dates = g.gameDate.values
        for i, r in enumerate(g.itertuples()):
            prior = g[g.gameDate < r.gameDate]
            same = prior[prior.season == r.season]
            l10 = prior.tail(10)
            rows.append(dict(gameId=r.gameId, team=team, team_gp_season=len(same),
                             team_gd_season=same.gd.mean() if len(same) else np.nan,
                             team_gd_l10=l10.gd.mean() if len(l10) else np.nan,
                             team_gf_season=same.gf.mean() if len(same) else np.nan,
                             team_ga_season=same.ga.mean() if len(same) else np.nan,
                             team_pace_l10=l10.pace.mean() if len(l10) else np.nan,
                             team_pace_season=same.pace.mean() if len(same) else np.nan,
                             team_prior_maxdate=prior.gameDate.max() if len(prior) else None))
    return pd.DataFrame(rows)
TP = team_prior(TB)

# ---------- goalie prior form ----------
GB = GB.merge(sch[['gameId']], on='gameId')
GB['season_start'] = GB.season  # season label e.g. 20252026
allg = GB.groupby('gameDate')[['saves', 'sa', 'toi_s']].sum().sort_index()
cum = allg.cumsum().shift(1)  # league totals strictly before the date
lg = pd.DataFrame(dict(lg_sv=cum.saves / cum.sa, lg_gaa=(cum.sa - cum.saves) / (cum.toi_s / 3600))).reset_index()
GB = GB.merge(lg, on='gameDate', how='left')
GB['gaa_game'] = GB.ga / (GB.toi_s / 3600).replace(0, np.nan)
def goalie_prior(GB):
    rows = []
    for pid, g in GB.groupby('playerId'):
        g = g.sort_values(['gameDate', 'gameId'])
        for r in g.itertuples():
            prior = g[g.gameDate < r.gameDate]
            ps = prior[prior.starter == True]
            l10 = ps.tail(10)
            sv = (prior.saves.sum() + K_SV * r.lg_sv) / (prior.sa.sum() + K_SV)
            sv10 = (l10.saves.sum() + K_SV * r.lg_sv) / (l10.sa.sum() + K_SV)
            gaa = ((prior.ga.sum()) + K_GAA * r.lg_gaa) / (prior.toi_s.sum() / 3600 + K_GAA)
            gaa10 = ((l10.ga.sum()) + K_GAA * r.lg_gaa) / (l10.toi_s.sum() / 3600 + K_GAA)
            rows.append(dict(gameId=r.gameId, team=r.team, g_pid=pid, g_name=r.name, g_gp_prior=len(prior), g_starts_prior=len(ps),
                             g_sv=sv, g_sv_l10=sv10, g_gaa=gaa, g_gaa_l10=gaa10, lg_sv=r.lg_sv, lg_gaa=r.lg_gaa))
    return pd.DataFrame(rows)
GP = goalie_prior(GB)
ST = GB[GB.starter == True][['gameId', 'team', 'playerId', 'name']].rename(columns={'playerId': 'actual_pid', 'name': 'actual_name'})

# ---------- skater prior +/- ----------
SB = SB[SB.toi_s > 0].copy()
def skater_prior(SB):
    rows = []
    for pid, g in SB.groupby('playerId'):
        g = g.sort_values(['gameDate', 'gameId'])
        for r in g.itertuples():
            prior = g[g.gameDate < r.gameDate]
            same = prior[prior.season == r.season]
            l10 = prior.tail(10)
            rows.append(dict(gameId=r.gameId, playerId=pid, sk_gp_prior=len(prior),
                             sk_pm_l10=l10.plusMinus.mean() if len(l10) else np.nan,
                             sk_pm_season=same.plusMinus.mean() if len(same) else np.nan,
                             sk_pm_season_sum=same.plusMinus.sum() if len(same) else np.nan))
    return pd.DataFrame(rows)
SP = skater_prior(SB)
SP.to_csv(f'{OUT}/skater_prior_pm.csv', index=False)

# ---------- game table (both teams) ----------
H = TB[TB.home == 1][['gameId', 'gameDate', 'season', 'team', 'opp', 'gf', 'ga']].rename(columns={'team': 'home', 'opp': 'away', 'gf': 'home_goals', 'ga': 'away_goals'})
G = H.copy(); G['total_goals'] = G.home_goals + G.away_goals
for side in ['home', 'away']:
    t = TP.rename(columns={'team': side}); t.columns = [c if c in ('gameId', side) else f'{side}_{c}' for c in t.columns]
    G = G.merge(t, on=['gameId', side], how='left')
    s = ST[ST.team.isin(G[side])].copy()
    s = s.merge(GP, left_on=['gameId', 'team', 'actual_pid'], right_on=['gameId', 'team', 'g_pid'], how='left')
    s = s.rename(columns={'team': side}); s.columns = [c if c in ('gameId', side) else f'{side}_act_{c}' for c in s.columns]
    G = G.merge(s, on=['gameId', side], how='left')
G['comb_sv_act'] = G.home_act_g_sv + G.away_act_g_sv          # higher = stronger combined goaltending
G['comb_gaa_act'] = G.home_act_g_gaa + G.away_act_g_gaa        # higher = weaker combined goaltending
G['comb_sv_l10_act'] = G.home_act_g_sv_l10 + G.away_act_g_sv_l10
G['comb_team_pace_season'] = G.home_team_pace_season + G.away_team_pace_season
G['comb_team_pace_l10'] = G.home_team_pace_l10 + G.away_team_pace_l10
G['comb_team_ga_season'] = G.home_team_ga_season + G.away_team_ga_season
G['abs_gd_diff_season'] = (G.home_team_gd_season - G.away_team_gd_season).abs()
G.to_csv(f'{OUT}/games_features_all.csv', index=False)

# ---------- pregame starter listing from DK saves props (captured at/before graded decision) ----------
L = pd.read_csv(f'{ROOT}/total_test/lines.csv', dtype={'event': str}, low_memory=False)
dec = L.groupby('event').agg(decision_utc=('decision_utc', 'first'), gameId=('gameId', 'first')).reset_index()
dec['decision_utc'] = pd.to_datetime(dec.decision_utc, utc=True)
rows = []
for f in glob.glob(f'{ROOT}/captures/*/extra/*.json'):
    try: j = json.load(open(f))
    except Exception: continue
    sv = sorted(set(int(i['nhl_id']) for i in j.get('items', []) if 'Saves' in i['type'] and i.get('nhl_id')))
    rows.append(dict(event=str(j['event']), tag=j['tag'], cap=pd.Timestamp(j['captured_utc']), listed=sv, file=f))
X = pd.DataFrame(rows).merge(dec, on='event')
X = X[(X.listed.apply(len) > 0)]
Xok = X[X.cap <= X.decision_utc + pd.Timedelta(seconds=1)].sort_values('cap')
pre = Xok.groupby('event').tail(1)[['event', 'gameId', 'tag', 'cap', 'listed', 'file']].copy()
# assign listed goalies to teams: team = goalie's team in the most recent prior game (fallback: actual team in this game)
GBt = GB.sort_values(['gameDate', 'gameId'])
gdate = TB.groupby('gameId').gameDate.first()
def team_of(pid, gid):
    d = gdate[gid]
    h = GBt[(GBt.playerId == pid) & (GBt.gameDate < d)]
    if len(h): return h.team.iloc[-1]
    h = GBt[(GBt.playerId == pid) & (GBt.gameId == gid)]
    return h.team.iloc[0] if len(h) else None
out = []
for r in pre.itertuples():
    gg = G[G.gameId == r.gameId].iloc[0]
    byt = {}
    for pid in r.listed: byt.setdefault(team_of(pid, r.gameId), []).append(pid)
    rec = dict(event=r.event, gameId=r.gameId, pre_tag=r.tag, pre_cap=r.cap, n_listed=len(r.listed))
    for side in ['home', 'away']:
        lst = byt.get(gg[side], [])
        rec[f'{side}_pre_pid'] = lst[0] if len(lst) == 1 else np.nan
        rec[f'{side}_pre_n'] = len(lst)
    out.append(rec)
PRE = pd.DataFrame(out)
for side in ['home', 'away']:
    p = GP.rename(columns={'team': side, 'g_pid': f'{side}_pre_pid'})
    p.columns = [c if c in ('gameId', side, f'{side}_pre_pid') else f'{side}_pre_{c}' for c in p.columns]
    PRE = PRE.merge(p.drop(columns=[side]), on=['gameId', f'{side}_pre_pid'], how='left')
PRE['comb_sv_pre'] = PRE.home_pre_g_sv + PRE.away_pre_g_sv
PRE['comb_gaa_pre'] = PRE.home_pre_g_gaa + PRE.away_pre_g_gaa
PRE.to_csv(f'{OUT}/starters_pregame.csv', index=False)

# ---------- graded lines / sides ----------
S26 = pd.read_pickle(f'{ROOT}/data/s2026.pkl')[['playerId', 'gameId', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad']].drop_duplicates(['playerId', 'gameId'])
L['event'] = L.event.astype(str)
L = L.merge(S26, left_on=['nhl_id', 'gameId'], right_on=['playerId', 'gameId'], how='left')
L['is_home'] = L.homeRoad == 'H'
GT = pd.read_csv(f'{ROOT}/total_test/games_totals.csv', dtype={'event': str})
Gm = G.merge(GT[['event', 'gameId']].drop_duplicates(), on='gameId', how='inner')
Gm = Gm.merge(PRE.drop(columns=['gameId']), on='event', how='left')
Gm.to_csv(f'{OUT}/games_features.csv', index=False)
cols = [c for c in Gm.columns if c not in ('gameDate',)]
L = L.merge(Gm[cols], on=['event', 'gameId'], how='left')
L = L.merge(SP, left_on=['gameId', 'nhl_id'], right_on=['gameId', 'playerId'], how='left')
# skater-relative: own team / opponent team / opposing starter / own starter
def pick(df, home_col, away_col, own=True):
    if own: return np.where(df.is_home, df[home_col], df[away_col])
    return np.where(df.is_home, df[away_col], df[home_col])
for base in ['team_gd_season', 'team_gd_l10', 'team_pace_season', 'team_pace_l10', 'team_gf_season', 'team_ga_season', 'team_gp_season']:
    L['own_' + base] = pick(L, 'home_' + base, 'away_' + base, True)
    L['opp_' + base] = pick(L, 'home_' + base, 'away_' + base, False)
for m in ['g_sv', 'g_sv_l10', 'g_gaa', 'g_gaa_l10', 'g_starts_prior']:
    L['oppstarter_act_' + m] = pick(L, 'home_act_' + m, 'away_act_' + m, False)
    L['ownstarter_act_' + m] = pick(L, 'home_act_' + m, 'away_act_' + m, True)
    L['oppstarter_pre_' + m] = pick(L, 'home_pre_' + m, 'away_pre_' + m, False)
    L['ownstarter_pre_' + m] = pick(L, 'home_pre_' + m, 'away_pre_' + m, True)
L['oppstarter_pre_pid'] = pick(L, 'home_pre_pid', 'away_pre_pid', False)
L['oppstarter_act_pid'] = pick(L, 'home_act_actual_pid', 'away_act_actual_pid', False)
L.to_csv(f'{OUT}/lines_features.csv', index=False)

# ---------- checks ----------
print('lines', len(L), 'games', L.event.nunique(), 'missing team', L.teamAbbrev.isna().sum())
print('comb_sv_act missing', L.comb_sv_act.isna().sum(), 'sk_pm_l10 missing', L.sk_pm_l10.isna().sum(), 'own_team_gd_season missing', L.own_team_gd_season.isna().sum())
print('pregame starter events', PRE.event.nunique(), 'both pre starters', (PRE.home_pre_pid.notna() & PRE.away_pre_pid.notna()).sum())
b = PRE.merge(G[['gameId', 'home_act_actual_pid', 'away_act_actual_pid']], on='gameId')
for side in ['home', 'away']:
    x = b[b[f'{side}_pre_pid'].notna()]
    print(side, 'pregame listed == actual starter', (x[f'{side}_pre_pid'] == x[f'{side}_act_actual_pid']).mean().round(3), 'n', len(x))
# as-of check: team prior max date < game date
chk = TP.merge(TB[['gameId', 'team', 'gameDate']], on=['gameId', 'team'])
print('team prior leak', (pd.to_datetime(chk.team_prior_maxdate) >= pd.to_datetime(chk.gameDate)).sum())
print(L[['game', 'gdate', 'comb_sv_act', 'comb_gaa_act', 'comb_team_pace_season', 'sk_pm_l10']].drop_duplicates('game').head(5).to_string())

"""Build models_extra/data/forward/team_all.pkl for the puckline paper model without the dead stats endpoint.
Added 2026-12-18 (user-approved): api.nhle.com/stats/rest/en/team/summary returns HTTP 400 "Unsupported request" since
~Dec 15, so grade_shadow.refresh_forward() can no longer build this file. Sources, in order:
  1. challenger/team_games.pkl (same stats-API team summary rows, seasons 2021-2026, committed in the repo)
  2. api-web.nhle.com gamecenter boxscores for every completed 2026 regular-season game not in (1).
     Goals = final score minus the shootout winner's +1 (the stats API counts regulation + OT goals only);
     shots = team SOG. Checked 2026-12-18 on all 530 games through Dec 13: identical apart from 3 later NHL shot
     corrections (Dec 11-13). Re-pulls the last 3 days each run so later NHL corrections land.
Columns match what pl_lib.game_features() reads. Only complete games (two team rows) are written. Model files untouched.
Usage: python3 models_extra/puckline/build_team_all.py [--through YYYY-MM-DD] [--out PATH]"""
import os, sys, json, datetime as dt, concurrent.futures as cf
import pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__)); XDIR = os.path.dirname(HERE); ROOT = os.path.dirname(XDIR)
sys.path.insert(0, XDIR)
from fetch_extra_stats import fill_team_abbrev
H = {'User-Agent': 'Mozilla/5.0'}; WEB = 'https://api-web.nhle.com/v1'
args = sys.argv[1:]
THROUGH = args[args.index('--through') + 1] if '--through' in args else None
OUT = args[args.index('--out') + 1] if '--out' in args else os.path.join(XDIR, 'data', 'forward', 'team_all.pkl')
CACHE = os.path.join(XDIR, 'data', 'forward', 'team_web_2026.pkl')
def getj(url):
    for i in range(4):
        try:
            r = requests.get(url, headers=H, timeout=30); r.raise_for_status(); return r.json()
        except Exception:
            if i == 3: raise
def completed_2026(end):
    out = set(); d = dt.date(2026, 10, 1)
    while d <= end:
        for wk in getj(f'{WEB}/schedule/{d}').get('gameWeek', []):
            if wk['date'] > end.isoformat(): continue
            for g in wk['games']:
                if g.get('gameType') == 2 and g.get('gameState') in ('OFF', 'FINAL'): out.add(int(g['id']))
        d += dt.timedelta(7)
    return out
def box_rows(g):
    b = getj(f'{WEB}/gamecenter/{g}/boxscore'); so = b.get('periodDescriptor', {}).get('periodType') == 'SO'
    hs, as_ = b['homeTeam']['score'], b['awayTeam']['score']
    if so:  # stats API: shootout winner gets no extra goal
        if hs > as_: hs -= 1
        else: as_ -= 1
    rows = []
    for side, opp, gf, ga, hr in (('homeTeam', 'awayTeam', hs, as_, 'H'), ('awayTeam', 'homeTeam', as_, hs, 'R')):
        rows.append(dict(gameId=g, gameDate=b['gameDate'], season=2026, homeRoad=hr, teamAbbrev=b[side]['abbrev'],
                         opponentTeamAbbrev=b[opp]['abbrev'], goalsFor=gf, goalsAgainst=ga,
                         shotsForPerGame=float(b[side]['sog']), shotsAgainstPerGame=float(b[opp]['sog'])))
    return rows
base = pd.read_pickle(os.path.join(ROOT, 'challenger', 'team_games.pkl'))
base['gameDate'] = base.gameDate.astype(str).str[:10]
# Dec 27, 2026: challenger data from Dec 14 onward includes the shootout winner's extra goal.
# Use shootout-adjusted boxscores for those games, as the Dec 18 puckline amendment requires.
base = base[~((base.season == 2026) & (base.gameDate >= '2026-12-14'))].copy()
end = dt.date.fromisoformat(THROUGH) if THROUGH else dt.date.today() - dt.timedelta(days=1)
cache = pd.read_pickle(CACHE) if os.path.exists(CACHE) else pd.DataFrame()
if len(cache): cache = cache[pd.to_datetime(cache.gameDate).dt.date < end - dt.timedelta(days=3)]   # re-pull last 3 days
need = sorted(completed_2026(end) - set(base.gameId) - set(cache.gameId if len(cache) else []))
with cf.ThreadPoolExecutor(6) as ex: new = [r for rs in ex.map(box_rows, need) for r in rs]
web = pd.concat([cache, pd.DataFrame(new)], ignore_index=True) if new else cache
if len(web):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); web.drop_duplicates(['gameId', 'homeRoad'], keep='last').to_pickle(CACHE)
team = pd.concat([base, web], ignore_index=True).drop_duplicates(['gameId', 'homeRoad'], keep='first')
team = team[team.gameDate <= end.isoformat()]
NAME = {'ANA': 'Anaheim Ducks', 'BOS': 'Boston Bruins', 'BUF': 'Buffalo Sabres', 'CGY': 'Calgary Flames', 'CAR': 'Carolina Hurricanes',
        'CHI': 'Chicago Blackhawks', 'COL': 'Colorado Avalanche', 'CBJ': 'Columbus Blue Jackets', 'DAL': 'Dallas Stars',
        'DET': 'Detroit Red Wings', 'EDM': 'Edmonton Oilers', 'FLA': 'Florida Panthers', 'LAK': 'Los Angeles Kings', 'MIN': 'Minnesota Wild',
        'MTL': 'Montreal Canadiens', 'NSH': 'Nashville Predators', 'NJD': 'New Jersey Devils', 'NYI': 'New York Islanders',
        'NYR': 'New York Rangers', 'OTT': 'Ottawa Senators', 'PHI': 'Philadelphia Flyers', 'PIT': 'Pittsburgh Penguins',
        'SJS': 'San Jose Sharks', 'SEA': 'Seattle Kraken', 'STL': 'St. Louis Blues', 'TBL': 'Tampa Bay Lightning',
        'TOR': 'Toronto Maple Leafs', 'UTA': 'Utah Mammoth', 'VAN': 'Vancouver Canucks', 'VGK': 'Vegas Golden Knights',
        'WSH': 'Washington Capitals', 'WPG': 'Winnipeg Jets', 'ARI': 'Arizona Coyotes'}
team['teamFullName'] = team.teamAbbrev.map(NAME)
team = fill_team_abbrev(team)
n = team.groupby('gameId').size(); team = team[team.gameId.isin(n[n == 2].index)].reset_index(drop=True)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
def save_atomic(frame, path):
    tmp = path + f'.{os.getpid()}.tmp'
    frame.to_pickle(tmp)
    os.replace(tmp, path)
save_atomic(team, OUT)
if '--out' not in args:
    # Separate copy: the frozen saves/shadow refresh overwrites the shared team_all.pkl.
    save_atomic(team, os.path.join(XDIR, 'data', 'forward', 'puckline_team_all.pkl'))
print(f'team_all: {len(team)} rows, {team.gameId.nunique()} games, through {team.gameDate.max()} '
      f'(stats-API rows {int(team.gameId.isin(base.gameId).sum())}, api-web rows {int((~team.gameId.isin(base.gameId)).sum())}) -> {OUT}')

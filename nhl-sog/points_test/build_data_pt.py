"""Refresh the points/assists paper test's inputs (run each morning, before the first window pass). Not decision math.
1) player_box.csv: goals, assists, TOI per skater-game from NHL api-web gamecenter boxscores, 2025-26 and 2026-27 regular seasons.
   Adds new final games and re-pulls the last 3 days (NHL corrections).
2) data/mp_all_teams.csv (untracked cache): MoneyPuck game-by-game team data (moneypuck.com, free for non-commercial use with
   credit), used only for opponent expected goals against. A failed download keeps the previous file and prints a warning.
Usage (from nhl-sog/): python3 points_test/build_data_pt.py [--no-mp]"""
import os, sys, datetime as dt, concurrent.futures as cf, time
import pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PB = os.path.join(HERE, 'player_box.csv'); MP = os.path.join(HERE, 'data', 'mp_all_teams.csv')
H = {'User-Agent': 'Mozilla/5.0'}; WEB = 'https://api-web.nhle.com/v1'
def getj(u):
    for i in range(5):
        try:
            r = requests.get(u, headers=H, timeout=40); r.raise_for_status(); return r.json()
        except Exception:
            if i == 4: raise
            time.sleep(2 * (i + 1))
def sec(s):
    m, x = str(s or '0:00').split(':'); return int(m) * 60 + int(x)
def season_games(start, end):
    out = set(); d = start
    while d <= end:
        for wk in getj(f'{WEB}/schedule/{d}').get('gameWeek', []):
            if wk['date'] <= end.isoformat():
                out |= {(int(g['id']), wk['date']) for g in wk['games'] if g.get('gameType') == 2 and g.get('gameState') in ('OFF', 'FINAL')}
        d += dt.timedelta(7)
    return out
def rows(g):
    b = getj(f'{WEB}/gamecenter/{g}/boxscore'); out = []
    for s, o in (('homeTeam', 'awayTeam'), ('awayTeam', 'homeTeam')):
        for grp in ('forwards', 'defense'):
            for p in b['playerByGameStats'][s][grp]:
                out.append(dict(gameId=g, gameDate=b['gameDate'], season=int(str(b['season'])[:4]), playerId=p['playerId'], team=b[s]['abbrev'], opp=b[o]['abbrev'],
                                pos='D' if grp == 'defense' else 'F', goals=p.get('goals', 0), assists=p.get('assists', 0), toi=sec(p.get('toi')), ppg=p.get('powerPlayGoals', 0)))
    return out
end = dt.date.today() - dt.timedelta(days=1)
want = season_games(dt.date(2025, 9, 28), dt.date(2026, 4, 20)) | season_games(dt.date(2026, 9, 25), end)
old = pd.read_csv(PB) if os.path.exists(PB) else pd.DataFrame(columns=['gameId', 'gameDate'])
old = old[pd.to_datetime(old.gameDate) < pd.Timestamp(end - dt.timedelta(days=3))]
need = sorted({g for g, _ in want} - set(old.gameId))
with cf.ThreadPoolExecutor(8) as ex: new = [r for rs in ex.map(rows, need) for r in rs]
P = pd.concat([old, pd.DataFrame(new)], ignore_index=True).drop_duplicates(['gameId', 'playerId'], keep='last').sort_values(['gameDate', 'gameId', 'team', 'playerId'])
P.to_csv(PB, index=False); print(f'player_box: {P.gameId.nunique()} games ({len(need)} pulled), through {P.gameDate.max()}')
if '--no-mp' not in sys.argv:
    try:
        r = requests.get('https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv', headers=H, timeout=180); r.raise_for_status()
        os.makedirs(os.path.dirname(MP), exist_ok=True); open(MP + '.tmp', 'wb').write(r.content); os.replace(MP + '.tmp', MP)
        m = pd.read_csv(MP, usecols=['season', 'gameDate'], low_memory=False); print(f"MoneyPuck: games through {m[m.season == m.season.max()].gameDate.max()}")
    except Exception as e:
        print(f'WARN MoneyPuck download failed ({e}); keeping previous file' if os.path.exists(MP) else f'WARN MoneyPuck download failed ({e}); no opponent defense input')

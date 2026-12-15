# Run fetch_extra_stats.fetch_season unchanged against a mocked API that returns 2 team rows per game.
import ast, sys, types, datetime as dt
src = open(sys.argv[1]).read(); tree = ast.parse(src)
keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('pick', 'fetch_season', 'dedupe_key')]
keep += [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'TEAM_COLS' for t in n.targets)]
import pandas as pd
ns = {'pd': pd, 'dt': dt}
def get(kind, rep, season, a, b):
    rows = []
    for i in range(5):  # 5 games per chunk, home and away row each
        gid = 2026020000 + int(a.strftime('%j')) * 10 + i
        rows.append({'gameId': gid, 'gameDate': str(a), 'teamAbbrev': None, 'teamFullName': 'Boston Bruins', 'teamId': 6, 'homeRoad': 'H', 'goalsFor': 3, 'goalsAgainst': 2})
        rows.append({'gameId': gid, 'gameDate': str(a), 'teamAbbrev': None, 'teamFullName': 'Buffalo Sabres', 'teamId': 7, 'homeRoad': 'R', 'goalsFor': 2, 'goalsAgainst': 3})
    return rows
ns['get'] = get
exec(compile(ast.Module(body=keep, type_ignores=[]), 'fx', 'exec'), ns)
df = ns['fetch_season']('team', 'summary', ns['TEAM_COLS'], 2026, '2026-10-01', '2026-10-30', 'team')
print(f'API returned 2 rows per game; fetch_season kept {len(df)} rows for {df.gameId.nunique()} games '
      f'(H={int((df.homeRoad=="H").sum())}, R={int((df.homeRoad=="R").sum())})')
home = df[df.homeRoad == 'H']; away = df[df.homeRoad == 'R']
print('games pair_games could build (inner join of H and R rows):', len(home.merge(away, on='gameId')))

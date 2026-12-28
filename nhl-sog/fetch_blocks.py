"""Refresh data/team_blocks_2026.csv (live blocking adjustment, blocks_adj.py): team blocked shots per completed 2026 regular-season game, summed from player
blockedShots in api-web gamecenter boxscores. Adds new games and re-pulls the last 3 days (NHL corrections). Run each morning.
Not part of the decision math; it only feeds the opponent-blocks input. (Checked 2026-12-18: corr 0.973 with MoneyPuck's
blockedShotAttemptsAgainst on all 1,116 team-games; the live adjustment uses the NHL boxscore numbers only.)"""
import os, datetime as dt, concurrent.futures as cf
import pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(HERE, "data", "team_blocks_2026.csv")
H = {'User-Agent': 'Mozilla/5.0'}; WEB = 'https://api-web.nhle.com/v1'
def getj(u):
    for i in range(4):
        try:
            r = requests.get(u, headers=H, timeout=30); r.raise_for_status(); return r.json()
        except Exception:
            if i == 3: raise
end = dt.date.today() - dt.timedelta(days=1); done = set(); d = dt.date(2026, 10, 1)
while d <= end:
    for wk in getj(f'{WEB}/schedule/{d}').get('gameWeek', []):
        if wk['date'] <= end.isoformat():
            done |= {int(g['id']) for g in wk['games'] if g.get('gameType') == 2 and g.get('gameState') in ('OFF', 'FINAL')}
    d += dt.timedelta(7)
B = pd.read_csv(F)
B = B[pd.to_datetime(B.gameDate).dt.date < end - dt.timedelta(days=3)]
need = sorted(done - set(B.gameId))
def rows(g):
    b = getj(f'{WEB}/gamecenter/{g}/boxscore')
    return [dict(gameId=g, gameDate=b['gameDate'], team=b[s]['abbrev'],
                 blocks=sum(p.get('blockedShots', 0) for grp in ('forwards', 'defense') for p in b['playerByGameStats'][s][grp]))
            for s in ('homeTeam', 'awayTeam')]
with cf.ThreadPoolExecutor(6) as ex: new = [r for rs in ex.map(rows, need) for r in rs]
B = pd.concat([B, pd.DataFrame(new)], ignore_index=True).drop_duplicates(['gameId', 'team'], keep='last').sort_values(['gameDate', 'gameId', 'team'])
B.to_csv(F, index=False); print(f'team_blocks_2026: {B.gameId.nunique()} games through {B.gameDate.max()} ({len(need)} pulled)')

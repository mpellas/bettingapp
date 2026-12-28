"""Team game logs (goals for/against, shots for/against) for score-effect / strength features.
Refreshes 2026 regular-season final games incrementally from free api-web.nhle.com/v1/score/{date}
(replacing the deprecated stats/rest/en/team/summary game endpoint that began returning HTTP 400 in Dec 2026).
-> challenger/team_games.pkl (one row per team-game; teamAbbrev = the other row's opponentTeamAbbrev)."""
import datetime as dt, os, time, requests, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'team_games.pkl')
COLS = ['gameId', 'gameDate', 'season', 'homeRoad', 'opponentTeamAbbrev',
        'goalsFor', 'goalsAgainst', 'shotsForPerGame', 'shotsAgainstPerGame', 'teamAbbrev']


def fetch_2026_since(start_date, end_date):
    rows = []
    cur = start_date
    while cur <= end_date:
        iso = cur.isoformat()
        for attempt in range(3):
            try:
                r = requests.get(f'https://api-web.nhle.com/v1/score/{iso}', timeout=30)
                r.raise_for_status()
                games = r.json().get('games', [])
                break
            except Exception:
                if attempt == 2:
                    games = []
                else:
                    time.sleep(2 * (attempt + 1))
        for g in games:
            if g.get('gameType') != 2 or g.get('gameState') not in ('OFF', 'FINAL'):
                continue
            ht, at = g.get('homeTeam', {}), g.get('awayTeam', {})
            if ht.get('score') is None or at.get('score') is None or ht.get('sog') is None or at.get('sog') is None:
                continue
            gid = int(g['id'])
            ha, aa = ht['abbrev'], at['abbrev']
            hs, as_ = int(ht['score']), int(at['score'])
            hsh, ash = float(ht['sog']), float(at['sog'])
            rows.append(dict(gameId=gid, gameDate=iso, season=2026, homeRoad='H', opponentTeamAbbrev=aa,
                             goalsFor=hs, goalsAgainst=as_, shotsForPerGame=hsh, shotsAgainstPerGame=ash, teamAbbrev=ha))
            rows.append(dict(gameId=gid, gameDate=iso, season=2026, homeRoad='R', opponentTeamAbbrev=ha,
                             goalsFor=as_, goalsAgainst=hs, shotsForPerGame=ash, shotsAgainstPerGame=hsh, teamAbbrev=aa))
        cur += dt.timedelta(days=1)
    return pd.DataFrame(rows, columns=COLS)


def main():
    existing = pd.read_pickle(OUT) if os.path.exists(OUT) else pd.DataFrame(columns=COLS)
    if len(existing):
        last_2026 = existing.loc[existing.season == 2026, 'gameDate'].max()
        start = (dt.date.fromisoformat(str(last_2026)[:10]) - dt.timedelta(days=2)) if pd.notna(last_2026) else dt.date(2026, 10, 1)
    else:
        start = dt.date(2026, 10, 1)
    end = dt.date.today() - dt.timedelta(days=1)
    new_df = fetch_2026_since(start, end) if start <= end else pd.DataFrame(columns=COLS)
    df = pd.concat([existing, new_df], ignore_index=True)
    df = df.drop_duplicates(['gameId', 'teamAbbrev'], keep='last').sort_values(['gameId', 'teamAbbrev']).reset_index(drop=True)
    if len(df) < 5000:
        raise SystemExit(f'refusing to overwrite team_games.pkl: only {len(df)} rows (truncated fetch?)')
    df.to_pickle(OUT)
    print(f'team_games.pkl: {len(df)} rows ({len(new_df)} fetched {start}..{end}), range {df.gameDate.min()}..{df.gameDate.max()}')


if __name__ == '__main__':
    main()

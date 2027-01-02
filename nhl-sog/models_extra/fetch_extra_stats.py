"""Fetch free NHL stats for the paper points / saves / puckline models.

Writes only under models_extra/data/. Does not touch data/s20xx.pkl, fetch.py,
or challenger/team_games.pkl. Same public api.nhle.com stats API already used
by fetch.py / challenger/fetch_team.py (paged, 10-day chunks).

Fixed 2026-11-22 (review): team rows were de-duplicated by gameId alone, which kept ONE team per game.
Team rows are now keyed (gameId, teamId) (the 2026 API leaves teamAbbrev blank), every season is fetched
from the API (no dependency on challenger/team_games.pkl, so results are reproducible from this repo),
and the script refuses to write a team file where any game lacks exactly two team rows.
EXTRA_END=YYYY-MM-DD overrides the 2026 end date (default: yesterday); used by grade_shadow.py.
"""
import glob
import os, sys, time, datetime as dt
import requests, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, 'data')
os.makedirs(OUT, exist_ok=True)
os.chdir(ROOT)

YDAY = os.environ.get('EXTRA_END') or (dt.date.today() - dt.timedelta(1)).isoformat()
SEAS = {
    2021: ('2021-10-01', '2022-05-01'),
    2022: ('2022-10-01', '2023-04-20'),
    2023: ('2023-10-01', '2024-04-20'),
    2024: ('2024-10-01', '2025-04-20'),
    2025: ('2025-10-01', '2026-04-20'),
    2026: ('2026-09-01', YDAY),
}
SKATER_COLS = [
    'playerId', 'gameId', 'gameDate', 'skaterFullName', 'positionCode',
    'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad',
    'goals', 'assists', 'points', 'shots', 'timeOnIcePerGame',
    'ppGoals', 'ppPoints', 'evPoints', 'plusMinus',
]
GOALIE_COLS = [
    'playerId', 'gameId', 'gameDate', 'goalieFullName',
    'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad',
    'saves', 'shotsAgainst', 'goalsAgainst', 'timeOnIce',
    'gamesStarted', 'savePct', 'decision' if False else 'wins',
]
# wins is always present; we'll also try to keep gamesStarted
GOALIE_COLS = [
    'playerId', 'gameId', 'gameDate', 'goalieFullName',
    'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad',
    'saves', 'shotsAgainst', 'goalsAgainst', 'timeOnIce',
    'gamesStarted', 'savePct', 'wins', 'losses', 'otLosses', 'shutouts',
]
TEAM_COLS = [
    'gameId', 'gameDate', 'teamAbbrev', 'teamFullName', 'teamId', 'opponentTeamAbbrev', 'homeRoad',
    'goalsFor', 'goalsAgainst', 'shotsForPerGame', 'shotsAgainstPerGame',
    'wins', 'losses', 'otLosses', 'winsInRegulation', 'winsInShootout',
    'regulationAndOtWins',
]


def get(kind, rep, season, a, b):
    base = f'https://api.nhle.com/stats/rest/en/{kind}/{rep}'
    exp = f'seasonId={season}{season+1} and gameTypeId=2 and gameDate>="{a}" and gameDate<"{b}"'
    rows, start = [], 0
    while True:
        for t in range(4):
            try:
                j = requests.get(
                    base,
                    params={
                        'isAggregate': 'false', 'isGame': 'true',
                        'start': start, 'limit': 100,
                        'sort': '[{"property":"gameId","direction":"ASC"},{"property":"playerId","direction":"ASC"}]'
                                if kind != 'team' else
                                '[{"property":"gameId","direction":"ASC"},{"property":"teamId","direction":"ASC"}]',
                        'cayenneExp': exp,
                    },
                    timeout=60,
                ).json()
                break
            except Exception as x:
                if t == 3:
                    raise
                print(f'retry {t+1} {kind}/{rep} {a}: {x}', flush=True)
                time.sleep(3)
        data = j.get('data') or []
        rows += data
        start += 100
        # 2026-11-29 Tester1: a missing 'total' used to stop after one page (silent truncation).
        # Now: stop on an empty or short page, or when a reported total is reached.
        if not data or len(data) < 100 or ('total' in j and start >= j['total']):
            break
    return rows


def pick(rows, cols):
    out = []
    for r in rows:
        out.append({k: r.get(k) for k in cols if k in r or True})
        # keep only requested keys (missing -> None)
        out[-1] = {k: r.get(k) for k in cols}
    return out


def dedupe_key(kind, df):
    """One row per player-game for skaters/goalies; one row per TEAM-game for teams (two per game)."""
    if kind == 'team':
        for c in ('teamId', 'teamFullName', 'teamAbbrev'):
            if c in df.columns and df[c].notna().all():
                return ['gameId', c]
        raise SystemExit('team rows have no complete team key (teamId/teamFullName/teamAbbrev); refusing to dedupe')
    return ['playerId', 'gameId']


def check_two_per_game(team, label):
    n = team.groupby('gameId').size()
    bad = n[n != 2]
    if len(bad):
        raise SystemExit(f'{label}: {len(bad)} of {len(n)} games do not have exactly 2 team rows; refusing to write')


def fetch_season(kind, rep, cols, season, a, b, label):
    d0 = dt.date.fromisoformat(a)
    end = dt.date.fromisoformat(b) + dt.timedelta(1)
    parts = []
    while d0 < end:
        d1 = min(d0 + dt.timedelta(10), end)
        part = pick(get(kind, rep, season, d0, d1), cols)
        parts.extend(part)
        print(f'  {label} {season} {d0}..{d1} +{len(part)} (cum {len(parts)})', flush=True)
        d0 = d1
    df = pd.DataFrame(parts)
    if len(df):
        df = df.drop_duplicates(dedupe_key(kind, df))
    df['season'] = season
    return df


def fill_team_abbrev(team):
    # 2026+ API omits teamAbbrev; fill from teamFullName and, if needed, the other row's opponentTeamAbbrev.
    NAME = {
        'Anaheim Ducks':'ANA','Boston Bruins':'BOS','Buffalo Sabres':'BUF','Calgary Flames':'CGY',
        'Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL',
        'Columbus Blue Jackets':'CBJ','Dallas Stars':'DAL','Detroit Red Wings':'DET',
        'Edmonton Oilers':'EDM','Florida Panthers':'FLA','Los Angeles Kings':'LAK',
        'Minnesota Wild':'MIN','Montreal Canadiens':'MTL','Montréal Canadiens':'MTL',
        'Nashville Predators':'NSH','New Jersey Devils':'NJD','New York Islanders':'NYI',
        'New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI',
        'Pittsburgh Penguins':'PIT','San Jose Sharks':'SJS','Seattle Kraken':'SEA',
        'St. Louis Blues':'STL','Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR',
        'Utah Mammoth':'UTA','Utah Hockey Club':'UTA','Vancouver Canucks':'VAN',
        'Vegas Golden Knights':'VGK','Washington Capitals':'WSH','Winnipeg Jets':'WPG',
    }
    if 'teamFullName' in team.columns:
        miss = team.teamAbbrev.isna() if 'teamAbbrev' in team.columns else slice(None)
        team.loc[miss, 'teamAbbrev'] = team.loc[miss, 'teamFullName'].map(NAME)
    if team.teamAbbrev.isna().any():
        filled = []
        for gid, g in team.groupby('gameId'):
            g = g.copy()
            if len(g) == 2 and g.teamAbbrev.isna().any():
                idx = g.index.tolist()
                if pd.isna(g.loc[idx[0], 'teamAbbrev']):
                    g.loc[idx[0], 'teamAbbrev'] = g.loc[idx[1], 'opponentTeamAbbrev']
                if pd.isna(g.loc[idx[1], 'teamAbbrev']):
                    g.loc[idx[1], 'teamAbbrev'] = g.loc[idx[0], 'opponentTeamAbbrev']
            filled.append(g)
        team = pd.concat(filled, ignore_index=True)
    return team


def main():
    # Skater points
    sk_frames = []
    for s, (a, b) in SEAS.items():
        fp = os.path.join(OUT, f'skater_points_{s}.pkl')
        if os.path.exists(fp) and s != 2026:
            print(f'skip existing {fp}', flush=True)
            sk_frames.append(pd.read_pickle(fp))
            continue
        df = fetch_season('skater', 'summary', SKATER_COLS, s, a, b, 'skater')
        df.to_pickle(fp)
        print(f'wrote {fp} {len(df)}', flush=True)
        sk_frames.append(df)
    sk = pd.concat(sk_frames, ignore_index=True) if sk_frames else pd.DataFrame()
    sk.to_pickle(os.path.join(OUT, 'skater_points.pkl'))
    print('skater_points total', len(sk), flush=True)

    # Goalies
    g_frames = []
    for s, (a, b) in SEAS.items():
        fp = os.path.join(OUT, f'goalie_saves_{s}.pkl')
        if os.path.exists(fp) and s != 2026:
            print(f'skip existing {fp}', flush=True)
            g_frames.append(pd.read_pickle(fp))
            continue
        df = fetch_season('goalie', 'summary', GOALIE_COLS, s, a, b, 'goalie')
        df.to_pickle(fp)
        print(f'wrote {fp} {len(df)}', flush=True)
        g_frames.append(df)
    g = pd.concat(g_frames, ignore_index=True) if g_frames else pd.DataFrame()
    g.to_pickle(os.path.join(OUT, 'goalie_saves.pkl'))
    print('goalie_saves total', len(g), flush=True)

    # Team games: every season from the API (cached per season except 2026), keyed (gameId, teamId).
    frames = []
    for s, (a, b) in SEAS.items():
        fp = os.path.join(OUT, f'team_games_{s}.pkl')
        if os.path.exists(fp) and s != 2026:
            df = pd.read_pickle(fp)
            check_two_per_game(df, fp)
            print(f'skip existing {fp}', flush=True)
        else:
            df = fetch_season('team', 'summary', TEAM_COLS, s, a, b, 'team')
            check_two_per_game(df, f'team {s}')
            df.to_pickle(fp)
            print(f'wrote {fp} {len(df)}', flush=True)
        frames.append(df)
    team = pd.concat(frames, ignore_index=True)
    team = fill_team_abbrev(team)
    if len(team):
        team = team[team.teamAbbrev.notna()].drop_duplicates(['gameId', 'teamAbbrev'])
    check_two_per_game(team, 'team_games')
    team.to_pickle(os.path.join(OUT, 'team_games.pkl'))
    print('team_games total', len(team), 'dates', team.gameDate.min() if len(team) else None, team.gameDate.max() if len(team) else None, flush=True)


if __name__ == '__main__':
    main()


# 2026-12-30 (Tester2 report): api.nhle.com/stats/rest now answers every seasonId / gameDate filter with
# HTTP 400 "Unsupported request", so goalie and team rows stopped at 2026-12-27. Fallback: rebuild goalie and
# team game rows from api-web.nhle.com boxscores (finished regular-season games only). Skater rows have no
# boxscore source for ppPoints/evPoints, so skaters keep using the stats API only.
_NAME_CACHE = {}


def _toi_sec(s):
    try:
        m, x = str(s).split(':'); return int(m) * 60 + int(x)
    except Exception:
        return 0


def _full_name(pid, short):
    if pid in _NAME_CACHE:
        return _NAME_CACHE[pid]
    name = short
    try:
        j = _web(f'https://api-web.nhle.com/v1/player/{pid}/landing')
        name = f"{j['firstName']['default']} {j['lastName']['default']}"
    except Exception:
        pass
    _NAME_CACHE[pid] = name
    return name


def _team_name(t):
    place = (t.get('placeName') or {}).get('default', '')
    common = (t.get('commonName') or {}).get('default', '')
    return f'{place} {common}'.strip() or None


def boxscore_rows(kind, a, b):
    """Goalie or team rows for finished regular-season games with a <= date < b (YYYY-MM-DD, local game date)."""
    d0, end = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    rows = []
    while d0 < end:
        try:
            games = _web(f'https://api-web.nhle.com/v1/score/{d0.isoformat()}').get('games', [])
        except Exception as x:
            raise RuntimeError(f'boxscore fallback {d0}: score fetch failed ({x})')
        for g in games:
            if g.get('gameType') != 2 or g.get('gameState') not in ('OFF', 'FINAL') or g.get('gameDate') != d0.isoformat():
                continue
            bx = _game_json(g['id'], 'boxscore')
            last = ((bx.get('gameOutcome') or {}).get('lastPeriodType') or 'REG')
            sides = {'homeTeam': ('H', 'awayTeam'), 'awayTeam': ('R', 'homeTeam')}
            for side, (hr, opp) in sides.items():
                t, o = bx[side], bx[opp]
                won = t['score'] > o['score']
                if kind == 'team':
                    rows.append({
                        'gameId': bx['id'], 'gameDate': bx['gameDate'], 'teamAbbrev': t['abbrev'], 'teamFullName': _team_name(t),
                        'teamId': t['id'], 'opponentTeamAbbrev': o['abbrev'], 'homeRoad': hr,
                        'goalsFor': t['score'], 'goalsAgainst': o['score'],
                        'shotsForPerGame': float(t['sog']), 'shotsAgainstPerGame': float(o['sog']),
                        'wins': int(won), 'losses': int(not won and last == 'REG'), 'otLosses': int(not won and last != 'REG'),
                        'winsInRegulation': int(won and last == 'REG'), 'winsInShootout': int(won and last == 'SO'),
                        'regulationAndOtWins': int(won and last != 'SO'),
                    })
                else:
                    for gl in bx['playerByGameStats'][side]['goalies']:
                        toi = _toi_sec(gl.get('toi'))
                        if toi <= 0:
                            continue
                        dec = gl.get('decision')
                        sa, sv = int(gl.get('shotsAgainst') or 0), int(gl.get('saves') or 0)
                        rows.append({
                            'playerId': gl['playerId'], 'gameId': bx['id'], 'gameDate': bx['gameDate'],
                            'goalieFullName': _cached_name(gl['playerId'], gl['name']['default'], 'goalie'),
                            'teamAbbrev': t['abbrev'], 'opponentTeamAbbrev': o['abbrev'], 'homeRoad': hr,
                            'saves': sv, 'shotsAgainst': sa, 'goalsAgainst': int(gl.get('goalsAgainst') or 0), 'timeOnIce': toi,
                            'gamesStarted': int(bool(gl.get('starter'))), 'savePct': (sv / sa) if sa else None,
                            'wins': int(dec == 'W'), 'losses': int(dec == 'L'), 'otLosses': int(dec == 'O'),
                            'shutouts': int(dec == 'W' and o['score'] == 0 and toi >= 3600 - 1),
                        })
        d0 += dt.timedelta(1)
    return rows


# 2027-01-01: (1) on the GitHub runner the stats API's HTTP 400 reply is not JSON, so get() raised instead of
# returning no rows, and the goalie/team fallback never ran there; an API error now falls back too. (2) Skaters get a
# boxscore fallback as well: ppPoints / evPoints are counted from the official scoring summary (gamecenter landing:
# each goal's strength pp/ev/sh, scorer and assists), the rest comes from the boxscore. Full names come from rows
# already cached under data/ (the stats API's own spelling), else from the player landing page (goalies too). Each
# game's boxscore / landing JSON is fetched once per run; shootout goals are skipped; any failed fetch returns no
# rows, so cached days are kept rather than replaced with a partial day.
_JSON = {}
_API_DOWN = False   # after the stats API fails once in a run, later kinds go straight to the fallback


def _web(url):
    """api-web GET with pacing and retries: the GitHub runner gets HTTP 429 for bursts, and this runs as its own process
    (outside the pipeline's throttle wrapper). Raises after the last try, so the caller keeps its cached days."""
    for i in range(7):
        r = requests.get(url, timeout=30)
        if r.status_code in (429, 500, 502, 503, 504):
            if i < 6:
                time.sleep(min(2 ** i, 30))
            continue
        r.raise_for_status()
        time.sleep(0.15)
        return r.json()
    raise RuntimeError(f'{url}: HTTP {r.status_code} after retries')


def _game_json(gid, part):
    k = (gid, part)
    if k not in _JSON:
        _JSON[k] = _web(f'https://api-web.nhle.com/v1/gamecenter/{gid}/{part}')
    return _JSON[k]


_NAMES = {}


def _cached_name(pid, short, kind):
    """kind 'skater' or 'goalie': full name from rows already cached under data/, else the player landing page."""
    if kind not in _NAMES:
        col, names = f'{kind}FullName', {}
        for f in sorted(glob.glob(os.path.join(OUT, '**', f'{kind}*.pkl'), recursive=True)):
            try:
                d = pd.read_pickle(f)
                if {'playerId', col} <= set(d.columns):
                    names.update({k: v for k, v in zip(d.playerId, d[col]) if isinstance(v, str) and v})
            except Exception:
                pass
        _NAMES[kind] = names
    return _NAMES[kind].get(pid) or _full_name(pid, short)


def skater_box_rows(a, b):
    """Skater rows (SKATER_COLS) for finished regular-season games with a <= date < b (YYYY-MM-DD, local game date)."""
    d0, end = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    rows = []
    while d0 < end:
        try:
            games = _web(f'https://api-web.nhle.com/v1/score/{d0.isoformat()}').get('games', [])
        except Exception as x:
            raise RuntimeError(f'skater boxscore fallback {d0}: score fetch failed ({x})')
        for g in games:
            if g.get('gameType') != 2 or g.get('gameState') not in ('OFF', 'FINAL') or g.get('gameDate') != d0.isoformat():
                continue
            bx, land = _game_json(g['id'], 'boxscore'), _game_json(g['id'], 'landing')
            pp, ev = {}, {}
            for per in (land.get('summary') or {}).get('scoring') or []:
                if (per.get('periodDescriptor') or {}).get('periodType') == 'SO':
                    continue   # shootout goals are not points
                for gl in per.get('goals') or []:
                    tally = {'pp': pp, 'ev': ev}.get(gl.get('strength'))
                    if tally is None:
                        continue
                    for pid in [gl.get('playerId')] + [x.get('playerId') for x in gl.get('assists') or []]:
                        if pid:
                            tally[pid] = tally.get(pid, 0) + 1
            for side, (hr, opp) in {'homeTeam': ('H', 'awayTeam'), 'awayTeam': ('R', 'homeTeam')}.items():
                t, o = bx[side], bx[opp]
                for grp in ('forwards', 'defense'):
                    for p in bx['playerByGameStats'][side].get(grp) or []:
                        toi = _toi_sec(p.get('toi'))
                        if toi <= 0:
                            continue
                        pid = p['playerId']
                        rows.append({
                            'playerId': pid, 'gameId': bx['id'], 'gameDate': bx['gameDate'],
                            'skaterFullName': _cached_name(pid, p['name']['default'], 'skater'), 'positionCode': p.get('position'),
                            'teamAbbrev': t['abbrev'], 'opponentTeamAbbrev': o['abbrev'], 'homeRoad': hr,
                            'goals': int(p.get('goals') or 0), 'assists': int(p.get('assists') or 0),
                            'points': int(p.get('points') or 0), 'shots': int(p.get('sog') or 0),
                            'timeOnIcePerGame': float(toi), 'ppGoals': int(p.get('powerPlayGoals') or 0),
                            'ppPoints': pp.get(pid, 0), 'evPoints': ev.get(pid, 0), 'plusMinus': int(p.get('plusMinus') or 0),
                        })
        d0 += dt.timedelta(1)
    return rows


_fetch_season_api = fetch_season


def fetch_season(kind, rep, cols, season, a, b, label):
    global _API_DOWN
    if _API_DOWN and kind in ('goalie', 'team', 'skater') and rep == 'summary':
        df = pd.DataFrame()
    else:
        try:
            df = _fetch_season_api(kind, rep, cols, season, a, b, label)
        except Exception as x:
            print(f'  {label} {season} {a}..{b} stats API failed ({type(x).__name__}: {str(x)[:80]}); trying boxscore fallback', flush=True)
            _API_DOWN, df = True, pd.DataFrame()
    if len(df) or kind not in ('goalie', 'team', 'skater') or rep != 'summary':
        return df
    end = (dt.date.fromisoformat(b) + dt.timedelta(1)).isoformat()
    try:
        rows = skater_box_rows(a, end) if kind == 'skater' else boxscore_rows(kind, a, end)
    except Exception as x:
        # incomplete data: return nothing, so refresh_forward keeps its cached days instead of replacing them
        print(f'  {label} {season} {a}..{end} boxscore fallback failed ({type(x).__name__}: {str(x)[:120]}); no rows', flush=True)
        return pd.DataFrame(columns=list(cols) + ['season'])
    print(f'  {label} {season} {a}..{end} stats API empty; boxscore fallback +{len(rows)}', flush=True)
    df = pd.DataFrame([{k: r.get(k) for k in cols} for r in rows])
    if len(df):
        df = df.drop_duplicates(dedupe_key(kind, df))
    df['season'] = season
    return df

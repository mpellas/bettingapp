#!/usr/bin/env python3
"""Build challenger_v4/dfo_slots.csv: DailyFaceoff projected slot of every skater in every captured game, from the stored
D snapshots (captures/*/<event>_D.json 'lineups', the same DFO pull the lineup gate uses). One row per (game date, team, player),
the LATEST D capture of that game. Columns: gdate, team, nhl_id, name, ev (f1..f4/d1..d3/g), pp (pp1/pp2/''), pos, injury,
dfo_updated, captured_utc, event, opp. Read-only on captures/; idempotent rebuild. Stored, never invented: games without a D snapshot have no row.
Also writes dfo_dpairs.csv (each team's d1/d2/d3 pairs per game) used by the pairing-feature study."""
import glob, json, os, re, unicodedata
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
OUT = "challenger_v4"
ABBR = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR',
 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET',
 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL',
 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT',
 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA', 'St. Louis Blues': 'STL',
 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK',
 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
norm = lambda s: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())


def idmap():
    import glob as g
    L = pd.concat([pd.read_pickle(f)[['playerId', 'skaterFullName', 'teamAbbrev', 'gameDate']] for f in sorted(g.glob('data/s202[56].pkl'))])
    L = L.sort_values('gameDate')
    L['k'] = L.skaterFullName.map(norm)
    last = L.drop_duplicates(['k', 'teamAbbrev'], keep='last')
    by_team = {(r.k, r.teamAbbrev): int(r.playerId) for r in last.itertuples()}
    by_name = {}
    for r in L.drop_duplicates('playerId', keep='last').itertuples():
        by_name.setdefault(r.k, []).append(int(r.playerId))
    return by_team, by_name


def main():
    by_team, by_name = idmap()
    best = {}
    for f in sorted(glob.glob('captures/*/*_D.json')):
        d = json.load(open(f))
        if not d.get('lineups'): continue
        gdate = (pd.Timestamp(d['start_utc']).tz_convert('UTC') - pd.Timedelta(hours=8)).strftime('%Y%m%d')
        for team, lu in d['lineups'].items():
            ab = ABBR.get(team)
            if not ab: continue
            k = (d['event'], ab)
            if k in best and best[k][0] >= d['captured_utc']: continue
            opp = ABBR.get(d['away'] if team == d['home'] else d['home'])
            best[k] = (d['captured_utc'], gdate, ab, opp, lu, d['event'])
    rows = []
    for (ev, ab), (cap, gdate, _, opp, lu, event) in best.items():
        for p in lu['players']:
            if p.get('categoryIdentifier') not in ('ev', 'pp'): continue
            n = norm(p['name']); pid = by_team.get((n, ab))
            if pid is None and len(by_name.get(n, [])) == 1: pid = by_name[n][0]
            rows.append(dict(gdate=gdate, team=ab, opp=opp, nhl_id=pid, name=p['name'], cat=p['categoryIdentifier'], grp=p.get('groupIdentifier'),
                             pos=p.get('positionIdentifier'), injury=p.get('injuryStatus'), dfo_updated=lu.get('updatedAt'), captured_utc=cap, event=event))
    R = pd.DataFrame(rows)
    ev = R[R.cat == 'ev'].rename(columns={'grp': 'ev'}).drop(columns='cat')
    pp = R[R.cat == 'pp'][['gdate', 'team', 'name', 'grp']].rename(columns={'grp': 'pp'}).drop_duplicates(['gdate', 'team', 'name'])
    S = ev.merge(pp, on=['gdate', 'team', 'name'], how='left')
    S['pp'] = S.pp.fillna('')
    S = S[S.ev.isin(['f1', 'f2', 'f3', 'f4', 'd1', 'd2', 'd3'])].sort_values(['gdate', 'team', 'ev', 'name'])
    S.to_csv(f'{OUT}/dfo_slots.csv', index=False)
    dp = S[S.ev.str.startswith('d')].groupby(['gdate', 'team', 'opp', 'ev']).apply(lambda x: ';'.join(f"{n}:{i}" for n, i in zip(x.name, x.nhl_id)), include_groups=False).unstack('ev').reset_index()
    dp.to_csv(f'{OUT}/dfo_dpairs.csv', index=False)
    print(f"dfo_slots.csv: {len(S)} player-games, {S.gdate.nunique()} dates ({S.gdate.min()}..{S.gdate.max()}), {S.nhl_id.isna().sum()} unmapped ids; teams-games {S.groupby(['gdate','team']).ngroups}")


if __name__ == '__main__':
    main()

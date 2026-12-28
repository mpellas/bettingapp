"""Shared code for the NHL puckline paper model. Paper only. Rules: RULES.md. Model: FROZEN.sha1."""
import os, sys, json, hashlib, unicodedata, math
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
XDIR = os.path.dirname(HERE)            # models_extra
ROOT = os.path.dirname(XDIR)
sys.path.insert(0, XDIR); sys.path.insert(0, ROOT)
import train_and_backtest as tb          # same feature code as the leakage-tested backtest
from common import am2p, units, in_band, eastern_date

EDGE_MIN = 0.05
BAND_FLOOR = -150
TEAM_ALL = os.path.join(XDIR, 'data', 'forward', 'puckline_team_all.pkl')  # separate from shared file overwritten by saves/shadow refresh


def norm(s):
    return unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().strip().lower()


def verify_frozen():
    """Refuse to score unless every file in FROZEN.sha1 matches. Returns None if OK, else an error string."""
    for ln in open(os.path.join(HERE, 'FROZEN.sha1')):
        if not ln.strip() or ln.startswith('#'):
            continue
        h, fn = ln.split()
        if hashlib.sha1(open(os.path.join(HERE, fn), 'rb').read()).hexdigest() != h:
            return f'FROZEN MISMATCH: {fn}'
    return None


def load_models():
    import lightgbm as lgb
    feats = json.load(open(os.path.join(HERE, 'features.json')))['features']
    return (feats, lgb.Booster(model_file=os.path.join(HERE, 'puckline_home.txt')),
            lgb.Booster(model_file=os.path.join(HERE, 'puckline_away.txt')))


def game_features(upcoming=None):
    """Paired game frame with strictly-prior team features. `upcoming`: list of dicts
    {key, date(YYYY-MM-DD ET), home, away} (full team names) appended as placeholder rows with no result.
    Returns (frame, team_name_map, data_through)."""
    df = pd.read_pickle(TEAM_ALL).copy()
    df['date'] = pd.to_datetime(df.gameDate)
    for c in ['goalsFor', 'goalsAgainst', 'shotsForPerGame', 'shotsAgainstPerGame']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df = df.dropna(subset=['goalsFor', 'goalsAgainst', 'gameId', 'teamAbbrev', 'date'])
    through = df.date.max().date()
    nm = {norm(n): a for n, a in df.drop_duplicates('teamFullName')[['teamFullName', 'teamAbbrev']].values}
    if upcoming:
        rows = []
        for u in upcoming:
            for side, tn, hr in (('h', u['home'], 'H'), ('a', u['away'], 'R')):
                rows.append(dict(gameId=u['key'], gameDate=u['date'], date=pd.Timestamp(u['date']),
                                 teamAbbrev=nm[norm(tn)], teamFullName=tn, homeRoad=hr, season=2026,
                                 goalsFor=np.nan, goalsAgainst=np.nan, shotsForPerGame=np.nan,
                                 shotsAgainstPerGame=np.nan))
        df = pd.concat([df, pd.DataFrame(rows)], ignore_index=True)
    df['gameId'] = df['gameId'].astype(str)
    df = df.sort_values(['date', 'gameId', 'teamAbbrev']).reset_index(drop=True)
    tmp = df.rename(columns={'teamAbbrev': 'playerId'})
    tmp = tb.add_rest_home(tmp)
    tmp = tb.rolling_asof(tmp, ['goalsFor', 'goalsAgainst', 'shotsForPerGame', 'shotsAgainstPerGame'],
                          windows=(5, 10, 20))
    df = tmp.rename(columns={'playerId': 'teamAbbrev'})
    g = tb.pair_games(df)
    g['home_name'] = g.gameId.map(df[df.homeRoad == 'H'].set_index('gameId').teamFullName)
    return g, nm, through


def predict(g, feats, mh, ma):
    g = g.copy()
    g['mu_home'] = np.clip(mh.predict(g[feats]), 1e-6, None)
    g['mu_away'] = np.clip(ma.predict(g[feats]), 1e-6, None)
    g['p_home_m15'] = tb.pois_cover_m15(g.mu_home.values, g.mu_away.values)
    g['p_away_m15'] = tb.pois_cover_m15(g.mu_away.values, g.mu_home.values)
    g['p_home_p15'] = 1 - g.p_away_m15
    g['p_away_p15'] = 1 - g.p_home_m15
    return g


def evaluate(row, ph, pa):
    """row: model probs; ph/pa = dict(home_price, away_price, home_line, away_line) from ONE snapshot.
    Returns (side_records, pick_or_None, skip_reason). Lines must be home -1.5/away +1.5 or home +1.5/away -1.5."""
    hl, al = ph['home_line'], ph['away_line']
    if None in (ph['home_price'], ph['away_price'], hl, al) or abs(hl) != 1.5 or hl != -al:
        return [], None, 'no valid +-1.5 pair'
    ih, ia = am2p(ph['home_price']), am2p(ph['away_price'])
    nvh, nva = ih / (ih + ia), ia / (ih + ia)
    mh = row.p_home_m15 if hl == -1.5 else row.p_home_p15
    ma = row.p_away_m15 if al == -1.5 else row.p_away_p15
    recs = []
    for side, line, price, mp, nv in (('home', hl, ph['home_price'], mh, nvh), ('away', al, ph['away_price'], ma, nva)):
        edge = mp - nv
        recs.append(dict(side=side, line=line, price=float(price), model_p=float(mp), nv_p=float(nv), edge=float(edge),
                         eligible=bool(edge >= EDGE_MIN and price >= BAND_FLOOR)))
    el = [r for r in recs if r['eligible']]
    return recs, (max(el, key=lambda r: r['edge']) if el else None), None

"""Loaders. Every function returns a fresh DataFrame and never writes to the repo (only research/kit/.cache/).

lines()          graded player lines (one row per slate x player x line), with outcome, D and close no-vig, model fields
side_view(df, s) per-side columns (hit, nv, pm, edge, model_edge, clv) for side 'OVER' / 'UNDER' / 'MODEL' (champion-favored)
majority()       5+ of 7 list sides (majority/graded_sides.csv) joined to graded D/close, first list per side
logs()           skater game logs, all seasons (box: data/s<yr>.pkl; public clone: ../data/nhl/<yr>/skater_shots.parquet)
votes()          the 7 test votes rebuilt per pass and side (see votes.py), earliest pass per side, joined to outcomes
"""
import glob, os
import numpy as np, pandas as pd
from .paths import NHL, REPO, nhl

GRADED_COLS = None  # keep every column the graded files have


def _slates(folder, since, until):
    out = []
    for f in sorted(glob.glob(os.path.join(folder, '2026[01][0-9][0-9][0-9].csv')) +
                    glob.glob(os.path.join(folder, '2027[01][0-9][0-9][0-9].csv'))):
        s = os.path.basename(f)[:8]
        if since <= s <= until:
            out.append((s, f))
    return out


def lines(since='20261017', until='99999999', statuses=('OK',), rebuilt=False, add_logs=True):
    """Graded lines. statuses=('OK',) needs a close; use ('OK','VOID_noC') for edge-only work.
    rebuilt=True also reads graded/rebuilt/ (after-the-fact rebuilds: fine for fitting, never forward evidence).
    Adds: slate, week (Mon-Sun), y (1 if over hit), rebuilt flag, and pos/team/opp/home from the game logs."""
    fr = []
    for s, f in _slates(nhl('graded'), since, until):
        d = pd.read_csv(f); d['slate'] = s; d['rebuilt'] = False; fr.append(d)
    if rebuilt:
        have = {s for s, _ in _slates(nhl('graded'), since, until)}
        for s, f in _slates(nhl('graded', 'rebuilt'), since, until):
            if s not in have:
                d = pd.read_csv(f); d['slate'] = s; d['rebuilt'] = True; fr.append(d)
    if not fr:
        return pd.DataFrame()
    G = pd.concat(fr, ignore_index=True)
    G = G[G.status.isin(statuses) & G.actual.notna() & G.nv_over.between(0.01, 0.99)].copy()
    G = G.sort_values(['slate', 'gameId', 'nhl_id', 'line']).drop_duplicates(['slate', 'nhl_id', 'line'])
    G['y'] = (G.actual > G.line).astype(int)
    G['week'] = pd.to_datetime(G.slate, format='%Y%m%d').dt.to_period('W-SUN').astype(str)
    G['gameId'] = G.gameId.astype('int64')
    if add_logs:
        L = logs(seasons=[2026], cols=['playerId', 'gameId', 'positionCode', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad'])
        G = G.merge(L.rename(columns={'playerId': 'nhl_id'}), on=['nhl_id', 'gameId'], how='left')
        G['pos'] = np.where(G.positionCode == 'D', 'D', np.where(G.positionCode.notna(), 'F', None))
    return G.reset_index(drop=True)


def side_view(df, side='MODEL', edge_cut=None):
    """Per-side columns. side: 'OVER', 'UNDER', 'MODEL' (side the champion favors) or a column name holding OVER/UNDER.
    Adds side, hit, nv (no-vig of the side at D), pm (champion prob of the side), edge (hit - nv), model_edge (pm - nv),
    clv (close minus D no-vig toward the side, only status OK and same line). If edge_cut is given, rows with
    model_edge < edge_cut are dropped (e.g. 0.04 for the 'model edge 4+' rule); by default nothing is dropped."""
    X = df.copy()
    if side == 'MODEL':
        X['side'] = np.where(X.p_model_over >= X.nv_over, 'OVER', 'UNDER')
    elif side in ('OVER', 'UNDER'):
        X['side'] = side
    else:
        X['side'] = X[side].str.upper()
    o = X.side.eq('OVER')
    X['hit'] = np.where(o, X.actual > X.line, X.actual < X.line).astype(int)
    X['nv'] = np.where(o, X.nv_over, 1 - X.nv_over)
    X['pm'] = np.where(o, X.p_model_over, 1 - X.p_model_over)
    X['edge'] = X.hit - X.nv
    X['model_edge'] = X.pm - X.nv
    same = X.status.eq('OK') & np.isclose(X.line_C, X.line) & X.nv_over_C.notna()
    X['clv'] = np.where(same, np.where(o, X.nv_over_C - X.nv_over, X.nv_over - X.nv_over_C), np.nan)
    return X if edge_cut is None else X[X.model_edge >= edge_cut].copy()


def majority(since='20261105', until='99999999', min_agree=5):
    """5+ of 7 list sides (first list each side appeared on), joined to graded D/close. Edge counts OK and VOID_noC."""
    S = pd.read_csv(nhl('majority', 'graded_sides.csv'), dtype={'date': str, 'list_id': str})
    S = S[(S.date >= since) & (S.date <= until) & (S.agrees_n >= min_agree) & S.result.isin(['W', 'L'])]
    S = S.sort_values(['date', 'list_id']).drop_duplicates(['date', 'nhl_id', 'side', 'line'])
    G = lines(since, until, statuses=('OK', 'VOID_noC'), add_logs=True)
    keep = ['slate', 'nhl_id', 'line', 'gameId', 'nv_over', 'nv_over_C', 'line_C', 'status', 'actual', 'y', 'week',
            'p_model_over', 'mu', 'pos', 'teamAbbrev', 'homeRoad']
    X = S.rename(columns={'date': 'slate', 'actual': 'actual_list', 'gameId': 'gameId_list'}).merge(
        G[[c for c in keep if c in G]], on=['slate', 'nhl_id', 'line'], how='inner')
    X = side_view(X, side='side')
    return X.reset_index(drop=True)


def logs(seasons=(2021, 2022, 2023, 2024, 2025, 2026), cols=None):
    """Skater game logs, regular season. Box layout first (nhl-sog/data/s<yr>.pkl), else the public parquet export."""
    parts = []
    for y in seasons:
        pk = nhl('data', f's{y}.pkl')
        pq = os.path.join(REPO, 'data', 'nhl', str(y), 'skater_shots.parquet')
        if os.path.exists(pk):
            d = pd.read_pickle(pk)
        elif os.path.exists(pq):
            d = pd.read_parquet(pq)
        else:
            raise FileNotFoundError(f'no game logs for season {y}')
        if 'season' not in d:
            d['season'] = y
        parts.append(d if cols is None else d[[c for c in cols if c in d.columns]])
    df = pd.concat(parts, ignore_index=True).drop_duplicates(['playerId', 'gameId'])
    if 'gameDate' in df:
        df['gameDate'] = df.gameDate.astype(str).str[:10]
        df = df.sort_values(['gameDate', 'gameId'])
    return df.reset_index(drop=True)


def votes(rebuild=False, since='20261017'):
    """The 7 votes for every side the model scored (earliest pass per slate x player x line x side), with outcomes.
    Columns sig_champ ... sig_move (+1 / 0 / -1), agrees (count of +1), plus side_view columns. Cached in .cache/."""
    from . import votes as _v
    V = _v.by_pass(rebuild=rebuild, since=since)
    V['_ord'] = V.hhmm.fillna('').replace('', '9999')
    V = V.sort_values(['date', '_ord']).drop_duplicates(['date', 'nhl_id', 'line', 'side']).drop(columns='_ord')
    G = lines(since, statuses=('OK', 'VOID_noC', 'VOID_pulled_before_close'), add_logs=True)
    keep = ['slate', 'nhl_id', 'line', 'gameId', 'nv_over', 'nv_over_C', 'line_C', 'status', 'actual', 'y', 'week',
            'p_model_over', 'mu', 'pos', 'teamAbbrev', 'homeRoad', 'toi_r5', 'pptoi_r5']
    B = V.rename(columns={'date': 'slate', 'gameId': 'gameId_pass'}).merge(G[[c for c in keep if c in G]],
                                                                         on=['slate', 'nhl_id', 'line'], how='inner')
    B = side_view(B, side='side')
    B['agrees'] = B.agrees_rec
    return B.reset_index(drop=True)

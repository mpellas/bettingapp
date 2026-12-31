"""Snap-count participation checks for NFL paper grading (added 2026-12-31, user approved Dec 31, 2026; paper only).

Uses the local nflverse snap counts (data/cache/raw/snap_counts_2026.parquet) joined to ESPN athlete ids through
data/cache/players.parquet (pfr_id), with a normalized name + team fallback. No network calls.

Returns, for a player-game: dict(found, offense, defense, st, total) or None when snap counts for that week are not
loaded yet (callers then keep their existing grade).
"""
from __future__ import annotations
import re, unicodedata
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / 'data' / 'cache' / 'raw' / 'snap_counts_2026.parquet'
PLAYERS = ROOT / 'data' / 'cache' / 'players.parquet'
TEAMMAP = {'WSH': 'WAS', 'LAR': 'LA', 'JAC': 'JAX'}
OFFENSE_MARKETS = {'pass_yds', 'rush_yds', 'rec_yds', 'reception_yds', 'receptions', 'rush_att', 'longest_rec', 'longest_rush',
                   'rush_rec_yds', 'pass_rush_yds', 'pass_att', 'pass_cmp', 'pass_td', 'pass_int'}
_cache: dict = {}


def norm(s) -> str:
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def _load():
    if 'sn' in _cache:
        return _cache
    sn = pd.read_parquet(SNAP)
    pl = pd.read_parquet(PLAYERS)
    p2e = {}
    for r in pl.dropna(subset=['pfr_id', 'espn_id']).itertuples():
        p2e[str(r.pfr_id)] = str(int(float(r.espn_id)))
    by_espn, by_name = {}, {}
    for r in sn.itertuples():
        wk = int(r.week)
        vals = dict(found=True, offense=float(r.offense_snaps or 0), defense=float(r.defense_snaps or 0),
                    st=float(r.st_snaps or 0))
        vals['total'] = vals['offense'] + vals['defense'] + vals['st']
        e = p2e.get(str(r.pfr_player_id))
        if e:
            by_espn[(e, wk)] = vals
        by_name.setdefault((norm(r.player), wk), []).append((TEAMMAP.get(r.team, r.team), vals))
    _cache.update(sn=sn, by_espn=by_espn, by_name=by_name, weeks=set(int(w) for w in sn.week.unique()),
                  games_by_week={int(w): set(g.game_id) for w, g in sn.groupby('week')})
    return _cache


def week_loaded(week: int) -> bool:
    return int(week) in _load()['weeks']


def participation(week, espn_id=None, name=None, team=None):
    """Snap participation for one player-week. None = snap counts for that week not available (unknown)."""
    c = _load()
    wk = int(week)
    if wk not in c['weeks']:
        return None
    if espn_id is not None and str(espn_id) not in ('', 'nan'):
        try:
            e = str(int(float(espn_id)))
        except (TypeError, ValueError):
            e = str(espn_id)
        if (e, wk) in c['by_espn']:
            return c['by_espn'][(e, wk)]
    if name is not None:
        cands = c['by_name'].get((norm(name), wk), [])
        if team is not None:
            t = TEAMMAP.get(str(team), str(team))
            same = [v for tm, v in cands if tm == t]
            if len(same) == 1:
                return same[0]
        if len(cands) == 1:
            return cands[0][1]
    # not listed (or ambiguous) in that week's snap counts: unknown, keep the existing grade
    return None


def offensive_prop_void_reason(week, market, player_name=None, espn_id=None, name=None, team=None):
    """Reason string if an offensive prop should be void on snap evidence, else None.
    Void ONLY when snap counts show 0 snaps of every kind (offense, defense and special teams).
    Special-teams-only and defense-only players played and grade normally (0 if no stat row), per the Dec 15, 2026 rule."""
    if market not in OFFENSE_MARKETS:
        return None
    p = participation(week, espn_id=espn_id, name=name, team=team)
    if p is None:
        return None
    if p['offense'] == 0 and p['defense'] == 0 and p['st'] == 0:
        return 'did not play (0 snaps in nflverse snap counts)'
    return None

#!/usr/bin/env python3
"""Grade the logged NFL majority-pass sides (agrees_n >= 4 of 7, DraftKings price present) - paper only, display/record only.

    cd /workspace/nfl-props && .venv/bin/python sidecars/evidence/majority/grade_majority_nfl.py --season 2026 --week 13

Reads majority/wk<N>_*_sides.csv (written by sidecars/evidence/majority_list.py), grades each side whose game is FINAL against
actual yards (ESPN box score by athlete id; nflverse weekly stats as fallback) at the logged DraftKings price, and appends new
rows to majority/graded_sides.csv (idempotent by side key; never re-grades, never edits a graded row). A player whose game is missing from his ESPN athlete gamelog is VOID (no action; rule changed Dec 15, 2026, user approved);
a player who played but has no row in the stat table grades with 0 (before: voided), a tie is a push. Prints tonight's (this PT date's) and cumulative records for
5+ of 7 and exactly 5 of 7, overall and inside the price band only (in band = DK price not worse than -150), with W-L, units and
the average break-even. 4-of-7 sides are graded and logged but only printed with --show-4.
The forward ledger starts at week 13 (Dec 6, 2026); earlier weeks need --ledger <scratch> (dry runs). 0 Odds API credits."""
import argparse, datetime as dt, glob, json, os, sys, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); EVD = os.path.dirname(HERE); ROOT = os.path.abspath(os.path.join(EVD, '..', '..'))
sys.path.insert(0, EVD)
import majority_list as ML
from zoneinfo import ZoneInfo
PT = ZoneInfo('America/Los_Angeles'); UTC = dt.timezone.utc
SUMMARY = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event='
CAT = {'pass_yds': ('passing', 'passingYards'), 'rush_yds': ('rushing', 'rushingYards'), 'rec_yds': ('receiving', 'receivingYards')}
STAT = {'pass_yds': 'passing_yards', 'rush_yds': 'rushing_yards', 'rec_yds': 'receiving_yards'}
LCOLS = ['season', 'week', 'group', 'game_id', 'game', 'team', 'player', 'player_id', 'market', 'prop_type', 'line', 'side', 'book', 'dk_price', 'band',
         'agrees_n', 'disagrees_n', 'n_data', 'agrees_all_n', 'tests_all_n', 'n_data_all', 'on_card', 'actual', 'result', 'units', 'actual_source',
         'sides_file', 'graded_at_utc', 'grade_date_pt']

def payout(p): p = float(p); return 100 / abs(p) if p < 0 else p / 100
def breakeven(p): p = float(p); return abs(p) / (abs(p) + 100) if p < 0 else 100 / (p + 100)
def units(u): return f'{u:+.2f}u'

def fetch_box(espn, boxdir, offline=False):
    """ESPN summary for a FINAL game, cached only once final. Returns (summary|None, completed)."""
    p = os.path.join(boxdir, f'{espn}.json')
    if os.path.exists(p):
        s = json.load(open(p)); return s, True
    if offline: return None, False
    try:
        req = urllib.request.Request(SUMMARY + espn, headers={'User-Agent': 'Mozilla/5.0 (majority-grader/1.0)'})
        s = json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print(f'[grade] ESPN summary {espn} failed: {e}'); return None, False
    st = (((s.get('header') or {}).get('competitions') or [{}])[0].get('status') or {}).get('type') or {}
    n = sum(len(x.get('athletes') or []) for t in (s.get('boxscore') or {}).get('players') or [] for x in t.get('statistics') or [])
    if not st.get('completed') or n == 0: return (s if st.get('completed') else None), bool(st.get('completed')) and n > 0
    os.makedirs(boxdir, exist_ok=True); json.dump(s, open(p, 'w')); return s, True

def espn_actual(s, espn_athlete, market):
    cat, key = CAT[market]
    for t in (s.get('boxscore') or {}).get('players') or []:
        for x in t.get('statistics') or []:
            if x.get('name') != cat: continue
            keys = x.get('keys') or []
            for a in x.get('athletes') or []:
                if str((a.get('athlete') or {}).get('id')) == str(espn_athlete):
                    try: return float(dict(zip(keys, a.get('stats') or [])).get(key, 0) or 0)
                    except (TypeError, ValueError): return 0.0
    return None

GAMELOG = 'https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/%s/gamelog'

def played_per_gamelog(espn_athlete, espn_event):
    """VOID RULE (changed Dec 15, 2026, user approved): a side is void ONLY when the game is missing from the player's ESPN
    athlete gamelog. True = game in gamelog (he played: settle with 0 for a stat with no row), False = missing, None = unchecked."""
    try:
        req = urllib.request.Request(GAMELOG % int(float(espn_athlete)), headers={'User-Agent': 'Mozilla/5.0 (majority-grader/1.0)'})
        d = json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print(f'[grade] gamelog {espn_athlete} failed: {e}'); return None
    if not isinstance(d, dict) or 'events' not in d: return None
    return str(espn_event) in {str(x) for x in (d.get('events') or {})}

def _snap_void(week, market, player, team, espn_id):
    """Snap-count void reason (2026-12-31) or None. See sidecars/grading_fixes/snap_participation.py."""
    try:
        sys.path.insert(0, os.path.join(ROOT, 'sidecars', 'grading_fixes'))
        import snap_participation as _sp
        return _sp.offensive_prop_void_reason(week, market, player_name=player, espn_id=espn_id, name=player, team=team)
    except Exception as e:
        print(f'[grade] snap participation check {player}: {e}'); return None

def nflverse_stats(S):
    p = os.path.join(EVD, 'cache', f'stats_player_week_{S}.parquet')
    return pd.read_parquet(p) if os.path.exists(p) else pd.DataFrame(columns=['player_id', 'week', 'season_type'])

def band_stats(d):
    d = d[d.result.isin(['W', 'L', 'P'])]
    w, l, p = int((d.result == 'W').sum()), int((d.result == 'L').sum()), int((d.result == 'P').sum())
    if len(d) == 0: return 'no graded sides yet'
    u = float(d.units.sum()); wl = w + l; be = float(np.mean([breakeven(x) for x in d.dk_price]))
    return f"{w}-{l}" + (f"-{p}" if p else '') + f", {units(u)}, " + (f"{w / wl * 100:.1f}%" if wl else 'n/a') + f" vs {be * 100:.1f}% avg break-even"

def record_block(L, title):
    out = [title]
    for lab, m in (('5+ of 7', L.agrees_n >= 5), ('exactly 5 of 7', L.agrees_n == 5)):
        a, b = L[m], L[m & (L.band == 'in')]
        nv = int((a.result == 'V').sum())
        out.append(f'  {lab}: all prices {band_stats(a)}' + (f' ({nv} void)' if nv else '') + f'; inside the band only {band_stats(b)}')
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--season', type=int, required=True); ap.add_argument('--week', type=int, required=True)
    ap.add_argument('--sides-dir', default=HERE); ap.add_argument('--ledger', default=os.path.join(HERE, 'graded_sides.csv'))
    ap.add_argument('--show-4', action='store_true'); ap.add_argument('--offline', action='store_true', help='use cached box scores only')
    a = ap.parse_args(); S, W = a.season, a.week
    forward = os.path.abspath(a.ledger) == os.path.join(HERE, 'graded_sides.csv')
    if forward and W < ML.FORWARD_START_WEEK: sys.exit(f'refusing: week {W} < {ML.FORWARD_START_WEEK}; the forward ledger starts at week {ML.FORWARD_START_WEEK}. Use --ledger <scratch> for dry runs.')
    os.makedirs(os.path.dirname(os.path.abspath(a.ledger)), exist_ok=True)
    now = dt.datetime.now(UTC); today = now.astimezone(PT).strftime('%Y-%m-%d')
    old = pd.read_csv(a.ledger, dtype={'player_id': str, 'game_id': str, 'group': str}) if os.path.exists(a.ledger) else pd.DataFrame(columns=LCOLS)
    done = set(old.apply(ML.skey, axis=1)) if len(old) else set()
    fs = sorted(glob.glob(os.path.join(a.sides_dir, f'wk{W}_*_sides.csv')))
    if not fs: sys.exit(f'no sides files wk{W}_*_sides.csv in {a.sides_dir} (majority_list.py not run for week {W})')
    X = pd.concat([pd.read_csv(f, dtype={'player_id': str, 'game_id': str, 'group': str}).assign(sides_file=os.path.basename(f)) for f in fs], ignore_index=True)
    X = X[X.scored.astype(str).str.lower().eq('true') & (X.agrees_n >= 4) & X.book.astype(str).str.lower().eq('draftkings') & X.dk_price.notna()].copy()
    X['_k'] = X.apply(ML.skey, axis=1); X = X.drop_duplicates('_k', keep='last')
    todo = X[~X._k.isin(done)]
    KO = ML.kickoff_map(S, W); names_espn = pd.read_parquet(os.path.join(ROOT, 'data', 'cache', 'raw', 'players.parquet')).set_index('gsis_id').espn_id.to_dict()
    boxdir = os.path.join(a.sides_dir, 'box'); boxes = {}; nv = None; new = []; pending = 0
    for r in todo.itertuples():
        g = KO.get(r.game_id)
        if not g or g['kick'] > now or not g['espn']: pending += 1; continue
        if g['espn'] not in boxes: boxes[g['espn']] = fetch_box(g['espn'], boxdir, a.offline)
        s, final = boxes[g['espn']]
        if not final: pending += 1; continue
        eid = names_espn.get(r.player_id); act, src = None, 'ESPN box score ' + g['espn']
        if s is not None and pd.notna(eid): act = espn_actual(s, int(float(eid)), r.market)
        if act is None:
            nv = nflverse_stats(S) if nv is None else nv
            m = nv[(nv.player_id == r.player_id) & (nv.week == W)] if len(nv) else nv
            if len(m): act, src = float(m[STAT[r.market]].fillna(0).iloc[0]), f'nflverse stats_player_week_{S}'
        if act is None and pd.notna(eid) and played_per_gamelog(eid, g['espn']):
            act, src = 0.0, src + ' (played, no row in stat table: 0; ESPN gamelog)'
        if act is None: res, u, src = 'V', 0.0, src + ' (player not in box score and game not in ESPN gamelog: void)'
        elif act == r.line: res, u = 'P', 0.0
        else:
            win = (act > r.line) if r.side == 'OVER' else (act < r.line); res, u = ('W', payout(r.dk_price)) if win else ('L', -1.0)
        if res in ('W', 'L', 'P'):
            # 2026-12-31 snap-count participation check (user approved Dec 31, 2026; paper only): void an offensive prop when
            # nflverse snap counts show 0 offensive, defensive and special-teams snaps.
            _vr = _snap_void(W, r.market, r.player, r.team, eid)
            if _vr: res, u, src = 'V', 0.0, src + f' ({_vr}: void)'
        new.append(dict(season=S, week=W, group=r.group, game_id=r.game_id, game=r.game, team=r.team, player=r.player, player_id=r.player_id, market=r.market,
                        prop_type=r.prop_type, line=r.line, side=r.side, book=r.book, dk_price=r.dk_price, band=r.band, agrees_n=int(r.agrees_n),
                        disagrees_n=r.disagrees_n, n_data=r.n_data, agrees_all_n=r.agrees_all_n, tests_all_n=r.tests_all_n, n_data_all=r.n_data_all,
                        on_card=r.on_card, actual=act, result=res, units=round(u, 4), actual_source=src, sides_file=r.sides_file,
                        graded_at_utc=now.strftime('%Y-%m-%dT%H:%M:%SZ'), grade_date_pt=today))
    L = pd.concat([old, pd.DataFrame(new)], ignore_index=True).reindex(columns=LCOLS) if new else old.reindex(columns=LCOLS)
    if new: tmp = a.ledger + '.tmp'; L.to_csv(tmp, index=False); os.replace(tmp, a.ledger)
    print(f'NFL majority-pass grading - season {S} week {W}: {len(new)} newly graded, {len(todo) - len(new)} pending (game not final / not captured), '
          f'{len(X) - len(todo)} already in ledger; ledger {a.ledger}')
    T = L[L.grade_date_pt.astype(str) == today]
    nt = T[T.agrees_n >= 5].sort_values(['game', 'player'])
    if nt.empty: print('No 5+ of 7 side graded tonight.')
    else:
        print('Graded tonight, 5+ of 7:')
        for _, r in nt.iterrows():
            res = {'W': 'WIN', 'L': 'LOSS', 'P': 'PUSH', 'V': 'VOID'}[r.result]
            tot = int(r.tests_all_n) if pd.notna(r.tests_all_n) else '?'
            act = 'not in box score' if pd.isna(r.actual) else f'{r.actual:g} yds'
            print(f"  {r.player} ({r.team}), {r.game}, {r.side} {r.line:g} {r.prop_type} @ DK {ML.fmt_price(r.dk_price)} ({'in' if r.band == 'in' else 'OUT of'} band), "
                  f"{int(r.agrees_n)} of 7 / {int(r.agrees_all_n)} of {tot} with extras: {act} -> {res} {units(r.units)}")
    for line in record_block(T, "Tonight's record (graded this PT date):") + record_block(L, 'Cumulative forward record' + (' (scratch ledger)' if not forward else '') + ':'): print(line)
    if a.show_4:
        f4 = L[L.agrees_n == 4]; print(f'  4 of 7 (logged only): all prices {band_stats(f4)}; inside the band only {band_stats(f4[f4.band == "in"])}')
    print('Paper only; majority sides stay off the real card unless they clear every gate. Voids/pushes excluded from W-L.')

if __name__ == '__main__': main()

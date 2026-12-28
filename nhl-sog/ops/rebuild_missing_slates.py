"""Rebuild missing Oct/Nov 2026 NHL SOG slates strictly point-in-time (gameDate < target_date, zero lookahead).
Writes graded/rebuilt/YYYYMMDD_rebuilt.csv (with rebuilt=True and capture_tag) and graded/rebuilt/SUMMARY.md.
Never touches live graded/ or picks/ files.

Usage: python3 ops/rebuild_missing_slates.py
"""
import glob, json, os, re, sys, unicodedata
import numpy as np, pandas as pd, requests
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import features as F

TARGETS = [
    '20261021', '20261022', '20261023', '20261030',
    '20261106', '20261107', '20261108', '20261113', '20261114', '20261115',
]
TAG_PRIORITY = {'D': 0, 'ADHOC': 1, 'C': 2}
OUT_DIR = os.path.join(ROOT, 'graded', 'rebuilt')
os.makedirs(OUT_DIR, exist_ok=True)

norm = lambda x: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower())


def match_game(games, home, away):
    for g in games:
        hn, an = g['homeTeam']['name']['default'], g['awayTeam']['name']['default']
        if (hn in home and an in away) or (hn in away and an in home):
            return g
    for g in games:
        if g['homeTeam']['name']['default'] in (home or ''):
            return g
    return None


def main():
    h = open('models/CURRENT').read().strip()
    meta = json.load(open(f'models/model_{h}.json'))
    m = F.lgb.Booster(model_file=f'models/model_{h}.txt')
    k = meta['k']
    full_hist = F.load()
    s2026 = pd.read_pickle('data/s2026.pkl')

    by_date = {d: {} for d in TARGETS}
    for fp in sorted(glob.glob('captures/*/*.json')):
        bn = os.path.basename(fp)
        mm = re.search(r'_([A-Z]+)\.json$', bn)
        if not mm:
            continue
        tag = mm.group(1)
        if tag not in TAG_PRIORITY:
            continue
        try:
            j = json.load(open(fp))
        except Exception:
            continue
        if not j.get('sog_lines') or not j.get('start_utc'):
            continue
        st = pd.Timestamp(j['start_utc'])
        cap = pd.Timestamp(j['captured_utc']) if j.get('captured_utc') else None
        if cap is not None and cap >= st:
            continue  # strictly pregame captures only
        pt_d = st.tz_convert('America/Los_Angeles').strftime('%Y%m%d')
        if pt_d not in by_date:
            continue
        ev = str(j['event'])
        cur = by_date[pt_d].get(ev)
        if cur is None or TAG_PRIORITY[tag] < TAG_PRIORITY[cur[0]]:
            by_date[pt_d][ev] = (tag, fp, j)

    summary_rows = []
    for date in TARGETS:
        iso = f'{date[:4]}-{date[4:6]}-{date[6:]}'
        evs = by_date[date]
        if not evs:
            summary_rows.append(dict(date=date, iso=iso, status='no_saved_captures', events=0, rows=0, ok_rows=0, tags='-'))
            continue

        hist = full_hist[full_hist.gameDate < iso].reset_index(drop=True)
        assert (hist.gameDate < iso).all(), f'Leakage detected on {iso}!'

        games = requests.get(f'https://api-web.nhle.com/v1/score/{iso}', timeout=30).json().get('games', [])
        rows, lines = [], []
        tags_used = set()
        for ev, (tag, fp, d) in sorted(evs.items()):
            g = match_game(games, d.get('home', ''), d.get('away', ''))
            if not g:
                continue
            ha, aa = g['homeTeam']['abbrev'], g['awayTeam']['abbrev']
            tags_used.add(tag)
            for l in d['sog_lines']:
                if not l.get('nhl_id'):
                    continue
                last = hist[hist.playerId == l['nhl_id']].tail(1)
                if last.empty:
                    continue
                team = last.teamAbbrev.iloc[0]
                for tname, lu in d.get('lineups', {}).items():
                    if any(norm(p['name']) == norm(l['player']) for p in lu.get('players', [])):
                        team = ha if g['homeTeam']['name']['default'] in tname else aa if g['awayTeam']['name']['default'] in tname else team
                home = 1 if team == ha else 0 if team == aa else None
                if home is None:
                    continue
                rows.append(dict(playerId=l['nhl_id'], gameId=g['id'], gameDate=iso, date=pd.Timestamp(iso),
                                 teamAbbrev=team, opponentTeamAbbrev=aa if home else ha, home=home,
                                 homeRoad='H' if home else 'R', D=int(last.D.iloc[0]),
                                 positionCode=last.positionCode.iloc[0], season=2026))
                lines.append(dict(l, event=d['event'], game=d['name'], gameId=g['id'],
                                  captured_utc=d.get('captured_utc', ''), capture_tag=tag,
                                  capture_file=os.path.relpath(fp, ROOT)))

        if not rows:
            summary_rows.append(dict(date=date, iso=iso, status='no_matched_lines', events=len(evs), rows=0, ok_rows=0, tags=','.join(sorted(tags_used))))
            continue

        syn = pd.DataFrame(rows).drop_duplicates(['playerId', 'gameId'])
        X = F.feats(pd.concat([hist, syn], ignore_index=True))
        X = X[X.gameId.isin(syn.gameId) & X.shots.isna()].set_index('playerId')
        L = pd.DataFrame(lines)
        L['mu'] = m.predict(X.loc[L.nhl_id, meta['features']])
        for c in ['n_prior', 'toi_r5', 'toi_r30', 'pptoi_r5', 'pptoi_r30', 'opp_sa_r20', 'sog60_r10']:
            L[c] = X.loc[L.nhl_id, c].values
        L['p_model_over'] = 1 - stats.nbinom.cdf(np.floor(L.line), k, k / (k + L.mu))
        L['p_blend_over'] = 0.95 * L.nv_over + 0.05 * L.p_model_over
        dec = lambda a: np.where(a.astype(float) < 0, 1 + 100 / -a.astype(float), 1 + a.astype(float) / 100)
        L['ev_over'] = L.p_blend_over * dec(L.over) - 1
        L['ev_under'] = (1 - L.p_blend_over) * dec(L.under) - 1
        L['model_hash'] = h
        L['rebuilt'] = True

        day_box = s2026[s2026.gameDate.astype(str).str[:10] == iso]
        box = {(int(r.playerId), int(r.gameId)): float(r.shots) for r in day_box.itertuples()}
        games_with_box = set(day_box.gameId.astype(int))
        actuals, statuses = [], []
        for r in L.itertuples():
            y = box.get((int(r.nhl_id), int(r.gameId)))
            actuals.append(y)
            if y is not None:
                statuses.append('OK')
            else:
                statuses.append('VOID_dnp' if int(r.gameId) in games_with_box else 'PENDING_no_box')
        L['actual'] = actuals
        L['status'] = statuses

        out_fp = os.path.join(OUT_DIR, f'{date}_rebuilt.csv')
        L.to_csv(out_fp, index=False)
        ok_n = int((L.status == 'OK').sum())
        summary_rows.append(dict(date=date, iso=iso, status='rebuilt', events=len(evs), rows=len(L),
                                 ok_rows=ok_n, tags=','.join(sorted(tags_used))))
        print(f'{date}: rebuilt {len(L)} rows ({ok_n} OK, {len(evs)} events, tags={sorted(tags_used)}) -> {os.path.relpath(out_fp, ROOT)}')

    md = [
        '# Rebuilt Missing Oct/Nov 2026 Slates (Non-Forward)',
        '',
        'Generated 2026-12-25 by `ops/rebuild_missing_slates.py`.',
        'Every prediction uses strictly point-in-time history (`gameDate < slate_date`, zero lookahead) and frozen model `c3ab760178`.',
        'All files carry `rebuilt=True` and live under `graded/rebuilt/`, completely separate from the pure forward `graded/` ledger.',
        '',
        '| Date | ISO | Status | Events | Total Rows | OK Graded | Capture Tags |',
        '|---|---|---|---:|---:|---:|---|',
    ]
    tot_r = tot_ok = n_reb = 0
    for r in summary_rows:
        md.append(f"| {r['date']} | {r['iso']} | {r['status']} | {r['events']} | {r['rows']} | {r['ok_rows']} | {r['tags']} |")
        tot_r += r['rows']; tot_ok += r['ok_rows']
        if r['status'] == 'rebuilt': n_reb += 1
    md += [
        '',
        f'**Totals**: {n_reb} of {len(TARGETS)} dates rebuilt ({tot_r} rows, {tot_ok} OK graded); {len(TARGETS) - n_reb} dates had no saved DK SOG captures.',
    ]
    open(os.path.join(OUT_DIR, 'SUMMARY.md'), 'w').write('\n'.join(md) + '\n')
    print('\n'.join(md))


if __name__ == '__main__':
    main()

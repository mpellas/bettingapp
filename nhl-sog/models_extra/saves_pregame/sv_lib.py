"""Shared code for the NHL total-saves PREGAME paper scorer. PAPER ONLY. Rules: RULES.md. Hashes: FROZEN.sha1.
Reuses, unchanged, the frozen shadow-model pieces: models_extra/models/saves.txt (+saves.json), the feature code in
train_and_backtest.py (load_saves, prior_bias, p_over, attach_prices_and_pick) and grade_shadow.frozen_predict /
model_check. Nothing in those files is edited here."""
import os, sys, json, hashlib, unicodedata, importlib.util, subprocess, datetime as dt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
XDIR = os.path.dirname(HERE)            # models_extra
ROOT = os.path.dirname(XDIR)            # nhl-sog
sys.path.insert(0, XDIR); sys.path.insert(0, ROOT)
import train_and_backtest as tb          # noqa: E402  (chdir's to ROOT, same as grade_shadow)
import grade_shadow as gs                # noqa: E402
from common import am2p, units, in_band, eastern_date  # noqa: E402

FWD = gs.FWD
GOALIE_ALL = os.path.join(FWD, 'goalie_all.pkl')
TEAM_ALL = os.path.join(FWD, 'team_all.pkl')
PH_BASE = 9_000_000_000                  # placeholder gameId base (real NHL ids are ~2.0e9)
GOALIE_LOG_PY = '/workspace/tester2-review/goalie_log_20261129/goalie_log.py'
GOALIE_LOG_CSV = '/workspace/tester2-review/goalie_log_20261129/goalie_log.csv'
sys.path.insert(0, os.path.join(ROOT, 'extra_markets'))
import grade_extra_nhl as gx             # noqa: E402  lines_of() = the same side/price parsing the nightly grade uses


def norm(s):
    return unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().strip().lower()


def verify_frozen():
    """None if OK, else an error string. Checks FROZEN.sha1 (scorer, grader, lib, rules) and the saves model hash."""
    p = os.path.join(HERE, 'FROZEN.sha1')
    if not os.path.exists(p):
        return 'FROZEN.sha1 missing'
    for ln in open(p):
        if not ln.strip() or ln.startswith('#'):
            continue
        h, fn = ln.split()
        if hashlib.sha1(open(os.path.join(HERE, fn), 'rb').read()).hexdigest() != h:
            return f'FROZEN MISMATCH: {fn}'
    ok, md5 = gs.model_check('saves')
    if not ok:
        return f'saves model file {md5[:8]} is not the one in backtest_results.json'
    return None


# ---------------------------------------------------------------- features / model
def build_predictions(ups, cutoff=None):
    """ups: list of dict(playerId, team, opp, home(bool), date 'YYYY-MM-DD' ET, key). Appends a placeholder
    goalie-game and the two placeholder team rows for each upcoming game to the forward data (rows dated BEFORE
    `cutoff` only when given, for validation), then runs the frozen feature code + frozen model. The placeholder's
    own values are never used (all features are strictly-prior rolling stats). Returns (pred_frame with mu for
    'saves' and 'saves_bc', k, data_through)."""
    g = pd.read_pickle(GOALIE_ALL); t = pd.read_pickle(TEAM_ALL)
    if cutoff:
        g = g[g.gameDate < cutoff]; t = t[t.gameDate < cutoff]
    through = str(g.gameDate.max())
    grows, trows = [], []
    for i, u in enumerate(ups):
        gid = PH_BASE + int(u['key'])
        grows.append(dict(playerId=int(u['playerId']), gameId=gid, gameDate=u['date'], goalieFullName=u.get('name'),
                          teamAbbrev=u['team'], opponentTeamAbbrev=u['opp'], homeRoad='H' if u['home'] else 'R',
                          saves=0, shotsAgainst=0, goalsAgainst=0, timeOnIce=3600, gamesStarted=1, season=2026))
        for tm, op, hr in ((u['team'], u['opp'], 'H' if u['home'] else 'R'), (u['opp'], u['team'], 'R' if u['home'] else 'H')):
            trows.append(dict(gameId=gid, gameDate=u['date'], teamAbbrev=tm, opponentTeamAbbrev=op, homeRoad=hr,
                              shotsForPerGame=0.0, shotsAgainstPerGame=0.0, goalsFor=0, goalsAgainst=0, season=2026))
    g = pd.concat([g, pd.DataFrame(grows)], ignore_index=True)
    t = pd.concat([t, pd.DataFrame(trows).drop_duplicates(['gameId', 'teamAbbrev'])], ignore_index=True)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        gp, tp = os.path.join(td, 'g.pkl'), os.path.join(td, 't.pkl')
        g.to_pickle(gp); t.to_pickle(tp)
        sv = tb.load_saves(gp, tp)
    sv = sv[(sv.season == 2026) & (sv.n_prior >= 5)].copy()
    sv['mu'], sv['k'] = gs.frozen_predict('saves', sv)    # identical call to grade_shadow.score_forward
    k = float(sv.k.iloc[0]) if len(sv) else None
    hist = sv[(sv.gameId < PH_BASE) & ((sv.starter == 1) | (sv.toi_min >= 30))]
    bc = sv.copy()
    bc['mu'] = bc.mu + tb.prior_bias(bc, hist)
    sv['mu_bc'] = bc['mu'].values
    return sv, bc, k, through


def graded_like(snaps, games):
    """Build the same frame shape as extra_markets/graded/nhl_saves.csv (D prices only) from D snapshots, so the
    frozen tb.attach_prices_and_pick does the pairing and the side choice. snaps: {event: snapshot}.
    games: {event: dict(start_utc, game)}."""
    rows = []
    for ev, s in snaps.items():
        nid = {str(p['espn_id']): p.get('nhl_id') for p in (s.get('items') or []) if p.get('nhl_id')}
        for (aid, mk, bt, side, line), (price, player, how) in gx.lines_of(s).items():
            if mk != 'saves' or bt != 'ou':
                continue
            rows.append(dict(date=int(s['start_utc'][:10].replace('-', '')), event=ev, game=s.get('name'),
                             start_utc=s['start_utc'], player=player, espn_id=str(aid), team=None, market='saves',
                             bet_type='ou', side=side, line=float(line), side_method=how, price_D=float(price),
                             D_captured_utc=s['captured_utc'], price_close=np.nan, result='PENDING', units_D=np.nan,
                             units_close=np.nan, actual=np.nan, playerId=nid.get(str(aid)),
                             game_date=eastern_date(s['start_utc'])))
    d = pd.DataFrame(rows)
    if len(d):
        idm = tb.load_idmap()
        d['playerId'] = d.playerId.where(d.playerId.notna(), d.espn_id.map(idm))
    return d


def select(pred, graded):
    """The frozen selection rule, called directly: tb.attach_prices_and_pick (edge > 0 vs the side's own vigged
    D price; larger edge wins; no pick if neither). Returns the pair frame (pick column may be None)."""
    return tb.attach_prices_and_pick(pred.rename(columns={'saves': 'points'}), graded)


# ---------------------------------------------------------------- starter
def _gl():
    spec = importlib.util.spec_from_file_location('goalie_log_t2', GOALIE_LOG_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def names_match(a, b):
    try:
        return bool(_gl().names_match(a, b))
    except Exception:
        la, lb = norm(a).split()[-1], norm(b).split()[-1]
        return la == lb


def fetch_starter_snapshot(date_pt, outdir, timeout=120):
    """One free public snapshot (Daily Faceoff + GameDay Tweets + NHL schedule) via Tester2's logger, written to
    OUR folder (--out), never to his. Returns (ok, message)."""
    os.makedirs(outdir, exist_ok=True)
    try:
        r = subprocess.run([sys.executable, GOALIE_LOG_PY, 'snapshot', '--dates', date_pt, '--out', outdir],
                           capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, (r.stdout or r.stderr or '').strip().splitlines()[-1:] or ['']
    except Exception as e:
        return False, [f'{type(e).__name__}: {e}']


def latest_rows(csv_path, date_pt, now_pt_ts=None):
    """Rows of the latest snapshot (snapshot_time_pt) for slate date_pt. Returns (DataFrame, snapshot_time str)."""
    if not os.path.exists(csv_path):
        return pd.DataFrame(), None
    d = pd.read_csv(csv_path, dtype=str).fillna('')
    d = d[d.game_date == date_pt]
    if not len(d):
        return d, None
    if now_pt_ts is not None:       # simulated clock / validation: only snapshots taken at or before it
        ts = pd.to_datetime(d.snapshot_time_pt.str.replace(' PT', ''))
        d = d[ts <= now_pt_ts.tz_convert('America/Los_Angeles').tz_localize(None)]
        if not len(d):
            return d, None
    last = d.snapshot_time_pt.max()
    return d[d.snapshot_time_pt == last], last


def starter_decision(goalie, team, rows):
    """Decide whether a posted-line goalie is the starter. rows: latest snapshot rows for the slate date.
    Returns (ok, status, reason, detail). status = 'confirmed' | 'projected' | ''. Never guesses silently:
    no information or conflicting information -> not ok."""
    r = rows[rows.team == team] if len(rows) else rows
    if not len(r):
        return False, '', 'no_starter_info', 'no snapshot rows for team'
    named = [(x.source, x.goalie, x.status) for x in r.itertuples() if x.goalie]
    detail = '; '.join(f'{s}:{g} ({st})' for s, g, st in named)
    if not named:
        return False, '', 'no_starter_info', detail
    conf = [(s, g) for s, g, st in named if st == 'Confirmed']
    if conf:
        mine = [names_match(goalie, g) for s, g in conf]
        if all(mine):
            return True, 'confirmed', '', detail
        return False, '', ('confirmed_other_goalie' if not any(mine) else 'confirmation_conflict'), detail
    flags = [st for s, g, st in named if st in ('Guess: alternating', 'Guess: back to back')]
    if flags:
        return False, '', 'gdt_' + flags[0].split(': ')[1].replace(' ', '_'), detail
    if all(names_match(goalie, g) for s, g, st in named):
        return True, 'projected', '', detail
    return False, '', 'sources_name_other_goalie', detail

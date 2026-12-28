#!/usr/bin/env python3
"""NFL 'majority pass' list (shadow/context only; paper only; changes no verdict, gate, list or paper-track number).

    cd /workspace/nfl-props && .venv/bin/python sidecars/evidence/majority_list.py --season 2026 --week 13 [--group 1000]

Takes the price-shop's per-side table (props-finder all_sides_v2_<pull>.csv, real DraftKings/Fliff prices from the
saved Odds API pull) with the evidence block from add_evidence.py (7 signals, agrees_n of 7; display only) and:
  * writes majority/wk<N>_<group>_sides.csv  (every side of the group, agrees_n etc.; merged idempotently by side key;
    a side whose game has already kicked off is never overwritten),
  * prints the room-ready "Majority pass (5 of 7 or better)" section and writes it to majority/wk<N>_<group>_room.txt.
Membership = agrees_n >= 5 of 7 only (the 4 extra display tests are shown, never used for membership).
Prices come ONLY from the price-shop file. ESPN's DraftKings prop feed has no prices, so with --dlines (fallback, no
price-shop run) every price is blank and in/out-of-band is 'no price'; nothing is assumed. 0 Odds API credits.
--group HHMM[,HHMM] = kickoff time(s) in PT (e.g. 1000, 1305, 1325, 1720); omitted = all games of the week."""
import argparse, datetime as dt, glob, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
MAJ = os.path.join(HERE, 'majority'); PF = '/workspace/props-finder/analysis'
sys.path.insert(0, HERE)
PT = ZoneInfo('America/Los_Angeles'); ET = ZoneInfo('America/New_York'); UTC = dt.timezone.utc
FORWARD_START_WEEK = 13          # forward ledger starts here (Sunday Dec 6, 2026 is NFL week 13 in nflverse/ESPN)
SIGS = ['champ', 'usage', 'opp', 'injury', 'script', 'move', 'weather']
XSIGS = ['hit', 'books', 'pace', 'rest']
MKT = {'pass_yds': 'pass_yds', 'rush_yds': 'rush_yds', 'rec_yds': 'rec_yds', 'reception_yds': 'rec_yds'}
SHORT = {'pass_yds': 'pass', 'rush_yds': 'rush', 'rec_yds': 'rec'}
PROP = {'pass_yds': 'passing yards', 'rush_yds': 'rushing yards', 'rec_yds': 'receiving yards'}
BAND_WORST = -150                # outside the band = worse than -150 (plus prices are fine)
NODATA = re.compile(r'n/a|no model coverage|no no-vig price|no two-sided|unavailable', re.I)
KEYCOLS = ['season', 'week', 'game_id', 'player_id', 'market', 'side', 'line', 'book']
TEAMS = dict(ARI='Arizona Cardinals', ATL='Atlanta Falcons', BAL='Baltimore Ravens', BUF='Buffalo Bills', CAR='Carolina Panthers', CHI='Chicago Bears',
             CIN='Cincinnati Bengals', CLE='Cleveland Browns', DAL='Dallas Cowboys', DEN='Denver Broncos', DET='Detroit Lions', GB='Green Bay Packers',
             HOU='Houston Texans', IND='Indianapolis Colts', JAX='Jacksonville Jaguars', KC='Kansas City Chiefs', LA='Los Angeles Rams', LAC='Los Angeles Chargers',
             LV='Las Vegas Raiders', MIA='Miami Dolphins', MIN='Minnesota Vikings', NE='New England Patriots', NO='New Orleans Saints', NYG='New York Giants',
             NYJ='New York Jets', PHI='Philadelphia Eagles', PIT='Pittsburgh Steelers', SEA='Seattle Seahawks', SF='San Francisco 49ers', TB='Tampa Bay Buccaneers',
             TEN='Tennessee Titans', WAS='Washington Commanders')
GAMES_URL = 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'

def has_data(why): return isinstance(why, str) and not NODATA.search(why)
def fmt_price(p): return '' if p is None or pd.isna(p) else f'{int(round(float(p))):+d}'.replace('+-', '-')
def pt_label(t): return t.astimezone(PT).strftime('%-I:%M %p PT')
def pt_hhmm(t): return t.astimezone(PT).strftime('%H%M')

def games_table(S, W):
    import nfl_evidence as E
    g = pd.read_csv(E._dl('games.csv', GAMES_URL, 12.0))
    return g[(g.season == S) & (g.week == W)].copy()

def kickoff_map(S, W):
    """{game_id: dict(kick=utc datetime, espn=str, home, away)}; ESPN capture log kickoff (latest capture) beats the schedule."""
    g = games_table(S, W); out = {}
    for r in g.itertuples():
        k = dt.datetime.strptime(f'{r.gameday} {r.gametime}', '%Y-%m-%d %H:%M').replace(tzinfo=ET).astimezone(UTC)
        out[r.game_id] = dict(kick=k, espn=str(int(r.espn)) if pd.notna(r.espn) else None, home=r.home_team, away=r.away_team)
    by_ev = {v['espn']: k for k, v in out.items() if v['espn']}; log = os.path.join(ROOT, 'data', 'snapshots', 'capture_log.jsonl')
    last = {}
    if os.path.exists(log):
        for line in open(log):
            if '"week": %d' % W not in line: continue
            try: r = json.loads(line)
            except Exception: continue
            if r.get('event_id') in by_ev and r.get('captured_at_utc', '') >= last.get(r['event_id'], ('',))[0]:
                last[r['event_id']] = (r['captured_at_utc'], r['kickoff_utc'])
    for ev, (_, k) in last.items(): out[by_ev[ev]]['kick'] = dt.datetime.fromisoformat(k.replace('Z', '+00:00')).astimezone(UTC)
    return out

def pull_stamp(path):
    m = re.search(r'all_sides_v2_(\d{8}T\d{4,6})', os.path.basename(path))
    if not m: return None
    s = m.group(1); s = s + '00' if len(s) == 13 else s
    return dt.datetime.strptime(s, '%Y%m%dT%H%M%S').replace(tzinfo=UTC)

def discover(S, W, KO, explicit=None, run_evidence=True):
    """[(pull_stamp, evidence_csv_path)] newest first. Plain all_sides_v2 files without an evidence twin get add_evidence run."""
    if explicit: plain = list(explicit)
    else:
        ks = [v['kick'] for v in KO.values()]; lo, hi = min(ks) - dt.timedelta(days=1), max(ks)
        plain = [f for f in glob.glob(os.path.join(PF, '*', 'all_sides_v2_*.csv')) if not f.endswith('_evidence.csv')]
        plain = [f for f in plain if pull_stamp(f) and lo <= pull_stamp(f) <= hi]
    out = []
    for f in plain:
        ev = f[:-4] + '_evidence.csv'
        if os.path.basename(f).endswith('_evidence.csv'): ev = f
        if not os.path.exists(ev):
            if not run_evidence: print(f'[majority] no evidence file for {f}; skipped (--no-evidence-run)'); continue
            cmd = [sys.executable, os.path.join(HERE, 'add_evidence.py'), '--analysis', f, '--week', str(W), '--season', str(S)]
            print('[majority] running (0 credits):', ' '.join(cmd[1:])); subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        out.append((pull_stamp(f) or dt.datetime.min.replace(tzinfo=UTC), ev))
    return sorted(out, reverse=True)

def names_map():
    p = pd.read_parquet(os.path.join(ROOT, 'data', 'cache', 'raw', 'players.parquet'))
    return dict(zip(p.gsis_id, p.display_name))

def normalise(df, S, W, KO, src, names, dlines=False):
    d = df.copy()
    d = d[d.game_id.astype(str).str.startswith(f'{S}_{W:02d}_')] if 'game_id' in d else d.iloc[0:0]
    if d.empty: return d
    d['market'] = d.market.map(MKT); d = d[d.market.notna()]
    d['season'], d['week'], d['source_file'] = S, W, src
    d['side'] = d.side.astype(str).str.upper(); d['line'] = pd.to_numeric(d.line, errors='coerce')
    d['book'] = d.book.astype(str).str.lower()
    if dlines or 'price_assumed' in d:
        pa = d['price_assumed'].astype(str).str.lower().eq('true') if 'price_assumed' in d else False
        d['price'] = pd.to_numeric(d.price, errors='coerce').where(~pa)
    else: d['price'] = pd.to_numeric(d.get('price'), errors='coerce')
    d['player'] = [names.get(p, str(n).title()) for p, n in zip(d.player_id, d.player)]
    d['kick_utc'] = d.game_id.map(lambda g: KO[g]['kick'].isoformat() if g in KO else '')
    d['group'] = d.game_id.map(lambda g: pt_hhmm(KO[g]['kick']) if g in KO else '')
    d['kick_pt'] = d.game_id.map(lambda g: pt_label(KO[g]['kick']) if g in KO else '')
    if 'game' not in d: d['game'] = d.game_id.map(lambda g: f"{TEAMS.get(KO[g]['away'], KO[g]['away'])} @ {TEAMS.get(KO[g]['home'], KO[g]['home'])}" if g in KO else g)
    d['prop_type'] = d.market.map(PROP)
    isdk = d.book.str.startswith('draftkings')
    d['dk_price'] = d.price.where(isdk)
    d['band'] = np.where(~isdk, 'n/a (not DK)', np.where(d.dk_price.isna(), 'no price', np.where(d.dk_price >= BAND_WORST, 'in', 'out')))
    if 'status' in d: d['on_card'] = d.status.astype(str).str.lower().eq('pass')
    else: d['on_card'] = False
    if dlines: d['why_not'] = 'price-shop not run: no real DK price in captures (ESPN prop feed has no prices)'
    else: d['why_not'] = np.where(d.on_card, '', d.get('reason', pd.Series('', index=d.index)).fillna('').astype(str).replace('', 'no reason logged'))
    for k in SIGS + XSIGS:
        d[f'sig_{k}' if k in SIGS else f'sig_x_{k}'] = d.get(f'sig_{k}' if k in SIGS else f'sig_x_{k}', '')
    for k in SIGS: d[f'sig_{k}'] = d[f'sig_{k}'].astype(str).str.replace(r'\.0$', '', regex=True).replace({'nan': ''})
    for k in XSIGS: d[f'sig_x_{k}'] = d[f'sig_x_{k}'].astype(str).str.replace(r'\.0$', '', regex=True).replace({'nan': ''})
    if dlines:      # ESPN D lines carry no prices: the champion-vs-market test would compare against an assumed 50%, so it has no data
        d['sig_champ'] = '0'; d['why_champ'] = 'n/a: no real market price to de-vig (price-shop not run)'
        d['agrees_n'] = (d[[f'sig_{k}' for k in SIGS]] == '+').sum(axis=1).where(d.agrees_n.notna())
        d['disagrees_n'] = (d[[f'sig_{k}' for k in SIGS]] == '-').sum(axis=1).where(d.agrees_n.notna())
        d['agrees_all_n'] = d.agrees_n + (d[[f'sig_x_{k}' for k in XSIGS]] == '+').sum(axis=1)
    def nd(r, keys, pre): return sum(has_data(r.get(pre + k)) for k in keys)
    d['n_data'] = [nd(r, SIGS, 'why_') if pd.notna(r.get('agrees_n')) else np.nan for _, r in d.iterrows()]
    d['n_data_all'] = [(nd(r, SIGS, 'why_') + nd(r, XSIGS, 'why_x_')) if pd.notna(r.get('agrees_n')) else np.nan for _, r in d.iterrows()]
    d['scored'] = d.agrees_n.notna()
    d['logged_at_utc'] = dt.datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    return d

COLS = (['season', 'week', 'group', 'kick_pt', 'game_id', 'game', 'team', 'opp', 'player', 'player_id', 'market', 'prop_type', 'line',
         'side', 'book', 'price', 'dk_price', 'band', 'on_card', 'status', 'why_not', 'fair_prob', 'ev_pct', 'n_books', 'model_p', 'scored',
         'agrees_n', 'disagrees_n', 'n_data', 'agrees_all_n', 'tests_all_n', 'n_data_all']
        + [f'sig_{k}' for k in SIGS] + [f'sig_x_{k}' for k in XSIGS] + [f'why_{k}' for k in SIGS] + [f'why_x_{k}' for k in XSIGS]
        + ['evidence_summary', 'evidence_all_summary', 'source_file', 'kick_utc', 'logged_at_utc'])

def skey(r): return '|'.join(str(r[c]) for c in KEYCOLS)

def write_sides(new, path, now):
    """Merge by side key. Existing rows for games that have already kicked off are kept as logged (never re-scored after kickoff)."""
    new = new.reindex(columns=COLS)
    if os.path.exists(path):
        old = pd.read_csv(path, dtype={'player_id': str, 'game_id': str, 'group': str}).reindex(columns=COLS)
        ok = old.kick_utc.fillna('').map(lambda k: bool(k) and dt.datetime.fromisoformat(k) <= now)
        locked = old[ok]; lk = set(locked.apply(skey, axis=1)); nk = set(new.apply(skey, axis=1))
        keep = old[(~ok) & (~old.apply(skey, axis=1).isin(nk))]
        new = new[~new.apply(skey, axis=1).isin(lk)]
        out = pd.concat([keep, locked, new])
    else: out = new
    out = out.assign(_k=out.apply(skey, axis=1)).drop_duplicates('_k', keep='last').drop(columns='_k')
    out = out.sort_values(['game_id', 'player', 'market', 'side', 'line', 'book']).reset_index(drop=True)
    tmp = path + '.tmp'; out.to_csv(tmp, index=False); os.replace(tmp, path); return out

def reasons_core(r):
    f, a, z, nodata = [], [], [], []
    for k in SIGS:
        v, why = str(r.get(f'sig_{k}', '')), r.get(f'why_{k}')
        if not has_data(why): nodata.append(k); continue
        {'+': f, '-': a}.get(v, z).append(f'{k} {v if v in "+-" else "0"} ({why})' if v in ('+', '-') else k)
    s = 'for: ' + ('; '.join(f) or 'none') + ' | against: ' + ('; '.join(a) or 'none')
    return s + ' | neutral: ' + (', '.join(z) or 'none') + ' | no data: ' + (', '.join(nodata) or 'none')

def reasons_extra(r):
    return '; '.join(f"{k} {r.get('sig_x_' + k, '')} ({r.get('why_x_' + k)})" for k in XSIGS)

def side_block(i, r):
    tot = int(r.tests_all_n) if pd.notna(r.tests_all_n) else len(SIGS) + len(XSIGS)
    price = fmt_price(r.dk_price) if pd.notna(r.dk_price) else 'none in captures'
    band = {'in': 'in band', 'out': 'OUT of band (worse than -150)'}.get(r.band, 'band unknown')
    card = 'on the official card' if r.on_card else 'not on the official card: ' + (r.why_not or 'no reason logged')
    h = (f"{i}. {r.player} ({r.team}), {r.game} {r.kick_pt}, {r.side} {r.line:g} {r.prop_type}: {int(r.agrees_n)} of 7 ({int(r.n_data)} of 7 had data); "
         f"{int(r.agrees_all_n)} of {tot} with extra tests ({int(r.n_data_all)} of {tot} had data). DK {price}, {band}; {card}.")
    return [h, '   core: ' + reasons_core(r), '   extra (display only): ' + reasons_extra(r)]

def build_text(S, W, grp, S_all, KO, srcs, scored_dk, dlines):
    gm = sorted({g for g in S_all.game_id.unique()})
    lines = [f"Majority pass (5 of 7 or better) - NFL week {W}, {'all games' if not grp else ' / '.join(pt_label(dt.datetime.strptime(x, '%H%M').replace(tzinfo=PT, year=2026, month=12, day=6)) for x in grp) + ' kickoff group'} ({len(gm)} games). "
             f"Paper only; the 7 tests are display only, membership uses the 7 only."]
    dk = scored_dk
    cnt = dk.agrees_n.astype(int).value_counts().to_dict()
    maj = dk[dk.agrees_n >= 5].copy()
    if dlines: lines.append('NO PRICE-SHOP FILE for this group: DK prices are blank (nothing assumed). Run the price-shop first for in-band/official-card status.')
    if maj.empty: lines.append('No side passed 5 of 7.')
    else:
        maj['_b'] = maj.band.map({'in': 0, 'no price': 1, 'out': 2}).fillna(1); maj['_k'] = maj.kick_utc
        ins = maj[maj._b < 2].sort_values(['agrees_n', '_b', '_k', 'player'], ascending=[False, True, True, True])
        for i, (_, r) in enumerate(ins.iterrows(), 1): lines += side_block(i, r)
        outs = maj[maj._b == 2].sort_values(['agrees_n', 'player'], ascending=[False, True])
        if len(outs):
            lines.append(f'Outside the band (worse than -150), logged only: ' + '; '.join(
                f"{r.player} ({r.team}) {r.side} {r.line:g} {SHORT[r.market]} {int(r.agrees_n)}/7 ({int(r.n_data)} w/ data) {fmt_price(r.dk_price)}" for _, r in outs.iterrows()) + '.')
    lines.append(f"Official card in this group: {int(dk.on_card.sum())} DraftKings side(s)" + ('' if not dlines else ' (not evaluated: no price-shop)') + '.')
    n4 = int((dk.agrees_n == 4).sum())
    lines.append(f"At 4 of 7: {n4} sides (logged only, not listed). Scored DraftKings sides by agrees_n: " + ', '.join(f'{k}:{cnt.get(k, 0)}' for k in range(8)) + f'; {len(dk)} scored.')
    cov = ', '.join(f"{k} {int(sum(has_data(x) for x in dk['why_' + k]))}" for k in SIGS)
    covx = ', '.join(f"{k} {int(sum(has_data(x) for x in dk['why_x_' + k]))}" for k in XSIGS)
    lines.append(f'Signals always 7. Sides with data per signal (of {len(dk)} scored DK sides): {cov}. Extra tests: {covx}.')
    oth = S_all[(~S_all.book.str.startswith('draftkings')) & S_all.agrees_n.ge(5)]
    if len(oth): lines.append('Not DraftKings (no DK price at that line), 5+ of 7, logged only: ' + '; '.join(
        f"{r.player} ({r.team}) {r.side} {r.line:g} {SHORT[r.market]} @ {r.book} {int(r.agrees_n)}/7" for _, r in oth.sort_values(['agrees_n', 'player'], ascending=[False, True]).head(12).iterrows())
        + (f' (+{len(oth) - 12} more in the CSV)' if len(oth) > 12 else '') + '.')
    nsc = int((~S_all.scored).sum())
    if nsc: lines.append(f'{nsc} rows could not be scored (missing ids/market/team); they are in the CSV with agrees_n blank.')
    lines.append('Sources: ' + '; '.join(srcs) + '.')
    return '\n'.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--season', type=int, required=True); ap.add_argument('--week', type=int, required=True)
    ap.add_argument('--group', default=None, help='kickoff HHMM in PT, comma list ok')
    ap.add_argument('--sides-in', action='append', default=None, help='explicit all_sides_v2 csv (repeatable); default = auto-discover')
    ap.add_argument('--dlines', action='store_true', help='fallback: no price-shop run; use add_evidence --dlines (prices blank)')
    ap.add_argument('--no-evidence-run', action='store_true'); ap.add_argument('--out-dir', default=MAJ)
    ap.add_argument('--now', default=None, help='UTC ISO time override (testing)')
    a = ap.parse_args(); S, W = a.season, a.week
    now = dt.datetime.fromisoformat(a.now.replace('Z', '+00:00')) if a.now else dt.datetime.now(UTC)
    if a.out_dir == MAJ and W < FORWARD_START_WEEK: sys.exit(f'refusing: week {W} < {FORWARD_START_WEEK}; the forward ledger starts at week {FORWARD_START_WEEK}. Use --out-dir <scratch>.')
    os.makedirs(a.out_dir, exist_ok=True)
    KO = kickoff_map(S, W); grp = [x.strip() for x in a.group.split(',')] if a.group else None
    gids = [g for g, v in KO.items() if not grp or pt_hhmm(v['kick']) in grp]
    if not gids: sys.exit(f'no week {W} games with kickoff group {a.group} (groups this week: {sorted({pt_hhmm(v["kick"]) for v in KO.values()})})')
    names = names_map(); frames, srcs = [], []
    if a.dlines:
        cmd = [sys.executable, os.path.join(HERE, 'add_evidence.py'), '--dlines', '--week', str(W), '--season', str(S)]
        print('[majority] running (0 credits):', ' '.join(cmd[1:])); r = subprocess.run(cmd, capture_output=True, text=True)
        f = sorted(glob.glob(os.path.join(ROOT, 'data', 'evidence', f'dlines_{S}_wk{W}_*_evidence.csv')))
        if not f: sys.exit('dlines evidence failed:\n' + r.stdout[-500:] + r.stderr[-500:])
        df = pd.read_csv(f[-1], dtype={'player_id': str, 'game_id': str}); frames.append(normalise(df, S, W, KO, os.path.basename(f[-1]), names, dlines=True)); srcs.append(os.path.basename(f[-1]) + ' (no prices)')
    else:
        cands = discover(S, W, KO, a.sides_in, not a.no_evidence_run)
        pick = {}                                   # one source per game: the newest pull at or before that game's kickoff that has the game
        has = {ev: set(pd.read_csv(ev, usecols=['game_id']).game_id.dropna().astype(str)) for _, ev in cands}
        for g in gids:
            for st, ev in cands:
                if st <= KO[g]['kick'] and g in has[ev]: pick[g] = (ev, st); break
        if not pick:
            print(f"MAJORITY LIST UNAVAILABLE: no price-shop all_sides_v2 file (pull before kickoff, with evidence) covers any week {W} {a.group or 'all-games'} game. "
                  f'This is NOT "none qualified". Run the price-shop, then re-run (or use --dlines for an unpriced list).'); sys.exit(2)
        for ev in sorted({e for e, _ in pick.values()}):
            df = pd.read_csv(ev, dtype={'player_id': str, 'game_id': str}); d = normalise(df, S, W, KO, os.path.basename(ev), names)
            if len(d): frames.append(d[d.game_id.isin([g for g, (e, _) in pick.items() if e == ev])])
        srcs = sorted({f"{os.path.basename(e)} (pull {st.strftime('%Y-%m-%d %H:%MZ')})" for e, st in pick.values()})
    S_all = pd.concat([f for f in frames if len(f)], ignore_index=True) if any(len(f) for f in frames) else pd.DataFrame()
    S_all = S_all[S_all.game_id.isin(gids)] if len(S_all) else S_all
    if S_all.empty or not S_all.scored.any():
        print(f'MAJORITY LIST UNAVAILABLE: 0 of {len(S_all)} rows for week {W} {a.group or ""} could be scored (missing ids/market/team). This is NOT "none qualified".'); sys.exit(2)
    gtag = '-'.join(grp) if grp else 'all'; path = os.path.join(a.out_dir, f'wk{W}_{gtag}_sides.csv')
    out = write_sides(S_all, path, now)
    dk = S_all[S_all.book.str.startswith('draftkings') & S_all.scored].copy()
    txt = build_text(S, W, grp, S_all, KO, srcs, dk, a.dlines)
    open(os.path.join(a.out_dir, f'wk{W}_{gtag}_room.txt'), 'w').write(txt + '\n')
    print(txt); print(f'\n[majority] {len(out)} side rows in {os.path.relpath(path, ROOT) if path.startswith(ROOT) else path}')

if __name__ == '__main__': main()

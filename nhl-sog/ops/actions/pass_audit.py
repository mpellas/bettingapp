"""Independent self-check of one window pass (the box's Tester1/Tester2 cross-check, automated). Run from nhl-sog/.

Usage:  python3 ops/actions/pass_audit.py YYYYMMDD HHMM
Writes ops/actions/status/audit_<date>_<HHMM>.txt (first line PASS / WARN / FAIL) and exits 1 on FAIL.
final_call.py turns a FAIL into a HOLD message instead of a normal FINAL CALL.

Checks
  1 freeze     the pass log shows verify_freeze OK
  2 steps      no failed step; a failed challenger step is FAIL (it silently lowers every vote count)
  3 challenger every scored line has a challenger probability for this pass
  4 timing     each game's D snapshot was taken 150-215 min before puck drop and before the pass started
  5 votes      the 7 votes, rebuilt independently (research/kit/votes.py, checked 2,325/2,325 on history), match the
               sheet's sig_* columns; any mismatch on a 5+ side is FAIL
  6 card       the shots card equals the rule applied to the sheet (cleared gates, 5+ of 7, edge 5+, overs)
  7 repeat     no game in this pass was already scored by an earlier pass today
  8 lineups    DailyFaceoff fresh vs fallback (information only)
"""
import glob, json, os, re, sys
import datetime as dt
import pandas as pd

NHL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, NHL)
from research.kit import votes as V  # noqa: E402

OUTSIDE = 'passes all checks but outside top 5 by edge'
SIG = ['champ', 'chal', 'shrunk', 'toi', 'opp', 'lineup', 'move']


def sgn(v):
    """Sheet votes are written as '+', '-' (or the minus sign), '0' or numbers."""
    t = str(v).strip()
    if t in ('+', '+1', '1', '1.0'):
        return 1
    if t in ('-', '\u2212', '-1', '-1.0', '\u22121'):
        return -1
    try:
        return int(float(t))
    except ValueError:
        return 0


def main():
    D, T = sys.argv[1], sys.argv[2]; lid = f'{D}_{T}'
    P = os.path.join(NHL, 'picks', f'{D}_D_{T}.csv'); G = os.path.join(NHL, 'picks', f'{D}_D_{T}_GATE.csv')
    S = os.path.join(NHL, 'sheets', f'{D}_D_{T}_picks.xlsx'); C = os.path.join(NHL, 'picks', f'{lid}_card.txt')
    LOG = os.path.join(NHL, 'logs', f'window_{D}_{T}.log')
    res = []   # (level, check, message)
    add = lambda lvl, chk, msg: res.append((lvl, chk, msg))
    log = open(LOG).read() if os.path.exists(LOG) else ''
    if not os.path.exists(P):
        add('FAIL', 'inputs', f'no pass file picks/{D}_D_{T}.csv'); return finish(D, T, res)
    pk = pd.read_csv(P); gate = pd.read_csv(G) if os.path.exists(G) else None
    # 1 freeze
    add('PASS' if re.search(r'STEP verify_freeze.*\n(?:.*\n)?ok \(\d+ files', log) else 'FAIL', 'freeze',
        'verify_freeze ok' if 'ok (' in log else 'verify_freeze OK line not found in the pass log')
    # 2 steps
    warns = re.findall(r'WARN step (\w+) exit (\d+)', log)
    if any(n == 'challenger' for n, _ in warns):
        add('FAIL', 'steps', 'challenger step failed: the chal vote is 0 for every side')
    elif warns:
        add('WARN', 'steps', 'non-fatal steps failed: ' + ', '.join(f'{n} ({c})' for n, c in warns))
    else:
        add('PASS', 'steps', 'no failed steps')
    # 3 challenger coverage
    cm = V._chal_map(D, T)
    cov = sum((int(r.nhl_id), float(r.line)) in cm for r in pk.itertuples()) / max(len(pk), 1)
    add('PASS' if cov >= 0.95 else 'FAIL', 'challenger', f'challenger probability for {cov:.0%} of {len(pk)} lines')
    # 4 timing
    pass_t = dt.datetime.strptime(lid, '%Y%m%d_%H%M').replace(tzinfo=V.__dict__.get('PT') or __import__('zoneinfo').ZoneInfo('America/Los_Angeles'))
    bad = []
    for ev, g in pk.groupby('event'):
        f = sorted(glob.glob(os.path.join(NHL, 'captures', '*', f'{ev}_D.json')))
        if not f:
            bad.append(f'{g.game.iloc[0]}: no D snapshot file'); continue
        start = pd.Timestamp(json.load(open(f[-1]))['start_utc'])
        cap = pd.to_datetime(g.captured_utc, utc=True).max()
        mins = (start - cap).total_seconds() / 60
        if not (150 <= mins <= 215) or cap > pd.Timestamp(pass_t).tz_convert('UTC') + pd.Timedelta(minutes=2):
            bad.append(f'{g.game.iloc[0]}: snapshot {mins:.0f} min before puck drop')
    add('FAIL' if bad else 'PASS', 'timing', '; '.join(bad) or f'{pk.event.nunique()} game(s) in the 150-215 min window')
    # 5 votes
    sheet = pd.read_excel(S) if os.path.exists(S) else None
    if gate is None or sheet is None or not {'sig_' + s for s in SIG} <= set(sheet.columns):
        add('WARN', 'votes', 'GATE file or sheet votes missing; vote check skipped')
    else:
        LG = V._Logs(); iso = f'{D[:4]}-{D[4:6]}-{D[6:]}'; mism, mism5 = 0, []
        sh = sheet.set_index([sheet.player.astype(str), sheet.side.astype(str).str.upper(), sheet.line.astype(float)])
        for _, r in gate.iterrows():
            if pd.isna(r.nv_over) or pd.isna(r.p_model_over):
                continue
            try:
                dpt = pd.Timestamp(r.captured_utc).tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
            except Exception:
                dpt = iso
            shr = LG.shrunk(r.nhl_id, dpt, r.line); st = LG.season_toi(r.nhl_id, iso); cp = cm.get((int(r.nhl_id), float(r.line)))
            for side in ('over', 'under'):
                s, _ = V._score(r, side, cp, st, shr)
                k = (str(r.player), side.upper(), float(r.line))
                if k not in sh.index:
                    continue
                row = sh.loc[k]; row = row.iloc[0] if isinstance(row, pd.DataFrame) else row
                diff = [n for n in SIG if sgn(row[f'sig_{n}']) != int(s[n])]
                if diff:
                    mism += 1
                    an = pd.to_numeric(row.agrees_n, errors='coerce')
                    if (pd.notna(an) and an >= 5) or sum(v > 0 for v in s.values()) >= 5:
                        mism5.append(f"{k[0]} {k[1][0]}{k[2]:g} ({','.join(diff)})")
        lvl = 'FAIL' if mism5 else ('WARN' if mism else 'PASS')
        add(lvl, 'votes', (f'{mism} side(s) differ from the rebuild' + (f'; 5+ sides: {"; ".join(mism5[:5])}' if mism5 else ''))
            if mism else 'all 7 votes match the independent rebuild')
    # 6 card
    if sheet is not None and os.path.exists(C):
        st_ = sheet.status.fillna('').astype(str); rs = sheet.status_reason.fillna('').astype(str)
        cleared = st_.isin(['Fliff check', 'DK bet']) | (st_.eq('Skipped') & rs.str.startswith(OUTSIDE))
        edge = (sheet.p_model - sheet.p_novig) * 100
        q = sheet[cleared & (pd.to_numeric(sheet.agrees_n, errors='coerce') >= 5) & (edge >= 5 - 1e-9) & sheet.side.astype(str).str.upper().eq('OVER')
                  & (pd.to_numeric(sheet.line, errors='coerce') < 2.5)]   # 2027-01-02: overs at 2.5+ are paper
        want = {(str(r.player), float(r.line)) for r in q.itertuples()}
        txt = open(C).read()
        found = [(m.group(1), m.group(2), float(m.group(3))) for m in re.finditer(r'^- (.+?) \(([^)]+)\), .*?, OVER ([\d.]+), agrees', txt, re.M)]
        got = {(p, ln) for p, _, ln in found}
        badteam = sorted({t for _, t, _ in found if not re.fullmatch(r'[A-Z]{2,3}', t)})
        if badteam:
            add('WARN', 'card', f'team name not abbreviated on the card: {badteam}')
        if txt.strip().upper().startswith('ERROR'):
            add('FAIL', 'card', 'card step wrote ERROR')
        elif want != got:
            add('FAIL', 'card', f'card differs from the rule: missing {sorted(want - got)}, extra {sorted(got - want)}')
        else:
            add('PASS', 'card', f'{len(got)} shots side(s) on the card, matching the rule')
    else:
        add('WARN', 'card', 'sheet or card file missing; card check skipped')
    # 7 repeat
    earlier = [f for f in glob.glob(os.path.join(NHL, 'picks', f'{D}_D_[0-9][0-9][0-9][0-9].csv')) if os.path.basename(f)[11:15] < T]
    seen = set()
    for f in earlier:
        seen |= set(pd.read_csv(f, usecols=['event']).event)
    rep = sorted(set(pk.event) & seen)
    add('FAIL' if rep else 'PASS', 'repeat', f'games already scored earlier today: {rep}' if rep else 'no game scored twice')
    # 8 lineups
    if gate is not None and 'lineup_source' in gate:
        src = gate.drop_duplicates('team_dfo' if 'team_dfo' in gate else 'game').lineup_source.fillna('none').value_counts().to_dict()
        add('INFO', 'lineups', 'lineup sources by team: ' + ', '.join(f'{k} {v}' for k, v in src.items()))
    return finish(D, T, res)


def finish(D, T, res):
    lvl = 'FAIL' if any(l == 'FAIL' for l, *_ in res) else ('WARN' if any(l == 'WARN' for l, *_ in res) else 'PASS')
    lines = [f'{lvl} pass audit {D} {T}'] + [f'{l:4} {c:10} {m}' for l, c, m in res]
    os.makedirs(os.path.join(NHL, 'ops', 'actions', 'status'), exist_ok=True)
    open(os.path.join(NHL, 'ops', 'actions', 'status', f'audit_{D}_{T}.txt'), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    sys.exit(1 if lvl == 'FAIL' else 0)


if __name__ == '__main__':
    main()

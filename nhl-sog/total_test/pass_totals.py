#!/usr/bin/env python3
"""Game totals reference for one NHL window pass (display only; added 2026-12-21 at yinzerduck's request).

Usage: python3 total_test/pass_totals.py YYYYMMDD HHMM
       python3 total_test/pass_totals.py YYYYMMDD_HHMM
       add --no-log to skip the forward log (used by the final-call draft fallback).

Source: DraftKings game totals from the free ESPN scoreboard capture (captures/*/gamelines/<event>_<tag>_HHMMSS.json,
written by capture_gamelines.py). Novig game totals are not captured anywhere in this pipeline, so the DK total is shown
as the market reference and labelled DK.

Decision-time snapshot: the latest gamelines snapshot for the event captured at or before the pass's own prop capture
(picks/<DATE>_D_<HHMM>.csv captured_utc, +90 s tolerance) and before puck drop; if none, the latest snapshot before puck
drop. Opening total/juice come from the snapshot's DK open fields.
Movement since open (same rule as the Dec 21 total_test paper study): implied expected total =
line + 2.36 * Phi^-1(no-vig P(over)); shift = decision implied - open implied; toward Over if > +0.10 goals,
toward Under if < -0.10, else flat.

Writes picks/<DATE>_<HHMM>_totals.txt and appends one row per (list_id, event) to total_test/forward_totals.csv
(first write wins, reruns never duplicate). Read-only on all captures and pipeline outputs. Never changes picks,
gates, sheets or bets. Always exits 0.
"""
import csv, glob, json, os, sys, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
HEADER = 'Game totals (reference only, not bets):'
NOTE = 'DK = DraftKings total via ESPN (market reference; Novig game totals are not captured). Display only, never changes the card.'
LOG = os.path.join(HERE, 'forward_totals.csv')
SD_GOALS = 2.36
THR = 0.10
FIELDS = ['list_id', 'event', 'game', 'away_abbr', 'home_abbr', 'start_utc', 'pass_capture_utc', 'snapshot_file',
          'snapshot_tag', 'snapshot_utc', 'snapshot_minutes_to_start', 'decision_rule', 'total', 'over', 'under',
          'open_total', 'open_over', 'open_under', 'nv_over', 'open_nv_over', 'implied_shift_goals', 'move', 'source',
          'written_utc']


def parse_args(argv):
    args = [a for a in argv if not a.startswith('--')]
    if len(args) == 1 and '_' in args[0]:
        d, t = args[0].split('_', 1)
    elif len(args) == 2:
        d, t = args
    else:
        sys.exit('usage: python3 total_test/pass_totals.py YYYYMMDD HHMM   (or YYYYMMDD_HHMM) [--no-log]')
    if not (len(d) == 8 and d.isdigit() and len(t) == 4 and t.isdigit()):
        sys.exit(f'bad date/tag: {d} {t}')
    return d, t


def ts(s):
    if not s:
        return None
    s = str(s).strip().replace('Z', '+00:00')
    try:
        x = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    return x if x.tzinfo else x.replace(tzinfo=dt.timezone.utc)


def imp(a):
    a = float(a)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def nv_over(o, u):
    if o is None or u is None:
        return None
    po, pu = imp(o), imp(u)
    return po / (po + pu)


def implied(line, nv):
    if line is None or nv is None:
        return None
    from statistics import NormalDist
    return float(line) + SD_GOALS * NormalDist().inv_cdf(min(max(nv, 0.01), 0.99))


def fmt(a):
    if a is None or a == '':
        return 'n/a'
    a = int(round(float(str(a).replace('+', ''))))
    return f'+{a}' if a > 0 else str(a)


def g(x):
    return 'n/a' if x is None else f'{float(x):g}'


def pt(x):
    if x is None:
        return ''
    from zoneinfo import ZoneInfo
    return x.astimezone(ZoneInfo('America/Los_Angeles')).strftime('%-I:%M %p PT')


def pass_games(DATE, T):
    import pandas as pd
    pf = os.path.join(ROOT, 'picks', f'{DATE}_D_{T}.csv')
    if not os.path.exists(pf):
        return None, None
    P = pd.read_csv(pf, dtype={'event': str})
    games = []
    for ev, grp in P.groupby('event', sort=False):
        caps = [ts(c) for c in grp.captured_utc.dropna().astype(str)]
        games.append((str(ev), str(grp.game.iloc[0]), max([c for c in caps if c], default=None)))
    return games, pf


def snapshots(ev):
    out = []
    for f in glob.glob(os.path.join(ROOT, 'captures', '*', 'gamelines', f'{ev}_*.json')):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        d['_file'] = os.path.relpath(f, ROOT)
        d['_cap'] = ts(d.get('captured_utc'))
        out.append(d)
    return sorted([d for d in out if d['_cap']], key=lambda d: d['_cap'])


def pick_snapshot(snaps, pass_cap):
    start = ts(snaps[0].get('start_utc')) if snaps else None
    pre = [d for d in snaps if start is None or d['_cap'] < start]
    if pass_cap is not None:
        before = [d for d in pre if d['_cap'] <= pass_cap + dt.timedelta(seconds=90)]
        if before:
            return before[-1], 'at-or-before pass capture'
    if pre:
        return pre[-1], 'latest pre-game snapshot'
    return None, 'none'


def move_label(shift, total, open_total):
    if shift is None:
        return 'open not recorded'
    if shift > THR:
        lab = 'moved toward Over'
    elif shift < -THR:
        lab = 'moved toward Under'
    else:
        lab = 'flat since open'
    if total is not None and open_total is not None and float(total) != float(open_total):
        lab += f' (total {g(open_total)} -> {g(total)})'
    return lab


def build(DATE, T):
    lid = f'{DATE}_{T}'
    games, pf = pass_games(DATE, T)
    if games is None:
        return [HEADER, f'No pass file picks/{DATE}_D_{T}.csv.'], []
    lines, rows = [HEADER], []
    if not games:
        lines.append('No games scored this pass.')
    for ev, game, pass_cap in games:
        snaps = snapshots(ev)
        snap, rule = pick_snapshot(snaps, pass_cap)
        row = {k: '' for k in FIELDS}
        row.update(list_id=lid, event=ev, game=game, pass_capture_utc=pass_cap.isoformat() if pass_cap else '',
                   source='DraftKings (ESPN provider 100)', decision_rule=rule)
        if snap is None or not snap.get('total'):
            # fall back to the opening total from any snapshot of this event
            anytot = next((s for s in snaps if s.get('total')), None)
            ab = f"{snaps[0].get('away_abbr')} @ {snaps[0].get('home_abbr')}" if snaps else game.replace(' at ', ' @ ')
            if anytot:
                t = anytot['total']
                lines.append(f"- {ab}: no decision-time DK total captured; DK open {g(t['over'].get('open_line'))} "
                             f"(O {fmt(t['over'].get('american_open'))} / U {fmt(t['under'].get('american_open'))})")
                row.update(open_total=t['over'].get('open_line'), open_over=t['over'].get('american_open'),
                           open_under=t['under'].get('american_open'), move='no decision-time total')
            else:
                lines.append(f'- {ab}: DK game total not captured')
                row.update(move='not captured')
            rows.append(row)
            continue
        t = snap['total']
        total = t.get('line')
        o, u = (t.get('over') or {}).get('american'), (t.get('under') or {}).get('american')
        ol = (t.get('over') or {}).get('open_line')
        if ol is None:
            ol = (t.get('under') or {}).get('open_line')
        oo, ou = (t.get('over') or {}).get('american_open'), (t.get('under') or {}).get('american_open')
        nv, onv = nv_over(o, u), nv_over(oo, ou)
        i1, i0 = implied(total, nv), implied(ol, onv)
        shift = (i1 - i0) if (i1 is not None and i0 is not None) else None
        lab = move_label(shift, total, ol)
        ab = f"{snap.get('away_abbr')} @ {snap.get('home_abbr')}"
        if oo is None and ou is None:
            opens = 'open not recorded'
        else:
            opens = f"open O {fmt(oo)} / U {fmt(ou)}" + (f", open total {g(ol)}" if ol is not None and total is not None and float(ol) != float(total) else '')
        lines.append(f'- {ab}: DK {g(total)} (O {fmt(o)} / U {fmt(u)}; {opens}, {lab}) '
                     f"[snapshot {pt(snap['_cap'])}, {snap.get('minutes_to_start')} min to puck drop]")
        row.update(away_abbr=snap.get('away_abbr'), home_abbr=snap.get('home_abbr'), start_utc=snap.get('start_utc'),
                   snapshot_file=snap['_file'], snapshot_tag=snap.get('tag'), snapshot_utc=snap.get('captured_utc'),
                   snapshot_minutes_to_start=snap.get('minutes_to_start'), total=total, over=o, under=u,
                   open_total=ol, open_over=oo, open_under=ou,
                   nv_over='' if nv is None else round(nv, 4), open_nv_over='' if onv is None else round(onv, 4),
                   implied_shift_goals='' if shift is None else round(shift, 3), move=lab)
        rows.append(row)
    lines.append(NOTE)
    return lines, rows


def append_log(rows):
    if not rows:
        return 0
    seen = set()
    if os.path.exists(LOG):
        with open(LOG, newline='') as f:
            for r in csv.DictReader(f):
                seen.add((str(r.get('list_id')), str(r.get('event'))))
    new = [r for r in rows if (str(r['list_id']), str(r['event'])) not in seen]
    if not new:
        return 0
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    fresh = not os.path.exists(LOG)
    with open(LOG, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if fresh:
            w.writeheader()
        for r in new:
            r = dict(r); r['written_utc'] = now
            w.writerow(r)
    return len(new)


def main():
    try:
        DATE, T = parse_args(sys.argv[1:])
        lines, rows = build(DATE, T)
        txt = '\n'.join(lines) + '\n'
        out = os.path.join(ROOT, 'picks', f'{DATE}_{T}_totals.txt')
        tmp = out + '.tmp'
        with open(tmp, 'w') as f:
            f.write(txt)
        os.replace(tmp, out)
        print(txt, end='')
        if '--no-log' not in sys.argv and rows:
            n = append_log(rows)
            print(f'forward_totals.csv: {n} new row(s)')
    except SystemExit:
        raise
    except Exception as e:
        print(f'pass_totals: error ({type(e).__name__}: {e}); totals block not written')


if __name__ == '__main__':
    main()

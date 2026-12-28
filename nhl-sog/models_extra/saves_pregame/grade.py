"""Grade the PREGAME total-saves paper picks against real NHL stats and add one line to shadow/last_run.txt.
Called from extra_markets/grade_extra_nhl.py after grade_shadow.py and the puckline grader. PAPER ONLY. Idempotent.
Only PENDING results are filled; pick, price and edge are never touched. Rules: RULES.md."""
import os, sys, math
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
XDIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(XDIR)
sys.path.insert(0, XDIR)
from common import am2p, units, in_band           # light import; no model code needed to grade

HERE = os.path.dirname(os.path.abspath(__file__))
BAR = 100
LAST = os.path.join(XDIR, 'shadow', 'last_run.txt')
GOALIE = os.path.join(XDIR, 'data', 'forward', 'goalie_all.pkl')
ESPN = os.path.join(ROOT, 'extra_markets', 'graded', 'nhl_saves.csv')


def grade(fp=None, goalie=GOALIE, espn=ESPN):
    fp = fp or os.path.join(HERE, 'forward_picks.csv')
    if not os.path.exists(fp):
        return 'saves pregame: 0 sides yet; bar n=0/100'
    p = pd.read_csv(fp, dtype={'event': str, 'espn_id': str})
    g = pd.read_pickle(goalie) if os.path.exists(goalie) else pd.DataFrame()
    e = pd.read_csv(espn, dtype={'event': str, 'espn_id': str}) if os.path.exists(espn) else pd.DataFrame()
    now = pd.Timestamp.now(tz='UTC')
    for c in ('actual_saves', 'units', 'espn_result', 'espn_check', 'graded_utc'):
        if c not in p.columns:
            p[c] = ''
        p[c] = p[c].astype(object)
    gi = {}
    if len(g):
        for r in g.itertuples():
            gi[(int(r.playerId), str(r.gameDate))] = float(r.saves)
    done_games = set()
    if len(g):
        done_games = set(zip(g.gameDate.astype(str), g.teamAbbrev))
    ei = {}
    if len(e):
        for r in e[e.bet_type == 'ou'].itertuples():
            ei[(r.event, r.espn_id, float(r.line), r.side)] = (r.result, r.actual)
    for i, r in p.iterrows():
        if str(r.result) not in ('PENDING', 'nan', 'None', ''):
            continue
        er = ei.get((r.event, r.espn_id, float(r.line), r.pick))
        espn_final = er is not None and er[0] in ('win', 'loss', 'push', 'VOID_dnp')
        start = pd.Timestamp(r.start_utc)
        if not (espn_final or now > start + pd.Timedelta(hours=4)):
            continue
        act = gi.get((int(r.playerId), str(r.game_date_et)))
        if act is None:
            if (str(r.game_date_et), r.team) in done_games or (espn_final and er[0] == 'VOID_dnp'):
                res = 'VOID_dnp'
            else:
                continue          # NHL stats not posted yet: stay PENDING
        else:
            o = 'win' if act > float(r.line) else 'loss' if act < float(r.line) else 'push'
            res = o if r.pick == 'over' else {'win': 'loss', 'loss': 'win', 'push': 'push'}[o]
            p.at[i, 'actual_saves'] = act
        p.at[i, 'result'] = res
        p.at[i, 'graded_utc'] = now.isoformat(timespec='seconds')
        if er is not None:
            p.at[i, 'espn_result'] = er[0]
            p.at[i, 'espn_check'] = 'match' if (er[0] == res) else 'MISMATCH'
    p['units'] = [units(pr, rs) if rs in ('win', 'loss', 'push') else '' for pr, rs in zip(p.pick_price, p.result)]
    p.to_csv(fp, index=False)
    return summary(p)


def _rec(d):
    d = d[d.result.isin(['win', 'loss', 'push'])]
    n = len(d)
    if not n:
        return None
    w, l = int((d.result == 'win').sum()), int((d.result == 'loss').sum())
    u = float(pd.to_numeric(d.units).sum()); be = float(d.pick_price.map(am2p).mean())
    return dict(n=n, w=w, l=l, push=n - w - l, hit=w / max(w + l, 1), u=u, roi=u / n, be=be)


def _fmt(r):
    return f"{r['w']}-{r['l']}-{r['push']} ({r['hit']:.1%}) {r['u']:+.2f}u ROI {r['roi']:.1%} vs BE {r['be']:.1%} n={r['n']}"


def summary(p):
    p = p.copy()
    p['ib'] = p.pick_price.map(in_band)
    ok = p[p.written_before_start.astype(str).eq('True') & p.ib]
    parts = []
    for model in ('saves', 'saves_bc'):
        m = ok[ok.model == model]
        pend = int((~m.result.isin(['win', 'loss', 'push', 'VOID_dnp'])).sum())
        void = int((m.result == 'VOID_dnp').sum())
        r = _rec(m)
        txt = f'{model} {_fmt(r)}' if r else f'{model} 0 graded'
        subs = []
        for st in ('confirmed', 'projected'):
            rs = _rec(m[m.starter_status == st])
            if rs:
                subs.append(f'{st} {rs["w"]}-{rs["l"]}-{rs["push"]} {rs["u"]:+.2f}u')
        nn = r['n'] if r else 0
        parts.append(txt + (f' [{"; ".join(subs)}]' if subs else '') + f'; pending {pend}; void {void}; bar {nn}/{BAR}'
                     + (' REACHED: review' if nn >= BAR else ''))
    out_band = int((~p.ib).sum())
    mis = int((p.espn_check == 'MISMATCH').sum()) if 'espn_check' in p else 0
    return ('saves pregame (paper, locked before puck drop, in-band): ' + ' // '.join(parts)
            + (f'; {out_band} out-of-band logged, not counted' if out_band else '')
            + (f'; ESPN cross-check MISMATCH {mis}' if mis else ''))


def update_last_run(line):
    if not os.path.exists(LAST):
        return
    parts = [x for x in open(LAST).read().strip().split(' | ') if not x.strip().startswith('saves pregame')]
    open(LAST, 'w').write(' | '.join(parts + [line]) + '\n')


if __name__ == '__main__':
    line = grade()
    update_last_run(line)
    print(line)

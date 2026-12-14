"""Grade FORWARD puckline paper picks and add the puckline line to models_extra/shadow/last_run.txt.
Called from extra_markets/grade_extra_nhl.py after grade_shadow.py (grade_shadow.py itself is hash-pinned, untouched).
Results come from extra_markets/graded/nhl_puckline.csv (event + side). Paper only. Idempotent."""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pl_lib as L

BAR = 100
LAST = os.path.join(L.XDIR, 'shadow', 'last_run.txt')


def grade():
    fp = os.path.join(L.HERE, 'forward_picks.csv')
    if not os.path.exists(fp):
        return 'puckline forward: 0 picks yet; bar n=0/100'
    p = pd.read_csv(fp, dtype={'event': str})
    gr = pd.read_csv(os.path.join(L.ROOT, 'extra_markets', 'graded', 'nhl_puckline.csv'), dtype={'event': str})
    gr = gr[gr.result.isin(['win', 'loss', 'push'])].drop_duplicates(['event', 'side'])
    key = gr.set_index(['event', 'side']).result
    for i, r in p.iterrows():
        if str(r.result) in ('PENDING', 'nan', 'None') and (r.event, r.side) in key.index:
            p.at[i, 'result'] = key[(r.event, r.side)]
    p['units'] = [L.units(pr, rs) if rs in ('win', 'loss', 'push') else '' for pr, rs in zip(p.price, p.result)]
    p.to_csv(fp, index=False)
    g = p[p.result.isin(['win', 'loss', 'push']) & p.written_before_start.astype(str).eq('True')]
    pend = int((~p.result.isin(['win', 'loss', 'push'])).sum())
    n = len(g)
    if not n:
        return f'puckline forward: 0 graded picks ({pend} pending); bar n=0/{BAR}'
    w, l = int((g.result == 'win').sum()), int((g.result == 'loss').sum())
    u = float(g.units.astype(float).sum()); be = g.price.map(L.am2p).mean()
    return (f'puckline forward (pregame, paper): {w}-{l}-{n-w-l} ({w/n:.1%}) {u:+.2f}u ROI {u/n:.1%} vs BE {be:.1%} '
            f'n={n}; {pend} pending; bar n={n}/{BAR} forward in-band' + (' REACHED: review' if n >= BAR else ''))


def update_last_run(line):
    if not os.path.exists(LAST):
        return
    parts = [x for x in open(LAST).read().strip().split(' | ') if not x.strip().startswith('puckline')]
    open(LAST, 'w').write(' | '.join(parts + [line]) + '\n')


if __name__ == '__main__':
    line = grade()
    update_last_run(line)
    print(line)

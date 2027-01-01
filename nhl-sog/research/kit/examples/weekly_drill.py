"""Weekly drill (run by the morning job on Wednesdays): the same subset checks each week, season and last 14 days, so a
new pattern or a fading one shows up without anyone asking. Report only; exploratory; the IDEAS bar is |z| >= 3.

Subsets of the 5+ of 7 list (pick type, defensemen by pair, forwards by line, market >60%, home/road, opponent defense
vs the player's role), the card's shots picks vs the whole list, and beyond-model / beyond-DK tests on all graded lines.
Flags: a subset not yet in IDEAS that clears |z| >= 3; a tracked subset whose last 14 days turned negative; any subset
whose last-14-day edge has the opposite sign to its season edge with |z| >= 2.

Run from nhl-sog/:  python3 -m research.kit.examples.weekly_drill [--out FILE] [--days 14]
"""
import glob, os, re, sys
import numpy as np
import pandas as pd
from research.kit import data, stats
from research.kit.examples.pairings import gate_slots

TRACKED = {   # subsets already in IDEAS.md / under test: reported, flagged only if they fade
    'Over 1.5': 'row 32, pick_rule_test', 'Defensemen': 'row 40', 'D pairs 1-2': 'row 40', 'Bottom-six F overs': 'row 41',
    'Over 3.5+': 'card rule: Disagree', 'Under 2.5+': 'card rule: Disagree', 'Market above 60%': 'card rule: thin',
}


def summary(S):
    if len(S) < 12:
        return None
    b = stats.boot(((S.hit - S.nv) * 100).values, S.gameId.values)
    return dict(w=int((S.result == 'W').sum()), l=int((S.result == 'L').sum()), u=float(S.u.sum()),
                edge=b['mean'], lo=b['lo'], hi=b['hi'], z=b['z'], n=len(S))


def card_picks():
    """Shots picks from the pipeline's FINAL CALL files: (slate, player, side, line)."""
    out = []
    rx = re.compile(r'^(?P<player>.+?) \([A-Z]{2,3}\), .+?, [\d:]+ [AP]M PT, (?P<side>OVER|UNDER) (?P<line>[\d.]+) shots')
    for f in glob.glob('picks/*_final_call.txt'):
        d = int(os.path.basename(f)[:8])
        for ln in open(f, encoding='utf-8').read().splitlines()[1:]:
            m = rx.match(ln.strip())
            if m:
                out.append((d, m['player'], m['side'], float(m['line'])))
    return pd.DataFrame(out, columns=['slate', 'player', 'side', 'line']).drop_duplicates()


def main():
    a = sys.argv[1:]
    out = a[a.index('--out') + 1] if '--out' in a else None
    days = int(a[a.index('--days') + 1]) if '--days' in a else 14
    G = gate_slots()
    M = data.majority()
    M = M[M.result.isin(['W', 'L'])].copy()
    M['u'] = pd.to_numeric(M.units, errors='coerce')
    M['slate'] = M.slate.astype(int); M['nhl_id'] = M.nhl_id.astype(int)
    M = M.merge(G, on=['slate', 'nhl_id', 'line'], how='left')
    L = data.lines().copy()
    L['slate'] = L.slate.astype(int); L['nhl_id'] = L.nhl_id.astype(int)
    M = M.merge(L[['slate', 'nhl_id', 'line', 'opp_slot_ratio']].drop_duplicates(['slate', 'nhl_id', 'line']),
                on=['slate', 'nhl_id', 'line'], how='left')
    isD = M.pos_x.astype(str).str.upper().str.startswith('D') | M.ev_base.astype(str).str.startswith('d')
    o, un = M.side == 'OVER', M.side == 'UNDER'
    subsets = {
        'All 5+ of 7': M.index == M.index,
        'Over 1.5': o & (M.line == 1.5), 'Over 2.5': o & (M.line == 2.5), 'Over 3.5+': o & (M.line >= 3.5),
        'Under 1.5': un & (M.line == 1.5), 'Under 2.5+': un & (M.line >= 2.5),
        'Defensemen': isD, 'D pairs 1-2': isD & M.ev_base.isin(['d1', 'd2']), 'D pair 3': isD & (M.ev_base == 'd3'),
        'Forwards': ~isD, 'F lines 1-2': M.ev_base.isin(['f1', 'f2']), 'Bottom-six F overs': o & M.ev_base.isin(['f3', 'f4']),
        'Market above 60%': M.nv > 0.60, 'Home': M.homeRoad == 'H', 'Road': M.homeRoad == 'R',
        'Opp weak D vs role (>1.05)': M.opp_slot_ratio > 1.05, 'Opp strong D vs role (<0.95)': M.opp_slot_ratio < 0.95,
    }
    last = M.slate.max()
    cut = int((pd.Timestamp(str(last)) - pd.Timedelta(days=days - 1)).strftime('%Y%m%d'))
    rows, flags = [], []
    for name, mask in subsets.items():
        s, r = summary(M[mask]), summary(M[mask & (M.slate >= cut)])
        rows.append((name, s, r))
        if s is None:
            continue
        if name not in TRACKED and name != 'All 5+ of 7' and abs(s['z']) >= 3:
            flags.append(f"NEW: {name} clears the bar this season (edge {s['edge']:+.1f}, z {s['z']:+.1f}, n {s['n']}); not yet in IDEAS")
        if name in TRACKED and s['edge'] > 0 and r is not None and r['edge'] < 0:
            flags.append(f"FADING: {name} ({TRACKED[name]}) is negative over the last {days} days "
                         f"(edge {r['edge']:+.1f}, z {r['z']:+.1f}, n {r['n']}) vs season {s['edge']:+.1f}")
        if r is not None and np.sign(r['edge']) != np.sign(s['edge']) and abs(r['z']) >= 2:
            flags.append(f"REVERSAL: {name} last {days} days {r['edge']:+.1f} (z {r['z']:+.1f}) vs season {s['edge']:+.1f}")

    # card picks vs the whole list (pipeline era)
    C = card_picks()
    card_line = 'Card shots picks: none graded yet'
    if len(C):
        K = M.merge(C, on=['slate', 'player', 'side', 'line'])
        lst = M[M.slate >= C.slate.min()]
        if len(K):
            card_line = (f"Card shots picks since {C.slate.min()}: {int((K.result == 'W').sum())}-{int((K.result == 'L').sum())} "
                         f"({K.u.sum():+.1f}u) vs all 5+ of 7 sides {int((lst.result == 'W').sum())}-{int((lst.result == 'L').sum())} "
                         f"({lst.u.sum():+.1f}u)")

    # beyond the model / beyond DK on every graded line
    L = L.merge(G, on=['slate', 'nhl_id', 'line'], how='left')
    L['isD'] = (L.pos.astype(str).str.upper().str.startswith('D') | L.ev_base.astype(str).str.startswith('d')).astype(float)
    L['bottom6'] = L.ev_base.isin(['f3', 'f4']).astype(float)
    beyond = []
    for x, std in (('isD', False), ('bottom6', False), ('opp_slot_ratio', True), ('opp_blk_r20', True)):
        S = L.dropna(subset=[x, 'mu', 'nv_over', 'y']).copy()
        if len(S) < 300:
            continue
        S[x] = np.array(S[x].astype(float).values, copy=True)
        if std:
            S[x] = (S[x] - S[x].mean()) / S[x].std()
        bm, bk = stats.beyond_model(S, x, standardize=False), stats.beyond_market(S, x, standardize=False)
        beyond.append(f"{x:15s} beyond model z {float(bm['z']):+.1f} | beyond DK z {float(bk['z']):+.1f} (n {len(S)})")
        if abs(float(bm['z'])) >= 3 or abs(float(bk['z'])) >= 3:
            flags.append(f"NEW: {x} predicts shots beyond the {'model' if abs(float(bm['z'])) >= 3 else 'market'} "
                         f"(z {float(bm['z']):+.1f} / {float(bk['z']):+.1f}) on all graded lines")

    f = lambda d: '–' if d is None else f"{d['w']}-{d['l']} {d['u']:+.1f}u edge {d['edge']:+.1f} z {d['z']:+.1f}"
    lines = [f"Weekly drill, 5+ of 7 sides through {last} (last {days} days from {cut}); edge = hit − DK no-vig, pts",
             'FLAGS: ' + ('none' if not flags else ''), *[f'- {x}' for x in flags], '',
             f"{'subset':30s} {'season':36s} last {days} days"]
    lines += [f"{n:30s} {f(s):36s} {f(r)}" + (f"   [{TRACKED[n]}]" if n in TRACKED else '') for n, s, r in rows]
    lines += ['', card_line, '', 'All graded lines:', *beyond]
    text = '\n'.join(lines) + '\n'
    if out:
        os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
        open(out, 'w', encoding='utf-8').write(text)
    print(text)


if __name__ == '__main__':
    main()

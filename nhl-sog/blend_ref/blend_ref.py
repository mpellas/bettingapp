#!/usr/bin/env python3
"""Blended probability reference for one NHL window pass (display only; added 2026-12-20 at yinzerduck's request).

Usage: python3 blend_ref/blend_ref.py YYYYMMDD HHMM
       python3 blend_ref/blend_ref.py YYYYMMDD_HHMM

Definition (Dec 20 code audit, recommendations 1 and 2):
    mu_cal       = exp(0.11 + 0.86 * log(mu_raw))         mu_raw = frozen champion mean (before the blocking adjustment)
    p_model_cal  = NB P(over) at the line, k = 21.864496795480857 (champion k)
    p_blend_over = 0.25 * p_model_cal + 0.75 * DK no-vig P(over)
    For an UNDER side every probability is flipped: P(under) = 1 - P(over).

Sides listed: every side in this pass that is an official pick (sheet status 'DK bet'), a 'Fliff check', or reached
5+ of 7 (sheet agrees_n >= 5), read from sheets/<DATE>_D_<HHMM>_picks.xlsx; probabilities from picks/<DATE>_D_<HHMM>.csv.
Read-only on all pipeline outputs. Writes only picks/<DATE>_<HHMM>_blend.txt. Never changes picks, gates, sheets or bets.
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
A, B = 0.11, 0.86          # AUDIT.md Dec 20, Logic 2: log E[shots] = 0.11 + 0.86 * log(mu)
W_MODEL = 0.25             # AUDIT.md Dec 20, Logic 1: p = 0.25 * p_model_cal + 0.75 * DK no-vig
K = 21.864496795480857     # champion c3ab760178 NB dispersion
HEADER = 'Blended probability (25/75 audit blend, reference only, not bets)'
NONE = 'No 5+ of 7 or card sides this pass.'
CARD_STATUS = {'DK bet', 'Fliff check'}
import importlib.util as _bd_util
_bd_spec = _bd_util.spec_from_file_location("book_display", "/workspace/nhl-sog/ops/book_display.py")
_bd = _bd_util.module_from_spec(_bd_spec)
_bd_spec.loader.exec_module(_bd)



def parse_args(argv):
    if len(argv) == 1 and '_' in argv[0]:
        d, t = argv[0].split('_', 1)
    elif len(argv) == 2:
        d, t = argv
    else:
        sys.exit('usage: python3 blend_ref/blend_ref.py YYYYMMDD HHMM   (or YYYYMMDD_HHMM)')
    if not (len(d) == 8 and d.isdigit() and len(t) == 4 and t.isdigit()):
        sys.exit(f'bad date/tag: {d} {t}')
    return d, t


def p_over(mu, line):
    mu = np.asarray(mu, float); line = np.asarray(line, float)
    return 1 - stats.nbinom.cdf(np.floor(line), K, K / (K + mu))


def team_abbrev():
    """nhl_id -> team abbrev from the latest game-log row (read-only; same source as majority/majority_flags.py)."""
    try:
        g = pd.read_pickle(os.path.join(ROOT, 'data', 's2026.pkl'))
        last = g.sort_values('gameDate').drop_duplicates('playerId', keep='last').set_index('playerId')
        return last.teamAbbrev.to_dict()
    except Exception:
        return {}


def fmt_dk(x):
    x = int(round(float(str(x).replace('+', ''))))
    return f'+{x}' if x > 0 else str(x)


def main():
    DATE, T = parse_args(sys.argv[1:])
    pf = os.path.join(ROOT, 'picks', f'{DATE}_D_{T}.csv')
    sf = os.path.join(ROOT, 'sheets', f'{DATE}_D_{T}_picks.xlsx')
    out = os.path.join(ROOT, 'picks', f'{DATE}_{T}_blend.txt')
    if not os.path.exists(pf): sys.exit(f'no pass file {pf}')
    if not os.path.exists(sf): sys.exit(f'no sheet {sf}')
    P = pd.read_csv(pf)
    if 'mu_raw' not in P.columns:
        P['mu_raw'] = P['mu']   # passes before 2026-12-19: mu is the raw champion mean
    S = pd.read_excel(sf, sheet_name='Picks')
    S['side'] = S.side.astype(str).str.upper()
    n7 = pd.to_numeric(S.agrees_n, errors='coerce').fillna(0)
    card_status = {'DK bet'} if _bd.paused() else CARD_STATUS
    keep = S.status.astype(str).isin(card_status) | (n7 >= 5)
    L = S[keep].copy(); L['n7'] = n7[keep].astype(int)
    lines = [HEADER]
    if L.empty:
        lines.append(NONE)
    else:
        teams = team_abbrev()
        L = L.sort_values(['game', 'n7', 'player', 'side'], ascending=[True, False, True, True])
        for r in L.itertuples():
            m = P[(P.player == r.player) & (np.isclose(P.line.astype(float), float(r.line)))]
            if m.empty:
                lines.append(f'- {r.player} {r.side} {float(r.line):g}, {r.game}, {r.n7} of 7: not found in pass file, no blend')
                continue
            m = m.iloc[0]; over = r.side == 'OVER'
            p_cal_over = float(p_over(np.exp(A + B * np.log(float(m.mu_raw))), float(m.line)))
            nv_over = float(m.nv_over)
            blend_over = W_MODEL * p_cal_over + (1 - W_MODEL) * nv_over
            flip = (lambda x: x) if over else (lambda x: 1 - x)
            pb, nv, pm = flip(blend_over), flip(nv_over), flip(float(m.p_model_over))
            tm = teams.get(m.nhl_id)
            tag = f' ({tm})' if isinstance(tm, str) else ''
            label = '' if str(r.status) in ('Skipped', 'nan') else f' [{r.status}]'
            if _bd.paused() and str(r.status) == 'Fliff check':
                label = ''
            edge = (pb - nv) * 100
            lines.append(f'- {r.player}{tag} {r.side} {float(r.line):g}, {r.game}, {r.n7} of 7, DK {fmt_dk(r.dk_price)}: '
                         f'blended {pb * 100:.1f}% vs DK no-vig {nv * 100:.1f}% ({edge:+.1f} pts); model {pm * 100:.1f}%{label}')
    txt = '\n'.join(lines) + '\n'
    with open(out, 'w') as f:
        f.write(txt)
    print(txt, end='')


if __name__ == '__main__':
    main()

"""Grade the cal2 paper layer (PREREG.md) and write sidecars/cal2/forward_summary.md.

Usage:  python3 sidecars/cal2/grade_cal2.py [--since YYYYMMDD] [--until YYYYMMDD] [--all] [--out PATH]
  --since/--until/--all are for backtests only (report only); the decision always uses config.json's start
  and window size. --all scores every line instead of cutting the window at its pre-registered size.

cal2 is a fixed function of each line's logged live mean (graded/<slate>.csv `mu`) and the player's pooled shot rate
from games before that game (common_cal2.py), so it needs no live scorer. Paper only: it never feeds lists, cards,
gates, sheets, picks or bets, and this script writes only the summary file.
"""
import hashlib, os, sys
import numpy as np, pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common_cal2 import CFG, NHL, load_logs, pooled, layer_mu  # noqa: E402

CHAMP = 'c3ab760178+blk'


def check_pins():
    bad = []
    for ln in open(os.path.join(HERE, 'FROZEN.sha1')):
        ln = ln.strip()
        if not ln or ln.startswith('#'):
            continue
        h, f = ln.split(None, 1)
        p = os.path.join(HERE, f)
        if not os.path.exists(p) or hashlib.sha1(open(p, 'rb').read()).hexdigest() != h:
            bad.append(f)
    if bad:
        sys.exit(f'REFUSING: pinned files changed: {bad}')


def watch_notes():
    out = []
    p = os.path.join(HERE, 'WATCH.sha1')
    if not os.path.exists(p):
        return out
    for ln in open(p):
        ln = ln.strip()
        if not ln or ln.startswith('#'):
            continue
        h, f = ln.split(None, 1)
        fp = os.path.normpath(os.path.join(HERE, f))
        now = hashlib.sha1(open(fp, 'rb').read()).hexdigest() if os.path.exists(fp) else 'missing'
        if now != h:
            out.append(f'- WARN: `{f}` changed since the PREREG commit ({h[:8]} -> {now[:8]}). See PREREG.md (window rules).')
    return out


def nb_over(mu, line, k):
    mu = np.asarray(mu, float)
    return 1 - stats.nbinom.cdf(np.floor(line), k, k / (k + mu))


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d, games):
    d = np.asarray(d, float); g = np.asarray(games)
    ug, gi = np.unique(g, return_inverse=True)
    s = np.bincount(gi, weights=d, minlength=len(ug)); c = np.bincount(gi, minlength=len(ug)).astype(float)
    rng = np.random.default_rng(CFG['seed'])
    W = np.stack([np.bincount(rng.integers(0, len(ug), len(ug)), minlength=len(ug)) for _ in range(CFG['bootstrap_draws'])])
    m = (W @ s) / (W @ c)
    return d.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)


def load_graded(since, until):
    fr = []
    gdir = os.path.join(NHL, 'graded')
    for f in sorted(os.listdir(gdir)):
        s = f[:8]
        if len(f) == 12 and f.endswith('.csv') and s.isdigit() and since <= s <= until:
            d = pd.read_csv(os.path.join(gdir, f)); d['slate'] = s; fr.append(d)
    if not fr:
        return pd.DataFrame()
    G = pd.concat(fr, ignore_index=True)
    G = G[(G.status == 'OK') & G.actual.notna() & (G.mu > 0) & G.nv_over.between(0.01, 0.99) & G.p_model_over.notna()]
    return G.sort_values(['slate', 'gameId', 'nhl_id', 'line']).drop_duplicates(['slate', 'nhl_id', 'line']).copy()


def main():
    args = sys.argv[1:]
    check_pins()
    start = CFG['start']
    since = args[args.index('--since') + 1] if '--since' in args else start
    until = args[args.index('--until') + 1] if '--until' in args else '99999999'
    out = args[args.index('--out') + 1] if '--out' in args else os.path.join(HERE, 'forward_summary.md')
    backtest = since != start or until != '99999999' or '--all' in args
    L = ['# cal2 paper layer: forward summary', '']
    if backtest:
        L += [f'**BACKTEST / OVERRIDE WINDOW {since}..{until}: not the pre-registered window, report only.**', '']
    L += watch_notes()
    G = load_graded(since, until)
    if G.empty:
        L.append('No graded slates in the window yet.')
        open(out, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L)); return
    # the window stops at the slate before the champion label changes (e.g. an R1 promotion)
    cut_note = ''
    if not backtest and 'model_hash' in G:
        other = G[G.model_hash.astype(str) != CHAMP]
        if len(other):
            first = other.slate.min(); G = G[G.slate < first]
            cut_note = f'Champion label changed on {first}; the window ends at the slate before it.'
    keys = set(zip(G.nhl_id, G.gameId))
    P = pooled(load_logs(), keys)
    n_all = len(G)
    G = G.merge(P, left_on=['nhl_id', 'gameId'], right_on=['playerId', 'gameId'], how='inner')
    G = G[G.mu_pool.notna() & (G.mu_pool > 0)].copy()
    # window: whole slates until n_lines from min_games
    done = False
    if not backtest:
        keep, n, games = [], 0, set()
        for s, d in G.groupby('slate', sort=True):
            keep.append(s); n += len(d); games |= set(d.gameId)
            if n >= CFG['n_lines'] and len(games) >= CFG['min_games']:
                done = True; break
        G = G[G.slate.isin(keep)]
    y = (G.actual > G.line).astype(float).values; a = G.actual.values.astype(float); k = CFG['k']
    mu_c = G.mu.values; mu_2 = layer_mu(mu_c, G.mu_pool.values)
    p_c = G.p_model_over.values; p_2 = nb_over(mu_2, G.line.values, k); p_dk = G.nv_over.values
    nll_c = -stats.nbinom.logpmf(a, k, k / (k + mu_c)); nll_2 = -stats.nbinom.logpmf(a, k, k / (k + mu_2))
    g = G.gameId.values; n, ng = len(G), len(np.unique(g)); last = G.slate.max()
    prim = boot(nll_2 - nll_c, g); g1 = boot(ll(p_2, y) - ll(p_c, y), g); cal_gap = p_2.mean() - y.mean()
    if done:
        ok = prim[2] < 0 and g1[0] <= 0 and abs(cal_gap) <= 0.02
        status = 'WINDOW COMPLETE: ' + ('PASS' if ok else 'FAIL')
    elif cut_note:
        enough = n >= CFG['min_lines_if_cut_short'] and len(np.unique(g)) >= CFG['min_games_if_cut_short']
        ok = prim[2] < 0 and g1[0] <= 0 and abs(cal_gap) <= 0.02
        status = ('WINDOW CUT SHORT: ' + ('PASS' if ok else 'FAIL')) if enough else 'INCONCLUSIVE (cut short below minimum)'
    elif last >= CFG['deadline']:
        status = 'INCONCLUSIVE (deadline passed before size reached)'
    else:
        status = 'INTERIM, report only'
    L += [f'Status: **{status}**', f'- Window: {n} of {CFG["n_lines"]} lines, {ng} of {CFG["min_games"]} games; slates {G.slate.min()} to {last}. '
          f'Graded OK lines in range {n_all}; scored {n}.']
    if cut_note:
        L.append(f'- {cut_note}')
    L += [f'- **Primary**, shot-count log loss (NB, k {k:.2f}), cal2 minus champion: {prim[0]:+.5f} (95% {prim[1]:+.5f} to {prim[2]:+.5f}). Pass needs the upper end below 0.',
          f'- Guard 1, P(over) log loss, cal2 minus champion: {g1[0]:+.5f} (95% {g1[1]:+.5f} to {g1[2]:+.5f}). Pass needs the mean at or below 0.',
          f'- Guard 2, calibration: cal2 mean P(over) {p_2.mean()*100:.1f}% vs actual {y.mean()*100:.1f}% (gap {cal_gap*100:+.1f} pts; must be within 2.0).']
    dk2, dkc = boot(ll(p_2, y) - ll(p_dk, y), g), boot(ll(p_c, y) - ll(p_dk, y), g)
    L += ['', '**Report only**',
          f'- P(over) log loss vs DK no-vig: cal2 {dk2[0]:+.5f} (95% {dk2[1]:+.5f} to {dk2[2]:+.5f}); champion {dkc[0]:+.5f} (95% {dkc[1]:+.5f} to {dkc[2]:+.5f}).',
          '', '| Group | n | Over rate: champion / cal2 / DK / actual |', '| --- | --- | --- |']
    grp = [('Line 1.5', G.line <= 1.5), ('Line 2.5', (G.line > 1.5) & (G.line <= 2.5)), ('Line 3.5+', G.line > 2.5),
           ('mu < 1.75', mu_c < 1.75), ('mu 1.75-2.5', (mu_c >= 1.75) & (mu_c < 2.5)), ('mu 2.5+', mu_c >= 2.5)]
    for name, m in grp:
        m = np.asarray(m)
        if m.sum():
            L.append(f'| {name} | {m.sum()} | {p_c[m].mean()*100:.1f} / {p_2[m].mean()*100:.1f} / {p_dk[m].mean()*100:.1f} / {y[m].mean()*100:.1f} |')
    z_c = stats.nbinom.pmf(0, k, k / (k + mu_c)).mean(); z_2 = stats.nbinom.pmf(0, k, k / (k + mu_2)).mean()
    L += ['', f'P(0 shots): champion {z_c*100:.1f}% / cal2 {z_2*100:.1f}% / actual {(a == 0).mean()*100:.1f}%.',
          '', f'Graded through {last}. See PREREG.md for the decision rules.']
    open(out, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()

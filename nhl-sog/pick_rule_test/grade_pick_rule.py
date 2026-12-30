"""Grade the pick-rule paper test (PREREG.md) and write pick_rule_test/forward_summary.md.

Usage:  python3 pick_rule_test/grade_pick_rule.py [--since YYYYMMDD] [--until YYYYMMDD] [--all] [--out PATH]
  --since/--until/--all are for backtests only (report only); the decision always uses config.json's start
  and the window sizes. --all scores every row instead of cutting the window at its pre-registered size.

Paper only. Reads majority/graded_sides.csv and graded/<slate>.csv; writes nothing else.
Edge  = hit (1/0) minus DK no-vig probability of the side at decision time D (graded nv_over).
CLV   = DK no-vig at close minus at D, toward the side, in points; only where line_C == line and status OK.
Intervals: game-clustered bootstrap (resample gameId), seed and draws from config.json.
"""
import hashlib, json, os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, 'config.json')))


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
    """Files outside this folder that define the inputs. A change is reported, not fatal."""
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
            out.append(f'- WARN: `{f}` changed since the PREREG commit ({h[:8]} -> {now[:8]}). Report results before and after the change separately.')
    return out


def load_graded(since, until):
    fr = []
    gdir = os.path.join(ROOT, 'graded')
    for f in sorted(os.listdir(gdir)):
        s = f[:8]
        if len(f) == 12 and f.endswith('.csv') and s.isdigit() and since <= s <= until:
            d = pd.read_csv(os.path.join(gdir, f))
            d['slate'] = s
            fr.append(d)
    if not fr:
        return pd.DataFrame()
    G = pd.concat(fr, ignore_index=True)
    G = G.sort_values(['slate', 'gameId', 'nhl_id', 'line']).drop_duplicates(['slate', 'nhl_id', 'line'])
    return G


def side_cols(X):
    """Add hit, nv_side, edge, clv for rows with columns side, line, actual, nv_over, nv_over_C, line_C, status."""
    over = X.side.str.upper().eq('OVER')
    X['hit'] = np.where(over, X.actual > X.line, X.actual < X.line).astype(float)
    X['nv_side'] = np.where(over, X.nv_over, 1 - X.nv_over)
    X['edge'] = X.hit - X.nv_side
    ok_c = X.status.eq('OK') & (X.line_C == X.line) & X.nv_over_C.notna()
    X['clv'] = np.where(ok_c, np.where(over, X.nv_over_C - X.nv_over, X.nv_over - X.nv_over_C), np.nan)
    return X


def boot(vals, games):
    """Mean and game-clustered bootstrap percentiles (one-sided alpha from config, plus 95%)."""
    v = np.asarray(vals, float); g = np.asarray(games)
    keep = ~np.isnan(v); v, g = v[keep], g[keep]
    if len(v) == 0:
        return dict(n=0)
    ug, gi = np.unique(g, return_inverse=True)
    s = np.bincount(gi, weights=v, minlength=len(ug)); c = np.bincount(gi, minlength=len(ug)).astype(float)
    rng = np.random.default_rng(CFG['seed'])
    W = np.stack([np.bincount(rng.integers(0, len(ug), len(ug)), minlength=len(ug)) for _ in range(CFG['bootstrap_draws'])])
    m = (W @ s) / (W @ c)
    a = CFG['alpha_one_sided_each_arm'] * 100
    return dict(n=len(v), games=len(ug), mean=v.mean(),
                lo=np.percentile(m, a), hi=np.percentile(m, 100 - a),
                lo95=np.percentile(m, 2.5), hi95=np.percentile(m, 97.5))


def window(X, n_sides, min_games, count_col):
    """First whole slates, in slate order, until n_sides counted rows from min_games games. Returns (rows, reached)."""
    X = X.sort_values('slate')
    out, n, games = [], 0, set()
    for s, d in X.groupby('slate', sort=True):
        out.append(d)
        n += int(d[count_col].notna().sum()); games |= set(d.gameId)
        if n >= n_sides and len(games) >= min_games:
            return pd.concat(out), True
    return (pd.concat(out) if out else X.iloc[:0]), False


def arm1(G, since, until):
    S = pd.read_csv(os.path.join(ROOT, 'majority', 'graded_sides.csv'), dtype={'date': str})
    S = S[(S.date >= since) & (S.date <= until)]
    S = S[(S.agrees_n >= 5) & S.side.str.upper().eq('OVER') & (S.line == 1.5) & S.result.isin(['W', 'L'])]
    S = S.sort_values(['date', 'list_id']).drop_duplicates(['date', 'nhl_id', 'side', 'line'])
    n_list = len(S)
    cols = ['slate', 'nhl_id', 'line', 'gameId', 'nv_over', 'nv_over_C', 'line_C', 'status', 'actual']
    X = S.rename(columns={'date': 'slate', 'actual': 'actual_list', 'gameId': 'gameId_list'}).merge(
        G[cols], on=['slate', 'nhl_id', 'line'], how='inner')
    X = X[X.status.isin(CFG['edge_statuses']) & X.nv_over.notna() & X.actual.notna()].copy()
    return side_cols(X), n_list


def arm2(G):
    X = G[G.status.eq('OK') & G.nv_over.between(0.01, 0.99) & G.p_model_over.notna() & G.actual.notna()].copy()
    d = X.p_model_over - X.nv_over
    cut = CFG['arm2']['edge_cut']
    X = X[d.abs() >= cut].copy()
    X['side'] = np.where(d.loc[X.index] > 0, 'OVER', 'UNDER')
    X['model_edge'] = d.loc[X.index].abs()
    return side_cols(X)


def fmt(r, scale=100, dp=1):
    if r.get('n', 0) == 0:
        return 'n 0'
    return (f"{r['mean']*scale:+.{dp}f} (95% {r['lo95']*scale:+.{dp}f} to {r['hi95']*scale:+.{dp}f}; "
            f"decision range {r['lo']*scale:+.{dp}f} to {r['hi']*scale:+.{dp}f}), n {r['n']}, {r['games']} games")


def main():
    args = sys.argv[1:]
    check_pins()
    start = CFG['start']
    since = args[args.index('--since') + 1] if '--since' in args else start
    until = args[args.index('--until') + 1] if '--until' in args else '99999999'
    out = args[args.index('--out') + 1] if '--out' in args else os.path.join(HERE, 'forward_summary.md')
    backtest = since != start or until != '99999999' or '--all' in args
    G = load_graded(since, until)
    L = ['# Pick-rule paper test: forward summary', '']
    if backtest:
        L += [f'**BACKTEST / OVERRIDE WINDOW {since}..{until}: not the pre-registered window, report only.**', '']
    L += watch_notes()
    if G.empty:
        L += ['No graded slates in the window yet.']
        open(out, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L)); return
    a1, n_list = arm1(G, since, until)
    a2 = arm2(G)
    c1, c2 = CFG['arm1'], CFG['arm2']
    if '--all' in args:   # backtests: score every row, no window cut
        w1, done1, w2, done2 = a1, False, a2, False
    else:
        w1, done1 = window(a1, c1['n_sides'], c1['min_games'], 'edge')
        w2, done2 = window(a2, c2['n_sides'], c2['min_games'], 'clv')
    last = G.slate.max()

    # Arm 1
    e1, v1 = boot(w1.edge, w1.gameId), boot(w1.clv, w1.gameId)
    fut = a1.sort_values('slate').head(c1['futility_after'])
    f1 = boot(fut.edge, fut.gameId) if len(fut) >= c1['futility_after'] else None
    if f1 is not None and f1['hi95'] < 0:
        st1 = 'STOPPED: FAIL (futility at first 150 sides)'
    elif done1:
        st1 = 'WINDOW COMPLETE: ' + ('PASS' if (e1['lo'] > 0 and v1.get('mean', -1) >= 0) else 'FAIL')
    elif last >= c1['deadline']:
        st1 = 'INCONCLUSIVE (deadline passed before size reached)'
    else:
        st1 = 'INTERIM, report only'
    L += ['', '## Arm 1: Over 1.5 at 5+ of 7',
          f'Status: **{st1}**',
          f'- Window: {len(w1)} of {c1["n_sides"]} sides needed, {w1.gameId.nunique()} of {c1["min_games"]} games; slates {w1.slate.min() if len(w1) else "-"} to {w1.slate.max() if len(w1) else "-"}.',
          f'- Listed sides in range: {n_list}; matched to graded D lines: {len(a1)}.',
          f'- Primary, edge vs DK no-vig (pts): {fmt(e1)}. Pass needs the decision-range low end above 0.',
          f'- Condition, CLV (pts toward side): {fmt(v1, 100, 2)}. Pass needs the mean at or above 0.',
          f'- Hit rate {w1.hit.mean()*100:.1f}% vs DK no-vig {w1.nv_side.mean()*100:.1f}%.' if len(w1) else '- No sides yet.']
    if f1 is not None:
        L.append(f'- Futility check (first {c1["futility_after"]} sides): edge {f1["mean"]*100:+.1f}, 95% upper {f1["hi95"]*100:+.1f}; stops only if the upper end is below 0.')
    if len(w1):
        L += ['', '| Market P(side) at D | n | Edge (pts) |', '| --- | --- | --- |']
        b = pd.cut(w1.nv_side, [0, 0.55, 0.60, 1.0], labels=['under 55%', '55-60%', 'over 60%'])
        for k, d in w1.groupby(b, observed=True):
            L.append(f'| {k} | {len(d)} | {d.edge.mean()*100:+.1f} |')

    # Arm 2
    v2, e2 = boot(w2.clv, w2.gameId), boot(w2.edge, w2.gameId)
    if done2:
        st2 = 'WINDOW COMPLETE: ' + ('PASS' if v2['lo'] > 0 else 'FAIL')
    elif last >= c2['deadline']:
        st2 = 'INCONCLUSIVE (deadline passed before size reached)'
    else:
        st2 = 'INTERIM, report only'
    L += ['', '## Arm 2: model edge of 4+ pts on the side the champion favors',
          f'Status: **{st2}**',
          f'- Window: {int(w2.clv.notna().sum())} of {c2["n_sides"]} sides with a close, {w2.gameId.nunique()} of {c2["min_games"]} games; slates {w2.slate.min() if len(w2) else "-"} to {w2.slate.max() if len(w2) else "-"}.',
          f'- Primary, CLV (pts toward side): {fmt(v2, 100, 2)}. Pass needs the decision-range low end above 0.',
          f'- Report only, edge vs DK no-vig (pts): {fmt(e2)}.']
    if len(w2):
        L += ['', '| Model edge | n | Edge (pts) | CLV (pts) |', '| --- | --- | --- | --- |']
        b = pd.cut(w2.model_edge, [0.04, 0.06, 0.08, 0.12, 1.0], labels=['4-6', '6-8', '8-12', '12+'], include_lowest=True)
        for k, d in w2.groupby(b, observed=True):
            L.append(f'| {k} | {len(d)} | {d.edge.mean()*100:+.1f} | {d.clv.mean()*100:+.2f} |')
    L += ['', f'Graded through {last}. Decision ranges are one-sided {CFG["alpha_one_sided_each_arm"]*100:.2f}% per arm (Bonferroni over two arms). See PREREG.md.']
    open(out, 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()

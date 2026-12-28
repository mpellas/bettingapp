"""Shadow grading for the extra NHL paper models. Data only, off the real card.

Runs each time extra_markets/grade_extra_nhl.py runs (hooked at the end; that runs nightly from
majority/grade_majority.py). Rewritten 2026-11-22 after review: it now SCORES NEW GAMES FORWARD instead of
re-reading the training script's one-off picks files.

Each run:
 1. Refreshes 2026 NHL stats (free api.nhle.com) into models_extra/data/forward/ (incremental: re-pulls only the
    last few days, so a row seen mid-game is replaced). Training data in data/ is never touched.
 2. Builds features with the SAME code as train_and_backtest.py (strictly prior games only; leakage-tested there)
    and predicts with the FROZEN models in models/ (points.txt, saves.txt). Nothing is retrained here.
 3. Joins captured DraftKings D prices from extra_markets/graded/nhl_{points,saves}.csv for games on or after
    FORWARD_START, picks the +edge side at the D price (same rule as the backtest), and appends to
    shadow/forward_picks.csv. A pick, once written, is never changed; only a PENDING result is updated.
    No price is invented: a side without a captured D price gets no pick.
 4. Reports the selection-period numbers (shadow/*_oos_picks.csv, in-sample, NOT counted) separately from the
    forward record. The ~100-side review bar counts forward in-band graded sides only.

Guards (added 2026-11-22 late): (a) each model file's md5 must equal the one the training run wrote to
backtest_results.json, or that model's picks are held; (b) a points pick is held (not written) while any earlier
game for that player lacks PP TOI (data/s20xx.pkl behind), because zero-filled PP TOI lowers predictions ~20%.

Models: points, saves, saves_bc (saves + mean 2026 bias from goalie-games strictly before the game date).
Puckline stays outcome-only until captured puckline prices are graded.
Does not write picks/, does not touch the SOG card or the frozen SOG models.
"""
import os, sys, json, contextlib, datetime as dt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(ROOT)
from common import MOD, SHADOW, DATA, in_band, summarize_bets

FORWARD_START = '2026-11-23'   # NHL (ET) game date. Everything before is the selection period.
BAR = 100
FWD = os.path.join(DATA, 'forward')
LEDGER = os.path.join(SHADOW, 'forward_picks.csv')
LOG = os.path.join(SHADOW, 'forward_log.txt')
KINDS = {  # name: (api kind, cols attr, seed file in data/, dedupe key)
    'skater': ('skater', 'SKATER_COLS', 'skater_points_2026.pkl', ['playerId', 'gameId']),
    'goalie': ('goalie', 'GOALIE_COLS', 'goalie_saves_2026.pkl', ['playerId', 'gameId']),
    'team':   ('team', 'TEAM_COLS', 'team_games_2026.pkl', ['gameId', 'teamId']),
}
LEDGER_COLS = ['model', 'period', 'game_date', 'date', 'event', 'game', 'espn_id', 'playerId', 'player', 'line',
               'pick', 'pick_price', 'pick_edge', 'p_over', 'mu', 'pick_result', 'first_scored_utc', 'updated_utc',
               'start_utc', 'written_before_start']
# start_utc / written_before_start (added Nov 29, 2026, Tester2, audit item 2): every pick carries the game's start
# time and whether first_scored_utc (the moment the pick was first written) came before it. Picks written after the
# start stay in the ledger but are labeled, so the forward record can be reported pregame-only.


def refresh_forward(today):
    """2026 rows through `today`, cached in data/forward/. Re-pulls from (last cached date - 3 days)."""
    import fetch_extra_stats as fx
    os.makedirs(FWD, exist_ok=True)
    out = {}
    for name, (kind, cols, seed, key) in KINDS.items():
        fp = os.path.join(FWD, f'{name}_2026.pkl')
        cur = pd.read_pickle(fp) if os.path.exists(fp) else pd.read_pickle(os.path.join(DATA, seed))
        last = pd.to_datetime(cur.gameDate).max().date()
        start = last - dt.timedelta(days=3)
        if start <= today:
            new = fx.fetch_season(kind, 'summary', getattr(fx, cols), 2026, start.isoformat(), today.isoformat(), name)
            if len(new):
                cur = cur[pd.to_datetime(cur.gameDate).dt.date < start]
                cur = pd.concat([cur, new], ignore_index=True).drop_duplicates(key, keep='last')
        cur['season'] = 2026
        cur.to_pickle(fp)
        out[name] = cur
    # combined files for the feature builders: frozen 2021-2025 training files + fresh 2026
    def hist(prefix):
        return [pd.read_pickle(os.path.join(DATA, f'{prefix}_{s}.pkl')) for s in range(2021, 2026)]
    pd.concat(hist('skater_points') + [out['skater']], ignore_index=True).to_pickle(os.path.join(FWD, 'skater_all.pkl'))
    pd.concat(hist('goalie_saves') + [out['goalie']], ignore_index=True).to_pickle(os.path.join(FWD, 'goalie_all.pkl'))
    t26 = out['team'].copy()
    if 'teamAbbrev' not in t26.columns:
        t26['teamAbbrev'] = None
    t26 = fx.fill_team_abbrev(t26)
    n = t26.groupby('gameId').size()
    t26 = t26[t26.gameId.isin(n[n == 2].index) & t26.teamAbbrev.notna()]   # only complete games feed opp features
    team = pd.concat(hist('team_games') + [t26], ignore_index=True)
    team = fx.fill_team_abbrev(team)
    team.to_pickle(os.path.join(FWD, 'team_all.pkl'))
    return pd.to_datetime(out['goalie'].gameDate).max().date()


def model_check(tag):
    """The forward grader must use the exact model file the backtest in backtest_results.json came from."""
    import hashlib
    want = json.load(open(os.path.join(HERE, 'backtest_results.json'))).get(tag, {}).get('model_md5')
    have = hashlib.md5(open(os.path.join(MOD, f'{tag}.txt'), 'rb').read()).hexdigest()
    return want is not None and want == have, have


def pp_hold(df):
    """Rows whose PP-TOI features include a prior game with no PP TOI (SOG season file behind). Held, not picked."""
    if not df.pp_missing.any():
        return pd.Series(False, index=df.index)
    first_missing = df[df.pp_missing].groupby('playerId').date.min()
    fm = df.playerId.map(first_missing)
    return fm.notna() & (fm < df.date)


def frozen_predict(tag, df):
    import lightgbm as lgb
    meta = json.load(open(os.path.join(MOD, f'{tag}.json')))
    m = lgb.Booster(model_file=os.path.join(MOD, f'{tag}.txt'))
    return np.clip(m.predict(df[meta['features']]), 1e-6, None), float(meta['k'])


def score_forward():
    import train_and_backtest as tb
    preds = {}
    pts = tb.load_points(os.path.join(FWD, 'skater_all.pkl'))
    held = {}
    ok, md5 = model_check('points')
    if not ok:
        held['points'] = f'model file {md5[:8]} is not the one in backtest_results.json; all points picks held'
    else:
        pts['held'] = pp_hold(pts)
        pts = pts[(pts.season == 2026) & (pts.n_prior >= 5)].copy()
        h = pts[pts.held & (pts.date >= pd.Timestamp(FORWARD_START))]
        if len(h):
            held['points'] = f'{len(h)} player-games held (PP TOI missing for an earlier game)'
        pts = pts[~pts.held].copy()
        pts['mu'], pts['k'] = frozen_predict('points', pts)
        preds['points'] = ('points', pts)
    ok, md5 = model_check('saves')
    if not ok:
        held['saves'] = f'model file {md5[:8]} is not the one in backtest_results.json; saves picks held'
    if 'saves' not in held:
        sv = tb.load_saves(os.path.join(FWD, 'goalie_all.pkl'), os.path.join(FWD, 'team_all.pkl'))
        sv = sv[(sv.season == 2026) & (sv.n_prior >= 5)].copy()
        sv['mu'], sv['k'] = frozen_predict('saves', sv)
        hist = sv[(sv.starter == 1) | (sv.toi_min >= 30)]          # same population the bias was measured on
        bc = sv.copy()
        bc['mu'] = bc.mu + tb.prior_bias(bc, hist)
        preds['saves'] = ('saves', sv.rename(columns={'saves': 'points'}))
        preds['saves_bc'] = ('saves', bc.rename(columns={'saves': 'points'}))
    rows = []
    for model, (market, pr) in preds.items():
        graded = tb.load_graded_ou(market, start=FORWARD_START, end='2100-01-01')
        if graded.empty:
            continue
        pair = tb.attach_prices_and_pick(pr, graded)
        if pair is None or not len(pair) or 'pick' not in pair.columns:
            continue
        t = pair[pair.pick.notna()].copy()
        if not len(t):
            continue
        gcols = ['event', 'espn_id', 'line', 'game_date'] + ([] if 'start_utc' in t.columns else ['start_utc'])
        g = graded.drop_duplicates(['event', 'espn_id', 'line'])[gcols]
        t = t.merge(g, on=['event', 'espn_id', 'line'], how='left')
        t['mu'] = np.nan
        t['model'] = model
        t['period'] = 'forward'
        rows.append(t)
    return (pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()), held


def _before_start(written, start):
    if start is None:
        return pd.Series(np.nan, index=written.index, dtype=object)
    w = pd.to_datetime(written, utc=True, errors='coerce'); st = pd.to_datetime(start, utc=True, errors='coerce')
    return (w < st).where(st.notna() & w.notna())


def update_ledger(new):
    now = pd.Timestamp.now(tz='UTC').isoformat(timespec='seconds')
    old = pd.read_csv(LEDGER, dtype={'event': str, 'espn_id': str}) if os.path.exists(LEDGER) else pd.DataFrame(columns=LEDGER_COLS)
    if new is None or not len(new):
        return old, 0
    new = new.copy()
    new['event'] = new.event.astype(str); new['espn_id'] = new.espn_id.astype(str)
    new['first_scored_utc'] = now; new['updated_utc'] = now
    new['written_before_start'] = _before_start(new['first_scored_utc'], new.get('start_utc'))
    new['period'] = np.where(new['written_before_start'].astype(str) == 'True', 'forward', 'post_puck_drop_non_forward')
    for c in LEDGER_COLS:
        if c not in new.columns:
            new[c] = np.nan
    new = new[LEDGER_COLS]
    key = ['model', 'event', 'espn_id', 'line']
    for c in LEDGER_COLS:
        if c not in old.columns:
            old[c] = np.nan
    if len(old):
        old = old.set_index(key)
        upd = new.set_index(key)
        both = old.index.intersection(upd.index)
        pend = [k for k in both if str(old.at[k, 'pick_result']) in ('PENDING', 'nan', 'None')
                and str(upd.at[k, 'pick_result']) not in ('PENDING', 'nan', 'None')]
        for k in pend:   # pick/price/edge stay as first written; only the result fills in
            old.at[k, 'pick_result'] = upd.at[k, 'pick_result']; old.at[k, 'updated_utc'] = now
        added = upd.loc[upd.index.difference(old.index)]
        out = pd.concat([old, added]).reset_index()
        n_new = len(added)
    else:
        out, n_new = new, len(new)
    out = out[LEDGER_COLS].sort_values(['model', 'game_date', 'event', 'player', 'line'])
    out.to_csv(LEDGER, index=False)
    return out, n_new


def _fmt(s):
    if not s or not s.get('n'):
        return f"{s.get('label','')} n=0"
    return (f"{s['label']}: {s['wins']}-{s['losses']}-{s['pushes']} "
            f"({s['hit_rate']:.1%}) {s['units']:+.2f}u ROI {s['roi']:.1%} vs BE {s['avg_breakeven']:.1%} n={s['n']}")


def _summ(df, label):
    return summarize_bets(df.rename(columns={'pick_price': 'price_D', 'pick_result': 'result'}), label=label)


def run():
    os.makedirs(SHADOW, exist_ok=True)
    if not os.path.exists(os.path.join(MOD, 'points.txt')):
        print('shadow models: not trained yet'); return
    lines, cumulative, err, held = [], [], None, {}
    ledger, n_new, data_through = None, 0, None
    with open(LOG, 'a') as lf, contextlib.redirect_stdout(lf), contextlib.redirect_stderr(lf):
        print(f'\n==== {pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")} forward scoring')
        try:
            data_through = refresh_forward(dt.date.today())
            scored, held = score_forward()
            print('held:', held)
            ledger, n_new = update_ledger(scored)
        except Exception as e:
            import traceback; traceback.print_exc()
            err = f'{type(e).__name__}: {e}'
            ledger = pd.read_csv(LEDGER, dtype={'event': str, 'espn_id': str}) if os.path.exists(LEDGER) else None
    # Relabel any legacy post-puck-drop rows cleanly so only true pregame rows count as forward
    if ledger is not None and len(ledger):
        is_pregame = ledger['written_before_start'].astype(str) == 'True'
        need_relabel = (~is_pregame) & (ledger['period'] != 'post_puck_drop_non_forward')
        if need_relabel.any():
            ledger = ledger.copy()
            ledger.loc[need_relabel, 'period'] = 'post_puck_drop_non_forward'
            ledger.to_csv(LEDGER, index=False)
    # forward record (strictly pregame written_before_start == True; counts toward the bar)
    for model in ('points', 'saves', 'saves_bc'):
        all_m = ledger[ledger.model == model] if ledger is not None and len(ledger) else pd.DataFrame()
        f = all_m[all_m['written_before_start'].astype(str) == 'True'] if len(all_m) else pd.DataFrame()
        ppd = all_m[all_m['written_before_start'].astype(str) != 'True'] if len(all_m) else pd.DataFrame()
        if not len(f):
            note = f' ({len(ppd)} post-puck-drop non-forward excluded)' if len(ppd) else ''
            lines.append(f'{model} pregame forward (from {FORWARD_START}): no sides yet{note}')
            cumulative.append({'market': model, 'period': 'forward', 'label': f'{model} forward all', 'n': 0, 'in_band_n': 0})
        else:
            f = f.copy(); f['in_band'] = f.pick_price.map(in_band)
            pend = int((f.pick_result == 'PENDING').sum())
            a = _summ(f, f'{model} forward all'); b = _summ(f[f.in_band], f'{model} forward in-band')
            nb = int(b.get('n') or 0)
            lines.append(_fmt(b) + (f'; pending {pend}' if pend else '') +
                         f'; bar {nb}/{BAR} forward in-band' + ('' if nb < BAR else ' REACHED: review before promoting'))
            cumulative.append({'market': model, 'period': 'forward', **a, 'in_band_n': nb,
                               **{f'band_{k}': v for k, v in b.items()}})
        if len(ppd):
            ppd = ppd.copy(); ppd['in_band'] = ppd.pick_price.map(in_band)
            pa = _summ(ppd, f'{model} post-puck-drop (non-forward, not counted)')
            pb = _summ(ppd[ppd.in_band], f'{model} post-puck-drop in-band (non-forward, not counted)')
            cumulative.append({'market': model, 'period': 'post_puck_drop_non_forward', **pa,
                               'in_band_n': int(pb.get('n') or 0),
                               **{f'band_{k}': v for k, v in pb.items()}})
    # selection period (in-sample: seen before the models were chosen; never counted toward the bar)
    for model in ('points', 'saves', 'saves_bc'):
        p = os.path.join(SHADOW, f'{model}_oos_picks.csv')
        if not os.path.exists(p):
            continue
        d = pd.read_csv(p)
        d = d[d.pick.notna() & d.pick_result.isin(['win', 'loss', 'push'])]
        d = d[d.pick_price.map(in_band)]
        s = _summ(d, f'{model} selection-period in-band (in-sample, not counted)')
        lines.append(_fmt(s))
        cumulative.append({'market': model, 'period': 'selection', **s})
    lines.append(_puckline_note())  # 2026-11-29 Tester1: was a hard-coded "no graded prices" line
    if cumulative:
        pd.DataFrame(cumulative).to_csv(os.path.join(SHADOW, 'summary.csv'), index=False)
    head = (f'shadow models (forward from {FORWARD_START}; stats through {data_through}; +{n_new} new sides'
            + ''.join(f'; HELD {k}: {v}' for k, v in held.items())
            + (f'; ERROR {err}, see shadow/forward_log.txt' if err else '') + '): ')
    msg = head + ' | '.join(lines)
    print(msg)
    open(os.path.join(SHADOW, 'last_run.txt'), 'w').write(msg + '\n')


def _puckline_note():
    """Report what extra_markets/graded/nhl_puckline.csv actually holds (market rows, not model picks)."""
    p = os.path.join(ROOT, 'extra_markets', 'graded', 'nhl_puckline.csv')
    if not os.path.exists(p):
        return 'puckline: no graded puckline file'
    try:
        d = pd.read_csv(p)
    except Exception as x:
        return f'puckline: graded file unreadable ({x})'
    g = d[d.get('result', pd.Series(dtype=str)).isin(['win', 'loss', 'push'])] if 'result' in d else d.iloc[0:0]
    n_d = int(g['price_D'].notna().sum()) if 'price_D' in g else 0
    n_c = int(g['price_close'].notna().sum()) if 'price_close' in g else 0
    return (f'puckline: {len(g)} graded market rows ({n_d} with D price, {n_c} with close price); '
            f'shadow puckline model is still scored on outcome only, not as priced picks')


if __name__ == '__main__':
    run()

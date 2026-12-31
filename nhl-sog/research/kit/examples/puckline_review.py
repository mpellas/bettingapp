"""Kit study (Dec 31, 2026): does the frozen puck line paper model beat DraftKings' puck line prices?

PRE-DECLARED (written before running):
  Sample: every 2026-27 regular-season game Oct 1-Dec 30 with ESPN's DraftKings puck line open and close prices
          (research/kit/.cache/espn_odds/, fetched from ESPN's public odds feed) and model features for both teams
          (5+ prior games). Out of sample: the model was trained on 2021-22..2025-26 only and is frozen.
  Model: models_extra/puckline (pl_lib), features from strictly prior games, P(side covers +-1.5).
  Outcome: final score incl. the shootout goal (same as the model's rules).
  Tests (4):
    T1  log loss of P(home side covers) vs DK no-vig at close (paired, game bootstrap)
    T2  beyond the close: logistic, offset logit(no-vig close), covariate (model - no-vig close) -> z
    T3  card rule at the OPEN price: the +1.5 underdog side, model edge >= 5 pts vs no-vig open, open price -150 or
        better -> edge vs no-vig close (hit - nv_close), CLV (nv_close - nv_open toward the side)
    T4  paper rule at the open price: best eligible side per game (either line), edge >= 5, price -150 or better
  Report only: the live forward record in models_extra/puckline/forward_picks.csv.
Run from nhl-sog/:  python3 -m research.kit.examples.puckline_review [--log]
"""
import glob, json, os, sys
import numpy as np, pandas as pd
from research.kit import stats, ledger
from research.kit.paths import cache, nhl

sys.path.insert(0, nhl('models_extra', 'puckline'))
import pl_lib as L  # noqa: E402


def price(o, when):
    try:
        x = o[when]; ln = float(x['pointSpread']['american']); pr = x['spread']['american']
        return ln, float(str(pr).replace('+', ''))
    except Exception:
        return None, None


def load_odds():
    evs = json.load(open(os.path.join(cache('espn_odds'), '_events.json')))
    rows = []
    for e, info in evs.items():
        f = os.path.join(cache('espn_odds'), f'{e}.json')
        if not os.path.exists(f):
            continue
        items = [i for i in json.load(open(f)).get('items', []) if 'DraftKings' in str(i.get('provider', {}).get('name'))]
        if not items:
            continue
        it = items[0]; h, a = it.get('homeTeamOdds', {}), it.get('awayTeamOdds', {})
        r = dict(info)
        for when in ('open', 'close'):
            hl, hp = price(h, when); al, ap = price(a, when)
            r.update({f'h_line_{when}': hl, f'h_price_{when}': hp, f'a_line_{when}': al, f'a_price_{when}': ap})
        r['home_ml_fav'] = bool(h.get('favorite'))
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    O = load_odds()
    feats, mh, ma = L.load_models()
    g, nm, through = L.game_features()
    g = L.predict(g, feats, mh, ma)
    g['key'] = g.date.dt.strftime('%Y-%m-%d') + '|' + g.home_name.map(L.norm)
    gi = g.drop_duplicates('key').set_index('key')
    O['key'] = O.start_utc.map(L.eastern_date) + '|' + O.home.map(L.norm)
    O = O[O.key.isin(gi.index)].copy()
    M = gi.loc[O.key]
    O = O.assign(**{c: M[c].values for c in ['p_home_m15', 'p_home_p15', 'p_away_m15', 'p_away_p15', 'h_n_prior', 'a_n_prior']})
    n_all = len(O)
    O = O[(O.h_n_prior >= 5) & (O.a_n_prior >= 5)]
    ok = lambda w: O[f'h_line_{w}'].abs().eq(1.5) & (O[f'h_line_{w}'] == -O[f'a_line_{w}']) & O[f'h_price_{w}'].notna() & O[f'a_price_{w}'].notna()
    O = O[ok('open') & ok('close')].copy()
    O['margin'] = O.home_score - O.away_score
    for w in ('open', 'close'):
        ih = O[f'h_price_{w}'].map(L.am2p); ia = O[f'a_price_{w}'].map(L.am2p)
        O[f'nv_h_{w}'] = ih / (ih + ia)
    # use the close line for T1/T2 (lines rarely differ open vs close; drop games where they do)
    O = O[O.h_line_open == O.h_line_close].copy()
    hm = O.h_line_close == -1.5
    O['p_h'] = np.where(hm, O.p_home_m15, O.p_home_p15)
    O['y_h'] = np.where(hm, O.margin >= 2, O.margin >= -1).astype(int)
    print(f'Games with model + DK open/close puck line: {len(O)} (of {n_all} matched; data through {through}); '
          f'{O.start_utc.min()[:10]} to {O.start_utc.max()[:10]}\n')
    g_ids = O.event.values

    # T1 log loss vs close and open
    for w in ('close', 'open'):
        d = stats.boot_diff(stats.logloss(O.p_h, O.y_h), stats.logloss(O[f'nv_h_{w}'], O.y_h), g_ids)
        print(f'T1 log loss, model minus DK no-vig {w}: {d["mean"]:+.4f} ({d["lo"]:+.4f} to {d["hi"]:+.4f}), z {d["z"]:+.1f}')
        if w == 'close' and '--log' in sys.argv:
            ledger.log('puckline_2026-12-31', 'T1 logloss vs close', len(O), d['mean'], d['z'])
    # T2 beyond the close
    X = O.assign(actual=O.y_h, mu=1.0, nv_over=O.nv_h_close, line=0.5, gameId=O.event, x=O.p_h - O.nv_h_close)
    r = stats.beyond_market(X, 'x', standardize=False)
    print(f'T2 beyond the close: coef {r["coef"]:+.2f} per unit of (model - no-vig), z {r["z"]:+.1f} '
          f'(1 = the model\'s gap is fully real, 0 = no information beyond the close)')
    if '--log' in sys.argv:
        ledger.log('puckline_2026-12-31', 'T2 beyond close', r['n'], r['coef'], r['z'])

    # side-level frame at the open price
    S = []
    for _, x in O.iterrows():
        for side in ('home', 'away'):
            line = x.h_line_open if side == 'home' else x.a_line_open
            pr = x.h_price_open if side == 'home' else x.a_price_open
            p = (x.p_home_m15 if line == -1.5 else x.p_home_p15) if side == 'home' else (x.p_away_m15 if line == -1.5 else x.p_away_p15)
            nv_o = x.nv_h_open if side == 'home' else 1 - x.nv_h_open
            nv_c = x.nv_h_close if side == 'home' else 1 - x.nv_h_close
            m = x.margin if side == 'home' else -x.margin
            hit = int(m >= 2) if line == -1.5 else int(m >= -1)
            ml_fav = x.home_ml_fav if side == 'home' else not x.home_ml_fav
            S.append(dict(event=x.event, side=side, line=line, price=pr, model_p=p, nv_open=nv_o, nv_close=nv_c,
                          edge_model=p - nv_o, hit=hit, ml_fav=ml_fav, units=L.units(pr, 'win' if hit else 'loss')))
    S = pd.DataFrame(S)
    S['edge_close'] = S.hit - S.nv_close; S['edge_open'] = S.hit - S.nv_open; S['clv'] = S.nv_close - S.nv_open
    elig = (S.edge_model >= 0.05) & (S.price >= -150)

    def rep(name, X, test):
        e, c, eo = stats.boot(X.edge_close, X.event), stats.boot(X.clv, X.event), stats.boot(X.edge_open, X.event)
        w = int(X.hit.sum())
        print(f'{name}: n {len(X)}, {w}-{len(X) - w}, {X.units.sum():+.1f}u at open prices | edge vs close '
              f'{e["mean"]*100:+.1f} ({e["lo"]*100:+.1f} to {e["hi"]*100:+.1f}), z {e["z"]:+.1f} | vs open {eo["mean"]*100:+.1f} | '
              f'CLV {c["mean"]*100:+.2f} pts (z {c["z"]:+.1f}) | model edge avg {X.edge_model.mean()*100:+.1f}')
        if '--log' in sys.argv:
            ledger.log('puckline_2026-12-31', test, len(X), e['mean'], e['z'])
    print()
    rep('T3 card rule (underdog +1.5, edge 5+)', S[elig & (S.line == 1.5) & ~S.ml_fav], 'T3 card rule edge vs close')
    best = S[elig].sort_values('edge_model', ascending=False).drop_duplicates('event')
    rep('T4 paper rule (best side, edge 5+)  ', best, 'T4 paper rule edge vs close')
    print('\nBy model edge band (all +1.5 underdog sides, report only):')
    U = S[(S.line == 1.5) & ~S.ml_fav]
    for lo, hi in ((-1, 0), (0, 0.05), (0.05, 0.10), (0.10, 1)):
        X = U[(U.edge_model >= lo) & (U.edge_model < hi)]
        if len(X):
            print(f'  model edge {lo*100:+.0f} to {hi*100:+.0f} pts: n {len(X)}, hit {X.hit.mean()*100:.1f}% vs close no-vig '
                  f'{X.nv_close.mean()*100:.1f}% -> edge {X.edge_close.mean()*100:+.1f}')
    F = pd.read_csv(nhl('models_extra', 'puckline', 'forward_picks.csv'))
    F = F[F.result.isin(['win', 'loss'])]
    print(f'\nLive forward picks (report only): {int((F.result == "win").sum())}-{int((F.result == "loss").sum())}, '
          f'{F.units.sum():+.1f}u, hit {np.mean(F.result == "win")*100:.1f}% vs no-vig at pick {F.nv_p.mean()*100:.1f}%')


if __name__ == '__main__':
    main()

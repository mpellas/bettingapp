"""Fit the points/assists paper test's constants once (2026-12-18, before its forward window). Writes points_test/config.json.
Player model (PL): Poisson regression with offset log(rate60 * exp_toi/60) on every 2026-27 skater-game 2026-10-15..2026-12-17 with
  >= 3 earlier 2026-27 games: lam = base * exp(c + d_gf z_gf + d_xga z_xga), separately for assists and points. Priors = 2025-26 league
  rates by position and ice-time tier. K_hours = 4 was chosen on 2026-12-18 by Poisson log-likelihood on these same fit rows (outcomes only,
  never the market) among 2, 4, 6, 10 with the position-only prior; the 0.5 weight on 2025-26 is fixed, not tuned.
Market + defense (MD): logistic regression with offset logit(DK no-vig) on the graded Total Points / Total Assists O/U lines with both
  sides priced in the D snapshot, slates 20261116..20261217: logit p = logit(nv) + b * z_xga, one b per market.
z means/sds are frozen from the distinct (team, date) values in the fit rows."""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_pt import ROOT, CFG, NAME2AB, SEASON, PRIOR_SEASON, TIERS, toi_tier, load_box, load_mp, Inputs, zf, lam, p_over_pois, p_md, blend, am2p
K_HOURS = 4.0
os.chdir(ROOT)
P = load_box(); MPD = load_mp()
Q = P[P.season == PRIOR_SEASON].copy(); Q['avg'] = Q.groupby('playerId').toi.transform('mean') / 60
Q['tier'] = [toi_tier(p, m) for p, m in zip(Q.pos, Q.avg)]; pr = Q.groupby(['pos', 'tier']).agg(a=('assists', 'sum'), g=('goals', 'sum'), t=('toi', 'sum'))
cfg = dict(K_hours=K_HOURS, w_prior_season=0.5, tiers=TIERS, prior_a60={}, prior_g60={})
for (pos, tier), r in pr.iterrows():
    cfg['prior_a60'].setdefault(pos, {})[tier] = float(r.a / (r.t / 3600)); cfg['prior_g60'].setdefault(pos, {})[tier] = float(r.g / (r.t / 3600))
I = Inputs(P, MPD, cfg)
F = P[(P.season == SEASON) & (P.gameDate >= '2026-10-15') & (P.gameDate <= '2026-12-17')].copy()
R = [I.rates(p, d) for p, d in zip(F.playerId, F.gameDate)]
F['a60'] = [r['a60'] if r else np.nan for r in R]; F['g60'] = [r['g60'] if r else np.nan for r in R]; F['exp_toi'] = [r['exp_toi'] if r else np.nan for r in R]
F = F[F.exp_toi.notna()].copy()
F['gf'] = [I.gf(t, d) for t, d in zip(F.team, F.gameDate)]; F['xga'] = [I.xga(o, d) for o, d in zip(F.opp, F.gameDate)]
td = F.drop_duplicates(['team', 'gameDate']); od = F.drop_duplicates(['opp', 'gameDate'])
cfg.update(gf_mean=float(td.gf.mean()), gf_sd=float(td.gf.std()), xga_mean=float(od.xga.mean()), xga_sd=float(od.xga.std()))
F['z_gf'] = zf(F.gf, cfg['gf_mean'], cfg['gf_sd']); F['z_xga'] = zf(F.xga, cfg['xga_mean'], cfg['xga_sd'])
def poisson_fit(y, off, X):
    b = np.zeros(X.shape[1])
    for _ in range(50):
        mu = np.exp(off + X @ b); g = X.T @ (y - mu); Hm = X.T @ (X * mu[:, None]); step = np.linalg.solve(Hm, g); b += step
        if np.abs(step).max() < 1e-10: break
    return b
X = np.c_[np.ones(len(F)), F.z_gf, F.z_xga]; cfg['pl'] = {}
for mk in ('assists', 'points'):
    base = (F.a60 + (F.g60 if mk == 'points' else 0)) * F.exp_toi / 60; y = (F.assists + (F.goals if mk == 'points' else 0)).values
    c, dg, dx = poisson_fit(y, np.log(base.values), X); cfg['pl'][mk] = dict(c=round(float(c), 4), d_gf=round(float(dg), 4), d_xga=round(float(dx), 4))
cfg['pl_fit_rows'] = int(len(F))
# ---- MD: graded O/U lines with D prices ----
emap = {}
for f in glob.glob('captures/2026*/extra/*_D_*.json'):
    try:
        for it in json.load(open(f)).get('items') or []:
            if it.get('nhl_id'): emap[str(it['espn_id'])] = int(it['nhl_id'])
    except Exception: pass
L = []
for mk in ('points', 'assists'):
    E = pd.read_csv(f'extra_markets/graded/nhl_{mk}.csv', dtype={'espn_id': str}); E = E[(E.bet_type == 'ou') & E.actual.notna() & E.price_D.notna()]
    E = E[(E.date.astype(str) >= '20261116') & (E.date.astype(str) <= '20261217')]
    k = ['date', 'event', 'espn_id', 'line']; o = E[E.side == 'over'].set_index(k); u = E[E.side == 'under'].set_index(k)
    J = o.join(u[['price_D']], rsuffix='_u', how='inner').reset_index(); J['market'] = mk; L.append(J)
L = pd.concat(L, ignore_index=True)
L['nv'] = [am2p(a) / (am2p(a) + am2p(b)) for a, b in zip(L.price_D, L.price_D_u)]; L['hit'] = (L.actual > L.line).astype(int)
L['nhl_id'] = L.espn_id.map(emap); L['gd'] = pd.to_datetime(L.start_utc).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
def opp_of(r):
    if pd.isna(r.nhl_id): return None
    rt = I.rates(int(r.nhl_id), r.gd)
    if not rt: return None
    a, h = r.game.split(' at '); A, Hh = NAME2AB.get(a), NAME2AB.get(h)
    return Hh if rt['team'] == A else A if rt['team'] == Hh else None
L['opp'] = L.apply(opp_of, axis=1); L = L[L.opp.notna()].reset_index(drop=True)
L['z_xga'] = zf([I.xga(o, d) for o, d in zip(L.opp, L.gd)], cfg['xga_mean'], cfg['xga_sd'])
cfg['md'] = {}
for mk in ('points', 'assists'):
    S = L[L.market == mk]; off = np.log(np.clip(S.nv, 1e-4, 1 - 1e-4) / (1 - np.clip(S.nv, 1e-4, 1 - 1e-4))).values; z = S.z_xga.values; y = S.hit.values; b = 0.0
    for _ in range(50):
        p = 1 / (1 + np.exp(-(off + b * z))); b += np.sum((y - p) * z) / np.sum(p * (1 - p) * z * z)
    cfg['md'][mk] = round(float(b), 4)
cfg.update(md_fit_lines=int(len(L)), md_fit_games=int(L.event.nunique()), fit_window_pl='2026-10-15..2026-12-17', fit_window_md='20261116..20261217',
           fit_note='fit_pt.py run 2026-12-18 before the forward window; constants frozen by PREREG.md')
json.dump(cfg, open(CFG, 'w'), indent=1); print(json.dumps(cfg, indent=1))
# ---- in-sample look (report only) ----
rt = [I.rates(int(p), d) for p, d in zip(L.nhl_id, L.gd)]
L['a60'] = [r['a60'] for r in rt]; L['g60'] = [r['g60'] for r in rt]; L['exp_toi'] = [r['exp_toi'] for r in rt]
L['team'] = [r['team'] for r in rt]; L['z_gf'] = zf([I.gf(t, d) for t, d in zip(L.team, L.gd)], cfg['gf_mean'], cfg['gf_sd'])
L = L[L.exp_toi.notna()]
L['p_pl'] = [float(p_over_pois(lam(m, a, g, t, zg, zx, cfg), ln)) for m, a, g, t, zg, zx, ln in zip(L.market, L.a60, L.g60, L.exp_toi, L.z_gf, L.z_xga, L.line)]
L['p_md'] = p_md(L.nv, L.z_xga, L.market, cfg); L['p_plb'] = blend(L.p_pl, L.nv)
ll = lambda p, y: -np.mean(y * np.log(np.clip(p, 1e-4, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-4, 1)))
for mk in ('points', 'assists'):
    S = L[L.market == mk]; print(mk, len(S), 'lines | log loss DK', round(ll(S.nv, S.hit), 5), 'MD', round(ll(S.p_md, S.hit), 5), 'PL', round(ll(S.p_pl, S.hit), 5), 'PLB', round(ll(S.p_plb, S.hit), 5),
          '| mean P(over) DK', round(S.nv.mean(), 3), 'PL', round(S.p_pl.mean(), 3), 'actual', round(S.hit.mean(), 3))

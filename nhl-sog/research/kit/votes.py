"""Rebuild the 7 per-side votes of evidence.py for every side of every scored pass, from what the pass saw.

Inputs (all pre-game):
  picks/<date>_D_<HHMM>_GATE.csv (or picks/<date>_D_GATE.csv for unstamped passes): D-snapshot values
      (nv_over, p_model_over, over_open/under_open, opp_slot_ratio, captured_utc), the DailyFaceoff lineup in that
      snapshot (ev_base / pp_base) and shop_veto;
  challenger/shadow/<date>_D_3386583f18[_HHMM].csv: the frozen challenger's p_chal_over;
  game logs strictly before the slate, for the shrunk-form probability and the TOI vote.
Checked Dec 29: the rebuilt count equals the logged agrees_n on 2,325 of 2,325 graded 5+ sides (selftest re-checks).
The DailyFaceoff injury / GTD flag is read from the shop_veto tokens (dfo_<status>, gtd) that shop_gate writes.
Votes: champ, chal, shrunk (+-0.5 pt bands vs no-vig), toi (fresh 5-game TOI vs season, +-1 min),
       opp (opponent slot ratio, +-3%), lineup (PP1 / bottom-six / shop veto), move (open-to-D no-vig move, +-0.5 pt).
"""
import glob, math, os, re
import numpy as np, pandas as pd
from scipy import stats
from .paths import CHAL, cache, nhl
from . import data

SIG = ['champ', 'chal', 'shrunk', 'toi', 'opp', 'lineup', 'move']


def _am2p(a):
    a = float(a); return -a / (-a + 100) if a < 0 else 100 / (a + 100)


def _nv_pair(o, u):
    try:
        po, pu = _am2p(o), _am2p(u); return po / (po + pu)
    except Exception:
        return np.nan


def _sgn(x, band):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return 0
    return 1 if x > band else (-1 if x < -band else 0)


class _Logs:
    def __init__(self):
        L = data.logs(cols=['playerId', 'gameId', 'gameDate', 'shots', 'timeOnIcePerGame', 'positionCode'])
        L['hrs'] = L.timeOnIcePerGame / 3600.0
        self.L = L
        self.byp = {pid: g.reset_index(drop=True) for pid, g in L.groupby('playerId', sort=False)}
        self._pos = {}

    def pos_rate(self, pos, date):
        k = (pos == 'D', date)
        if k not in self._pos:
            x = self.L[(self.L.gameDate < date) & (self.L.positionCode.eq('D') == (pos == 'D'))].tail(20000)
            self._pos[k] = x.shots.sum() / x.hrs.sum()
        return self._pos[k]

    def shrunk(self, nhl_id, date_pt, line):
        g = self.byp.get(int(nhl_id))
        if g is None:
            return {}
        g = g[g.gameDate < date_pt]
        if len(g) == 0:
            return {}
        l10, prior = g.tail(10), g.iloc[-40:-10]
        toi5 = g.tail(5).hrs.mean(); pos = g.positionCode.iloc[-1]
        rate0 = prior.shots.sum() / prior.hrs.sum() if len(prior) >= 5 and prior.hrs.sum() > 0 else self.pos_rate(pos, date_pt)
        m = 15 * g.tail(30).hrs.mean()
        a, b, t, L = rate0 * m + l10.shots.sum(), m + l10.hrs.sum(), toi5, float(line)
        p = b / (b + t)
        return dict(fresh_toi_r5=toi5 * 60, p_shrunk_over=1 - stats.nbinom.cdf(math.floor(L), a, p),
                    p_shrunk_under=stats.nbinom.cdf(math.ceil(L) - 1, a, p))

    def season_toi(self, nhl_id, date_iso):
        g = self.byp.get(int(nhl_id))
        if g is None:
            return np.nan
        g = g[g.gameDate < date_iso]
        start = f'{date_iso[:4]}-09-01' if int(date_iso[5:7]) >= 9 else f'{int(date_iso[:4]) - 1}-09-01'
        cur = g[g.gameDate >= start]
        return cur.timeOnIcePerGame.mean() / 60 if len(cur) >= 5 else np.nan


def _chal_map(date, hhmm):
    f1 = nhl('challenger', 'shadow', f'{date}_D_{CHAL}_{hhmm}.csv') if hhmm else None
    f2 = nhl('challenger', 'shadow', f'{date}_D_{CHAL}.csv')
    f = f1 if f1 and os.path.exists(f1) else (f2 if os.path.exists(f2) else None)
    if f is None:
        return {}
    c = pd.read_csv(f)
    return {(int(a), float(b)): p for a, b, p in zip(c.nhl_id, c.line, c.p_chal_over)}


def _lineup(r, o):
    ev = None if pd.isna(r.get('ev_base')) else str(r.get('ev_base'))
    pp = None if pd.isna(r.get('pp_base')) else str(r.get('pp_base'))
    veto = r.get('shop_veto')
    veto = veto.strip() if isinstance(veto, str) else ''
    # DailyFaceoff injury / game-time-decision flag, as shop_gate records it in shop_veto ("dfo_<status>", "gtd").
    # The pipeline (evidence.score_side) scores an injured/GTD player -1 on the over and 0 on the under, before PP1 or
    # line checks. Without this, an injured PP1 player's under was rebuilt as -1 (2027-01-01 self-check WARNs).
    inj = any(t == 'gtd' or t.startswith('dfo_') for t in veto.split(';'))
    if inj and (ev is not None or pp is not None):
        lv = -1 if o else 0
    elif ev is None and pp is None:
        lv = 0
    elif pp == 'pp1':
        lv = 1 if o else -1
    elif pp is None and (ev or '') in ('f3', 'f4'):
        lv = -1 if o else 1
    else:
        lv = 0
    if veto:
        lv = -1 if o else lv
    return lv


def _score(r, side, chal_p, s_toi, sh):
    o = side == 'over'
    nv = r['nv_over'] if o else 1 - r['nv_over']
    pm = r['p_model_over'] if o else 1 - r['p_model_over']
    s = {'champ': _sgn(pm - nv, 0.005)}
    s['chal'] = _sgn((chal_p if o else 1 - chal_p) - nv, 0.005) if chal_p is not None and not pd.isna(chal_p) else 0
    ps = sh.get(f'p_shrunk_{side}', np.nan)
    s['shrunk'] = _sgn(ps - nv, 0.005) if not pd.isna(ps) else 0
    t5 = sh.get('fresh_toi_r5', r.get('toi_r5'))
    if not pd.isna(s_toi) and t5 is not None and not pd.isna(t5):
        x = (t5 - s_toi) if o else (s_toi - t5)
        s['toi'] = 1 if x >= 1.0 else (-1 if x <= -1.0 else 0)
    else:
        s['toi'] = 0
    sr = r.get('opp_slot_ratio')
    s['opp'] = _sgn((sr - 1) if o else (1 - sr), 0.03) if sr is not None and not pd.isna(sr) else 0
    s['lineup'] = _lineup(r, o)
    nvo = _nv_pair(r.get('over_open'), r.get('under_open'))
    mv = (r['nv_over'] - nvo) * (1 if o else -1) if not pd.isna(nvo) else np.nan
    s['move'] = _sgn(mv, 0.005) if not pd.isna(mv) else 0
    return s, mv


def _passes(since):
    out = []
    for f in sorted(glob.glob(nhl('picks', '20[0-9][0-9]*_GATE.csv'))):
        b = os.path.basename(f)
        m = re.match(r'^(\d{8})_D_(\d{4})_GATE\.csv$', b) or re.match(r'^(\d{8})_D_GATE\.csv$', b)
        if m and m.group(1) >= since:
            out.append((m.group(1), m.group(2) if m.lastindex == 2 else '', f))
    return out


def by_pass(rebuild=False, since='20261017'):
    """One row per pass x player-line x side. Cached; passes already in the cache are not recomputed."""
    cf = cache('votes_by_pass.parquet')
    old = pd.read_parquet(cf) if (os.path.exists(cf) and not rebuild) else pd.DataFrame()
    done = set(old.gate_file) if len(old) else set()
    todo = [p for p in _passes(since) if os.path.basename(p[2]) not in done]
    if todo:
        LG = _Logs(); rows = []
        for date, hhmm, f in todo:
            G = pd.read_csv(f)
            if not {'nv_over', 'p_model_over', 'nhl_id', 'line'} <= set(G.columns):
                continue
            cm = _chal_map(date, hhmm); iso = f'{date[:4]}-{date[4:6]}-{date[6:]}'
            for _, r in G.iterrows():
                if pd.isna(r.nv_over) or pd.isna(r.p_model_over):
                    continue
                try:
                    dpt = pd.Timestamp(r.captured_utc).tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
                except Exception:
                    dpt = iso
                sh = LG.shrunk(r.nhl_id, dpt, r.line); st = LG.season_toi(r.nhl_id, iso)
                cp = cm.get((int(r.nhl_id), float(r.line)))
                for side in ('over', 'under'):
                    s, mv = _score(r, side, cp, st, sh)
                    rows.append(dict(date=date, hhmm=hhmm, gate_file=os.path.basename(f), nhl_id=int(r.nhl_id),
                                     gameId=r.get('gameId'), player=r.player, line=float(r.line), side=side.upper(),
                                     **{f'sig_{k}': v for k, v in s.items()}, move_pts=mv,
                                     agrees_rec=sum(v > 0 for v in s.values()),
                                     disagrees_rec=sum(v < 0 for v in s.values())))
        new = pd.DataFrame(rows)
        old = pd.concat([old, new], ignore_index=True) if len(old) else new
        old.to_parquet(cf, index=False)
    return old[old.date >= since].copy()

"""Shared helpers for the points/assists paper test (locked with PREREG.md via FROZEN.sha1).
Market + defense (MD):  logit P(over) = logit(DK no-vig P(over)) + b_market * z_xga
Player model (PL):      lam = rate60 * exp_toi/60 * exp(c + d_gf * z_gf + d_xga * z_xga);  P(over line) = 1 - Poisson cdf(floor(line), lam)
  rate60: shrunk assists (or goals + assists) per 60 from NHL boxscores, 2026-27 games weight 1, 2025-26 weight 0.5,
          prior = K_hours at the 2025-26 league rate for the player's position and ice-time tier (TIERS, from exp_toi).  exp_toi: mean TOI of the player's last 10 2026-27 games (>= 3).
  z_gf : player's team goals per game, last 20 2026-27 games before the date (>= 5), standardized with frozen mean/sd.
  z_xga: opponent's expected goals against per game (MoneyPuck, all situations), last 20 2026-27 games before the date (>= 5).
Missing z -> 0 (no adjustment). Blend (PLB): 0.25 * PL + 0.75 * DK no-vig."""
import os, sys, json, glob
import numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CFG = os.path.join(HERE, 'config.json'); PB = os.path.join(HERE, 'player_box.csv'); MP = os.path.join(HERE, 'data', 'mp_all_teams.csv')
SEASON = 2026; PRIOR_SEASON = 2025; W_PRIOR = 0.5
NAME2AB = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR',
           'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET',
           'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL',
           'Montréal Canadiens': 'MTL', 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR',
           'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA',
           'St. Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN',
           'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
MKT = {'Total Points': ('points', 'Points Milestones'), 'Total Assists': ('assists', 'Assists Milestones')}

def am2p(a):
    a = float(a); return -a / (-a + 100) if a < 0 else 100 / (a + 100)

def ou_lines(snap):
    """Two-sided Total Points / Total Assists lines from one extra snapshot. Over/under side: confirmed by the matching milestone
    price when one exists, else first-listed = over (same rule as extra_markets/grade_extra_nhl.py, side_method order_fallback)."""
    out = []; by = {}
    for p in snap.get('items') or []: by.setdefault(p['espn_id'], []).append(p)
    for aid, ps in by.items():
        for tot, (mk, ms) in MKT.items():
            T = [p for p in ps if p['type'] == tot and p.get('line') is not None]; M = {p['target']: p['american'] for p in ps if p['type'] == ms}
            for line in sorted({float(p['line']) for p in T}):
                pair = [p for p in T if float(p['line']) == line]
                if len(pair) != 2: continue
                m = M.get(line + 0.5)
                if m is not None and (pair[0]['american'] == m) != (pair[1]['american'] == m):
                    ov, un = (pair[0], pair[1]) if pair[0]['american'] == m else (pair[1], pair[0]); how = 'milestone'
                else:
                    ov, un = pair; how = 'order_fallback'
                po, pu = am2p(ov['american']), am2p(un['american'])
                out.append(dict(espn_id=str(aid), nhl_id=ov.get('nhl_id'), player=ov.get('player'), market=mk, line=line, over=ov['american'],
                                under=un['american'], nv_over=po / (po + pu), side_method=how))
    return out

def load_box():
    P = pd.read_csv(PB); P['gameDate'] = P.gameDate.astype(str).str[:10]; return P

def load_mp():
    if not os.path.exists(MP): return None
    m = pd.read_csv(MP, usecols=['team', 'season', 'gameDate', 'situation', 'playoffGame', 'xGoalsAgainst'], low_memory=False)
    m = m[(m.season == SEASON) & (m.situation == 'all') & (m.playoffGame == 0)].copy()
    m['team'] = m.team.replace({'L.A': 'LAK', 'N.J': 'NJD', 'S.J': 'SJS', 'T.B': 'TBL'})
    m['gameDate'] = pd.to_datetime(m.gameDate.astype(str)).dt.strftime('%Y-%m-%d'); return m[['team', 'gameDate', 'xGoalsAgainst']]

class Inputs:
    """Point-in-time inputs as of a date (games strictly before it)."""
    def __init__(self, P, MPD, cfg):
        self.P, self.M, self.cfg = P, MPD, cfg
        tg = P[P.season == SEASON].groupby(['gameId', 'gameDate', 'team']).goals.sum().reset_index().sort_values('gameDate')
        self.byp = {k: v.sort_values('gameDate') for k, v in P.groupby('playerId')}; self.TG = {k: v for k, v in tg.groupby('team')}
        self.MT = {} if MPD is None else {k: v.sort_values('gameDate') for k, v in MPD.groupby('team')}
        self._c = {}
    def rates(self, pid, before):
        k = ('r', pid, before)
        if k not in self._c:
            x = self.byp.get(pid); x = x[x.gameDate < before] if x is not None else pd.DataFrame()
            if x.empty: self._c[k] = None
            else:
                w = np.where(x.season == SEASON, 1.0, np.where(x.season == PRIOR_SEASON, W_PRIOR, 0.0)); hrs = (x.toi * w).sum() / 3600
                pos = x.pos.iloc[-1]; K = self.cfg['K_hours']; cur = x[x.season == SEASON].tail(10)
                exp_toi = cur.toi.mean() / 60 if len(cur) >= 3 else np.nan
                tier = toi_tier(pos, exp_toi if exp_toi == exp_toi else x.toi.mean() / 60)
                ga, gg = self.cfg['prior_a60'][pos][tier], self.cfg['prior_g60'][pos][tier]
                self._c[k] = dict(pos=pos, team=x.team.iloc[-1], tier=tier, a60=((x.assists * w).sum() + K * ga) / (hrs + K), g60=((x.goals * w).sum() + K * gg) / (hrs + K),
                                  exp_toi=exp_toi, n_cur=int((x.season == SEASON).sum()))
        return self._c[k]
    def gf(self, team, before):
        k = ('gf', team, before)
        if k not in self._c:
            g = self.TG.get(team); g = g[g.gameDate < before].tail(20) if g is not None else []; self._c[k] = g.goals.mean() if len(g) >= 5 else np.nan
        return self._c[k]
    def xga(self, team, before):
        k = ('xga', team, before)
        if k not in self._c:
            g = self.MT.get(team); g = g[g.gameDate < before].tail(20) if g is not None else []
            self._c[k] = g.xGoalsAgainst.mean() if len(g) >= 5 else np.nan
        return self._c[k]

TIERS = {'F': [12, 15, 18], 'D': [18, 21, 24]}   # minutes per game; prior rates are per (position, ice-time tier)
def toi_tier(pos, minutes):
    return str(int(np.searchsorted(TIERS[pos], minutes, side='right')))

def zf(v, mean, sd): return np.nan_to_num((np.asarray(v, float) - mean) / sd, nan=0.0)

def lam(market, a60, g60, exp_toi, z_gf, z_xga, cfg):
    c = cfg['pl'][market]; base = (np.asarray(a60, float) + (np.asarray(g60, float) if market == 'points' else 0.0)) * np.asarray(exp_toi, float) / 60
    return base * np.exp(c['c'] + c['d_gf'] * np.asarray(z_gf, float) + c['d_xga'] * np.asarray(z_xga, float))

def p_over_pois(lmb, line): return 1 - stats.poisson.cdf(np.floor(np.asarray(line, float)), np.asarray(lmb, float))

def p_md(nv, z_xga, market, cfg):
    nv = np.clip(np.asarray(nv, float), 1e-4, 1 - 1e-4); b = np.array([cfg['md'][m] for m in np.atleast_1d(market)])
    return 1 / (1 + np.exp(-(np.log(nv / (1 - nv)) + b * np.asarray(z_xga, float))))

def blend(p_model, nv, w=0.25): return w * np.asarray(p_model, float) + (1 - w) * np.asarray(nv, float)

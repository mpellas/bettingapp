"""Fit challenger v5 constants (run once, 2026-12-18, before the forward window). Writes challenger_v5/config.json.
Data: every champion (c3ab760178) line logged in picks/2026????_D.csv from 20261017 through 20261217, one row per
player-game (lowest line), actual shots from data/s2026.pkl.
a, b : OLS  actual_shots = a + b * mu_champ                                 (all player-games)
c    : Poisson MLE  actual_shots ~ mu_A * exp(c * (team_win_p - 0.5))        (player-games with a D moneyline, from 20261122)
team_win_p: no-vig DK moneyline at the D game-line snapshot; player's team from the DailyFaceoff lineup in the D snapshot."""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_v5 import ROOT, CFG, norm, d_snapshot, player_team_names, gameline_at, team_win_p
os.chdir(ROOT)
h = open('models/CURRENT').read().strip(); k = json.load(open(f'models/model_{h}.json'))['k']
P = []
for f in sorted(glob.glob('picks/2026????_D.csv')):
    d = os.path.basename(f)[:8]
    if not ('20261017' <= d <= '20261217'): continue
    x = pd.read_csv(f); x = x[x.model_hash == h]; x['slate'] = d; P.append(x)
P = pd.concat(P, ignore_index=True)
s = pd.read_pickle('data/s2026.pkl')[['playerId', 'gameId', 'shots']].rename(columns={'playerId': 'nhl_id'})
G = P.merge(s, on=['nhl_id', 'gameId']).sort_values('line').drop_duplicates(['nhl_id', 'gameId'])
X = np.c_[np.ones(len(G)), G.mu.values]; a, b = np.linalg.lstsq(X, G.shots.values, rcond=None)[0]
snaps = {}; gls = {}
def wp(ev, name, cap):
    if ev not in snaps: snaps[ev] = player_team_names(d_snapshot(ev))
    if ev not in gls: gls[ev] = gameline_at(ev)
    t = snaps[ev].get(norm(name)); gl = gls[ev]
    return team_win_p(gl, t) if (t and gl) else float('nan')
G['win_p'] = [wp(str(e), n, c) for e, n, c in zip(G.event, G.player, G.captured_utc)]
W = G[G.win_p.notna()].copy(); W['mu_a'] = a + b * W.mu; x = W.win_p.values - 0.5; y = W.shots.values; m0 = W.mu_a.values
c = 0.0
for _ in range(50):  # Newton steps for the 1-parameter Poisson MLE with offset
    lam = m0 * np.exp(c * x); g = np.sum((y - lam) * x); H = -np.sum(lam * x * x); c -= g / H
cfg = dict(a=round(float(a), 4), b=round(float(b), 4), c=round(float(c), 4), k=k, champion=h,
           fit_window='20261017-20261217', n_player_games=int(len(G)), n_with_moneyline=int(len(W)),
           fit_note='fit_v5.py run 2026-12-18 before the forward window; constants are frozen by PREREG.md')
json.dump(cfg, open(CFG, 'w'), indent=1); print(json.dumps(cfg, indent=1))

"""Fit challenger v6's one new constant (run once, 2026-12-18, before the forward window). Writes challenger_v6/config.json.
Same fit data as v5 (champion lines logged 20261017-20261217, one row per player-game, actual shots from data/s2026.pkl).
mu_B = challenger v5 variant B (v5's frozen a, b, c). Opponent blocks = mean blocked shots per game over the opponent's last 20
2026 games before the game date (NHL api-web boxscores, team_blocks_2026.csv; fewer than 5 games -> no adjustment).
d : Poisson MLE  shots ~ mu_B * exp(d * z),  z = (opp_blocks - blk_mean) / blk_sd  (mean, sd frozen from the fit rows).
blend_w = 0.25 is fixed from the 2026-12-18 review (25% model / 75% DK no-vig had the lowest log loss of 100/75/50/25)."""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common_v6 import ROOT, CFG, V5CFG, BLOCKS, NAME2AB, norm, d_snapshot, player_team_names, gameline_at, team_win_p, apply_v5
os.chdir(ROOT)
v5 = json.load(open(V5CFG)); h = v5['champion']
P = []
for f in sorted(glob.glob('picks/2026????_D.csv')):
    d = os.path.basename(f)[:8]
    if '20261017' <= d <= '20261217':
        x = pd.read_csv(f); P.append(x[x.model_hash == h].assign(slate=d))
P = pd.concat(P, ignore_index=True)
s = pd.read_pickle('data/s2026.pkl')[['playerId', 'gameId', 'shots', 'opponentTeamAbbrev', 'gameDate']].rename(columns={'playerId': 'nhl_id'})
G = P.merge(s, on=['nhl_id', 'gameId']).sort_values('line').drop_duplicates(['nhl_id', 'gameId'])
snaps, gls = {}, {}
def wp(ev, name):
    if ev not in snaps: snaps[ev] = player_team_names(d_snapshot(ev))
    if ev not in gls: gls[ev] = gameline_at(ev)
    t = snaps[ev].get(norm(name)); gl = gls[ev]
    return team_win_p(gl, t) if (t and gl) else float('nan')
G['win_p'] = [wp(str(e), n) for e, n in zip(G.event, G.player)]
_, G['mu_b'] = apply_v5(G.mu, G.win_p, v5)
B = pd.read_csv(BLOCKS); B['gameDate'] = B.gameDate.astype(str)
from common_v6 import blocks_r20
G['opp_blk'] = [blocks_r20(o, str(gd)[:10], B) for o, gd in zip(G.opponentTeamAbbrev, G.gameDate)]
F = G[G.opp_blk.notna()]
mean, sd = float(F.opp_blk.mean()), float(F.opp_blk.std())
z = ((F.opp_blk - mean) / sd).values; y = F.shots.values; off = np.log(F.mu_b.values); dcoef = 0.0
for _ in range(50):
    lam = np.exp(off + dcoef * z); dcoef -= np.sum((y - lam) * z) / (-np.sum(lam * z * z))
cfg = dict(a=v5['a'], b=v5['b'], c=v5['c'], k=v5['k'], champion=h, d=round(float(dcoef), 4), blk_mean=round(mean, 3), blk_sd=round(sd, 3),
           blend_w=0.25, fit_window='20261017-20261217', n_player_games=int(len(G)), n_with_blocks=int(len(F)),
           fit_note='fit_v6.py run 2026-12-18 before the forward window; constants frozen by PREREG.md')
json.dump(cfg, open(CFG, 'w'), indent=1); print(json.dumps(cfg, indent=1))

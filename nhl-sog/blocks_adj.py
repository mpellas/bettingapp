"""Live opponent shot-blocking adjustment to the champion's mean (user-approved 2026-12-18; constants in models/blocks_adj.json).

    mu = mu_raw * exp(d * z),   z = (opp_blocks_r20 - blk_mean) / blk_sd

opp_blocks_r20 = the opponent's mean blocked shots per game over its last 20 completed 2026 games strictly before the slate
date (data/team_blocks_2026.csv, refreshed each morning by fetch_blocks.py). Fewer than 5 games, an unknown team or a missing
file -> z = 0 (no change). Point-in-time: only games before the slate date are used."""
import json, os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'models', 'blocks_adj.json')))

def load_blocks():
    f = os.path.join(HERE, CFG['data'])
    if not os.path.exists(f):
        print(f"WARN blocks_adj: {CFG['data']} missing, no blocking adjustment"); return None
    B = pd.read_csv(f); B['gameDate'] = B.gameDate.astype(str).str[:10]; return B

def opp_blocks(teams, iso, B=None):
    """Mean blocks per game over each team's last window_games games before iso (YYYY-MM-DD); NaN if too few."""
    B = load_blocks() if B is None else B
    if B is None: return np.full(len(teams), np.nan)
    B = B[B.gameDate < iso].sort_values('gameDate')
    last = B.gameDate.max() if len(B) else None
    if last is not None and (pd.Timestamp(iso) - pd.Timestamp(last)).days > 3:
        print(f'WARN blocks_adj: blocks data ends {last}, run fetch_blocks.py')
    out = {}
    for t in set(teams):
        g = B[B.team == t].tail(CFG['window_games'])
        out[t] = g.blocks.mean() if len(g) >= CFG['min_games'] else np.nan
    return np.array([out[t] for t in teams], float)

def adjust(mu_raw, opp_blk):
    z = np.nan_to_num((np.asarray(opp_blk, float) - CFG['blk_mean']) / CFG['blk_sd'], nan=0.0)
    return np.asarray(mu_raw, float) * np.exp(CFG['d'] * z)

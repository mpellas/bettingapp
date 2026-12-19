"""Shared helpers for challenger v6 (v5-B + opponent shot blocking; plus a 25/75 blend with DK no-vig). Locked with PREREG.md (FROZEN.sha1).
Builds on challenger v5's frozen helpers and constants (challenger_v5/common_v5.py, challenger_v5/config.json), which v6 reads but never changes."""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'challenger_v5'))
from common_v5 import norm, am2p, p_over, d_snapshot, player_team_names, gameline_at, team_win_p, apply_v5
CFG = os.path.join(HERE, 'config.json'); BLOCKS = os.path.join(HERE, 'team_blocks_2026.csv')
V5CFG = os.path.join(ROOT, 'challenger_v5', 'config.json')
NAME2AB = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR',
           'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET',
           'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL',
           'Montréal Canadiens': 'MTL', 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR',
           'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA',
           'St. Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN',
           'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}

def blocks_r20(team_ab, before_date, B=None):
    """Mean blocked shots per game over the team's last 20 completed 2026 games strictly before before_date (YYYY-MM-DD); NaN if fewer than 5."""
    B = pd.read_csv(BLOCKS) if B is None else B
    g = B[(B.team == team_ab) & (B.gameDate.astype(str) < before_date)].sort_values('gameDate').tail(20)
    return g.blocks.mean() if len(g) >= 5 else float('nan')

def apply_v6(mu_b, opp_blk, cfg):
    z = np.nan_to_num((np.asarray(opp_blk, float) - cfg['blk_mean']) / cfg['blk_sd'], nan=0.0)
    return np.asarray(mu_b, float) * np.exp(cfg['d'] * z)

def blend(p_model, nv, cfg):
    return cfg['blend_w'] * np.asarray(p_model, float) + (1 - cfg['blend_w']) * np.asarray(nv, float)

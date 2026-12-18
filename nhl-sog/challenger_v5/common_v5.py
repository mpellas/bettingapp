"""Shared helpers for challenger v5 (shrink + team strength). Locked with PREREG.md; see FROZEN.sha1."""
import json, glob, re, unicodedata, os
import numpy as np, pandas as pd
from scipy import stats
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')

def norm(n):
    return re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', str(n)).encode('ascii', 'ignore').decode().lower()).strip()

def am2p(a):
    a = float(a); return -a / (-a + 100) if a < 0 else 100 / (a + 100)

def p_over(mu, line, k):
    mu = np.asarray(mu, float); line = np.asarray(line, float)
    return 1 - stats.nbinom.cdf(np.floor(line), k, k / (k + mu))

def d_snapshot(event):
    """The game's D snapshot (captures/<utcdate>/<event>_D.json), or None."""
    f = glob.glob(os.path.join(ROOT, 'captures', '2*', f'{event}_D.json'))
    return json.load(open(f[0])) if f else None

def player_team_names(snap):
    """DailyFaceoff lineup at D: normalized player name -> team full name."""
    out = {}
    for team, v in ((snap or {}).get('lineups') or {}).items():
        for p in v.get('players', []): out[norm(p['name'])] = team
    return out

def gameline_at(event, not_after_utc=None):
    """Latest D game-line snapshot for the event captured at or before not_after_utc (ISO), or None."""
    fs = sorted(glob.glob(os.path.join(ROOT, 'captures', '2*', 'gamelines', f'{event}_D_*.json')))
    best = None
    for f in fs:
        try: j = json.load(open(f))
        except Exception: continue
        if not_after_utc and pd.Timestamp(j['captured_utc']) > pd.Timestamp(not_after_utc): continue
        best = j
    return best

def team_win_p(gl, team_full_name):
    """No-vig moneyline win probability for the player's team from a D game-line snapshot, or NaN."""
    try:
        ml = gl['moneyline']; ph = am2p(ml['home']['american']); pa = am2p(ml['away']['american']); pw = ph / (ph + pa)
        if team_full_name == gl['home']: return pw
        if team_full_name == gl['away']: return 1 - pw
    except Exception: pass
    return float('nan')

def apply_v5(mu_champ, win_p, cfg):
    """Variant A: linear shrink of the champion mean. Variant B: A times exp(c * (win_p - 0.5)); B = A when win_p is missing."""
    mu_a = cfg['a'] + cfg['b'] * np.asarray(mu_champ, float)
    x = np.nan_to_num(np.asarray(win_p, float) - 0.5, nan=0.0)
    mu_b = mu_a * np.exp(cfg['c'] * x)
    return mu_a, mu_b

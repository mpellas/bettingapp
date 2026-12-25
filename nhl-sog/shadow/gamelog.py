"""Shadow game-log cache (does NOT touch data/s*.pkl, which feed the frozen model).
2026-12-25: Retired dead api.nhle.com/stats/rest/en/skater/summary endpoint (HTTP 400).
Rebuilds/syncs shadow/s2026_live.pkl directly from data/s2026.pkl (maintained by fetch.py
from api-web.nhle.com + official NHL TOI reports). Usage: python3 shadow/gamelog.py"""
import os, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'data', 's2026.pkl')
OUT = os.path.join(HERE, 's2026_live.pkl')
COLS = ['playerId', 'gameId', 'gameDate', 'shots', 'timeOnIcePerGame', 'positionCode', 'teamAbbrev', 'skaterFullName']


def main():
    if not os.path.exists(SRC):
        raise SystemExit(f'missing source {SRC}')
    df = pd.read_pickle(SRC)[COLS].drop_duplicates(['playerId', 'gameId']).reset_index(drop=True)
    if os.path.exists(OUT) and len(df) < 0.95 * len(pd.read_pickle(OUT)):
        raise SystemExit(f'refusing to overwrite {OUT}: {len(df)} rows (truncated source?)')
    df.to_pickle(OUT)
    print(f'{len(df)} rows, {df.gameDate.min()} .. {df.gameDate.max()} -> {OUT}')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""One-off (Dec 15, 2026, user approved 'Apply them'): re-settle majority-ledger rows voided as 'player not in box score' with the
new void rule (void only if the game is missing from the player's ESPN gamelog). Backup in /workspace/review_backups_20261215_voidfix/."""
import os, sys, re
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import grade_majority_nfl as G
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
led = os.path.join(HERE, 'graded_sides.csv')
d = pd.read_csv(led, dtype={'player_id': str, 'game_id': str, 'group': str})
names_espn = pd.read_parquet(os.path.join(ROOT, 'data', 'cache', 'raw', 'players.parquet')).set_index('gsis_id').espn_id.to_dict()
log = []
for i, r in d[d.result == 'V'].iterrows():
    ev = re.search(r'box score (\d+)', r.actual_source).group(1); eid = names_espn.get(r.player_id)
    pl = G.played_per_gamelog(eid, ev) if pd.notna(eid) else None
    old = (r.actual, r.result, r.units)
    if pl:
        act = 0.0
        res = 'P' if act == r.line else ('W' if ((act > r.line) if r.side == 'OVER' else (act < r.line)) else 'L')
        u = {'W': G.payout(r.dk_price), 'L': -1.0}.get(res, 0.0)
        d.loc[i, ['actual', 'result', 'units', 'actual_source']] = [act, res, round(u, 4), f'ESPN box score {ev} (played, no row in stat table: 0; ESPN gamelog; corrected Dec 15, 2026 from void)']
    log.append(dict(week=r.week, game=r.game, team=r.team, player=r.player, market=r.market, line=r.line, side=r.side, dk_price=r.dk_price, agrees_n=r.agrees_n,
                    espn_id=eid, event=ev, played_per_gamelog=pl, old_actual=old[0], old_result=old[1], old_units=old[2],
                    new_actual=d.loc[i, 'actual'], new_result=d.loc[i, 'result'], new_units=d.loc[i, 'units']))
pd.DataFrame(log).to_csv(os.path.join(HERE, 'graded_sides_corrections_20261215.csv'), index=False)
if '--apply' in sys.argv:
    d.reindex(columns=G.LCOLS).to_csv(led, index=False); print('ledger rewritten')
print(pd.DataFrame(log).to_string())


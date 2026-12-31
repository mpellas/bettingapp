# Saves pregame data-source amendment (2026-12-30 PT)

api.nhle.com/stats/rest began rejecting every seasonId / gameDate query (HTTP 400 "Unsupported request") around 2026-12-27.
fetch_extra_stats.fetch_season now falls back to api-web.nhle.com boxscores for goalie and team rows when the stats API returns nothing.
Validated: Tester1 compared 97 goalie rows (45 games, Dec 19-26); TOI and starts matched 97/97, saves and shots against 92/97, and the other 5 were +1 in the boxscore (likely later shot corrections).
yinzerduck approved keeping saves on this data on 2026-12-30 at 11:03 AM PT. Model, features and rules are unchanged.

## 2026-12-31 one-time team-row backfill (yinzerduck approved, room, "2) yes")

The cached team rows for 2026-12-17 through 2026-12-21 had wins, losses and otLosses all 0 (78 rows, 39 games), so those
games showed no winner or loser. Cause: rows pulled while the stats API was failing came back without results.
Fixed from api-web.nhle.com boxscores (gameOutcome lastPeriodType; same rules as the Dec 30 boxscore fallback in
fetch_extra_stats.py): wins / losses / otLosses / winsInRegulation / winsInShootout / regulationAndOtWins.
Checked first: on the neighbouring good days (Dec 16 and Dec 22, 30 rows) the boxscore results match the cached results 30/30.

Files changed (backups *.bak_20261231_q3 beside each):
- models_extra/data/forward/team_2026.pkl: 78 rows fixed (Dec 17: 16, Dec 18: 16, Dec 19: 18, Dec 20: 18, Dec 21: 10).
- models_extra/data/forward/team_all.pkl: the same 78 rows fixed.
Only those six result columns changed, and only on those rows. Goals, shots, team names and every other row are unchanged.
Not touched: data/team_games*.pkl, puckline_team_all.pkl (no such rows), goalie files, frozen model files, FREEZE_LOCK.json.
Paper models only. Row list: /workspace/q3_20261231/team_backfill_rows.csv.

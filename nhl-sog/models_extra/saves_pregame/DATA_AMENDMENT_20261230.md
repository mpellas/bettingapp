# Saves pregame data-source amendment (2026-12-30 PT)

api.nhle.com/stats/rest began rejecting every seasonId / gameDate query (HTTP 400 "Unsupported request") around 2026-12-27.
fetch_extra_stats.fetch_season now falls back to api-web.nhle.com boxscores for goalie and team rows when the stats API returns nothing.
Validated: Tester1 compared 97 goalie rows (45 games, Dec 19-26); TOI and starts matched 97/97, saves and shots against 92/97, and the other 5 were +1 in the boxscore (likely later shot corrections).
yinzerduck approved keeping saves on this data on 2026-12-30 at 11:03 AM PT. Model, features and rules are unchanged.

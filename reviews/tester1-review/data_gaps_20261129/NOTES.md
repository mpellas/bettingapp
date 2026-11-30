Tester1 data-gaps review, Nov 29 2026. Nothing from these repos was run; code read from GitHub raw.
- shiftcharts_2026020391.json: NHL.com shift chart for a Nov 25 graded game (723 shifts).
- pbp_/boxscore_: NHL api-web responses for the same game.
- our_s2026_columns.txt: our stats pull already has timeOnIcePerGame, ppTimeOnIce, shTimeOnIce, totalShotAttempts.
- repo_*.json: GitHub metadata (pushed_at). Hockey-Scraper last push 2024-06-26; aptmac 2022-05-28.
- hs_json_shifts.py: Hockey-Scraper calls the same api.nhle.com shiftcharts endpoint.
- jj_lineups.py / jj_goalies.py: DailyFaceoff line-combinations (same as our capture.py) and DailyFaceoff starting-goalies.
- aptmac_fetch_data.py: goaliepost.com + Yahoo feed + DFO line-changes.
- dfo_starting_goalies_20261130.html: page reachable (HTTP 200); I did not parse it.
Note: first save went to /workspace by mistake (cd failed, folder had not persisted); moved here.

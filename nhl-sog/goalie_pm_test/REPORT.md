# NHL combined starting-goalie strength and +/- : paper test (Dec 21, 2026)

Paper only. Everything new is in goalie_pm_test/. total_test/ was read only. No card, gate or routine scripts were touched. verify_freeze.py: ok (56 files).

## Data
- Graded SOG: total_test/lines.csv and sides.csv, 6,129 lines / 12,258 sides / 385 games, Oct 11 - Dec 20, 2026.
- Local NHL stat files (models_extra/data/forward/*_all.pkl) stop at Dec 16, 2026. So free NHL gamecenter boxscores for 1,899 regular-season games (2025-10-07 to 2026-12-21) were pulled read-only into goalie_pm_test/box/. They give skater +/-, goalie saves/SA/GA/TOI, the starter flag (exactly one starter per team-game) and team scores.
- Goalie GSAx: not available locally (points_test MoneyPuck file is team-level only). Goalie strength = prior SV% and GAA, shrunk (300 shots / 5 games of league average before the date).
- Pregame starter: goalies listed on DK saves props in captures/*/extra at or before the graded decision. Available for 195 of 385 graded games (mostly Nov 16 onward); both starters identified in 146. Listed goalie = actual starter 98.4% (home, n=182) / 98.1% (away, n=159). Main results use the actual boxscore starter (upper bound on starter knowledge).
- As-of rule: every feature uses only games with an earlier NHL game date (no same-day games). Checked: 0 leaks.

## Features
- Combined goalie strength: sum of both starters' prior SV% (higher = stronger duel) and sum of prior GAA; also last-10-start SV%. Individual: opposing starter SV% and own starter SV%.
- +/-: skater prior +/- per game (last 10, season to date); own and opponent team goal differential per game (season, last 10); combined team goals pace (both teams' GF+GA per game).

## Evaluation A (SOG props): see eval_a_buckets.csv, eval_a_contrasts.csv, eval_a_oos_*.csv
Walk-forward weekly, OOS Nov 1 - Dec 20 (4,392 lines, 274 games). Adding goalie and/or +/- features never improves log-loss vs the champion+DK free blend, and all variants are worse than the 25/75 audit blend.

## Evaluation B (game totals): see eval_b_buckets.csv, eval_b_contrasts.csv, eval_b_oos.csv
385 games 2026-27 vs DK open total (juice known); 1,309 games 2025-26 vs open total (no juice stored, ROI at assumed -110).
Weak combined starters -> more Overs, direction consistent but small; 2025-26 OOS log-loss improvement not significant; 2026-27 OOS models worse than DK no-vig.
STL @ FLA Dec 21: combined starter SV% 1.7638 = 1.7th percentile of 2026-27 games before that date; combined GAA 6.44 = 94th percentile; combined team pace 52.6th percentile.

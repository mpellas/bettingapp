# NHL game puckline paper rules (fixed 2026-12-04 PT, BEFORE any puckline pick was scored)

PAPER ONLY. Never a real bet. Off the SOG card. These rules are not changed after seeing results; a change is a new
version with a new date and a fresh record.

Model (frozen, see FROZEN.sha1): two Poisson LightGBM goal models (home GF, away GF), trained only on games from
seasons 2021-2025 (all before 2026-11-23), team-level rolling goal/shot features from strictly prior games.
P(side) comes from independent Poissons. Home -1.5 = P(home - away >= 2); away -1.5 = P(away - home >= 2);
home +1.5 = 1 - P(away -1.5); away +1.5 = 1 - P(home -1.5). Margin counts the shootout goal (official GF), same as
the DK/ESPN grading in extra_markets/graded/nhl_puckline.csv.

For each game, the 4 sides (home -1.5, home +1.5, away -1.5, away +1.5):
1. Need a captured DK price for the side AND for its paired opposite side (home -1.5 pairs with away +1.5, home +1.5
   with away -1.5) from the SAME capture snapshot. No pair -> skip the game, no price is invented.
2. De-vig with that pair: nv_P(side) = implied(side) / (implied(side) + implied(opposite)).
3. edge = model P(side) - nv_P(side).
4. Paper pick if edge >= 0.05 (5 points) AND the DK price is -150 or better (plus prices fine; -155 or worse is out).
5. At most one pick per game: the eligible side with the largest edge.
6. Units at the actual captured DK price, 1u risk: win = +100/-price (or +price/100), loss = -1.
7. Only a pregame snapshot is used (captured before puck drop).

REBUILT history (games from 2026-11-23, labeled REBUILT, written after the fact): price = the graded D-window DK
price in extra_markets/graded/nhl_puckline.csv (price_D, D_captured_utc, 150-210 min before the start); features
use only games before each game date; same frozen model.

FORWARD: score_today.py uses the latest captured DK puckline snapshot with captured_utc before puck drop, for games
not yet started; a game's first valid evaluation is final (never rewritten). Result and units fill in at the nightly
grade. The ~100-side review bar counts forward graded in-band picks only; rebuilt picks never count toward it.

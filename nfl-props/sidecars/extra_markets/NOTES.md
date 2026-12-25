# Extra NFL markets (data only, paper)

`grade_extra_nfl.py` grades extra DraftKings-via-ESPN player props (targets only, no prices) and, from 2026-11-22, the game point spread. Outputs go to `graded/nfl_<market>.csv` and `graded/nfl_summary.csv`. This work never changes the frozen yards track (`track.py`, the published prereg).

## `nfl_spread.csv` grades both sides — not a model result

`nfl_spread.csv` grades **both sides of every game** (home and away) against the same final margin.

Because both sides are always written:

- Cover and loss counts are always symmetric. They add up to the number of graded sides, and they can differ only when some rows are still pending or ungraded (not because one side was selected).
- The units total is just the juice on a two-sided book. A 96-96-2 style record with a negative unit total is the vigorish, not an edge.

This file is **raw ATS data, not a model result**. It does not tell us anything about a spread model. A real test needs a model that picks **one side** per game; we do not have one yet. Do not read the two-sided record or unit total as performance.

Player-prop CSVs (`nfl_receptions.csv`, `nfl_pass_att.csv`, kicker points, etc.) are separate: those are over/under at the line, with no prices and no units.

## 2026-11-22 parser fix (negative stats)

The boxscore parser split values on '-', so "-3" became blank. Kneel-down rushing yards were treated as 0,
which overstated pass+rush and rush+rec yards, and negative longest rush/reception rows were voided as DNP. The
parser now keeps the leading signed number. All weeks were regraded from fresh ESPN summaries (the old parsed
box_cache was moved aside). The fix changed 19 rows: 6 un-voided (longest_rec 4, longest_rush 2, all unders)
and 13 corrected actuals (pass_rush_yds 9, rush_rec_yds 4). None of the 13 flipped a result.

### Dec 15, 2026: void-rule correction (user approved Dec 15, 2026, "Apply them"; paper only)

- Rule: a side/row is VOID only when the game is missing from the player's ESPN athlete gamelog (did not play). A player who played but has no row in the stat table (kick returns only, defense, zero touches) grades normally with 0. Changed in sidecars/extra_markets/grade_extra_nfl.py (stat() now returns 0 for a played player with no row, including longest_rec/longest_rush; new played_in_gamelog() fallback for players absent from the box tables), sidecars/evidence/majority/grade_majority_nfl.py (played_per_gamelog), and props-finder/analysis/grade_shadow_modelled.py. Backups: /workspace/review_backups_20261215_voidfix/.
- Extra markets: VOID_dnp 309 -> 72 (237 rows settled at 0, all previously VOID_dnp; 181 were absent from the box tables but in the ESPN gamelog, 56 were in the box with no row for that stat; 219 settled under at D, 18 had no D line). No OK row changed; spread file identical. Travis Hunter (JAX), PIT @ JAX, longest_rec 9.5: VOID_dnp -> under at 0. Changed rows: sidecars/extra_markets/graded_corrections_20261215.csv.
- Majority ledger: Ridley (TEN) U14.5, Horton (SEA) O7.5, Darnold (SEA) rush O8.5 voids -> W, L, L; exactly 4 of 7 26-33, 3 void, -10.00u -> 27-35, 0 void, -11.10u; 5+ of 7 unchanged 11-16, -6.22u.
- Dobbins: data/track void "player's last team (DEN) is not in this game" is not a stale map file; pregame.py (frozen) takes the team from the player's last played game in nflverse player_stats, and Dobbins' last game before Dec 14 was for DEN. Not editable without editing frozen pregame.py, so the track was NOT changed (no track file rewritten; yards track pooled hit_main untouched). 14 such rows in weeks 5-14 are listed with ESPN actuals and raw over/under at D in reports/traded_player_voids_actuals_20261215.csv (Dobbins rush_yds 15.5, actual 47, raw OVER). Fix would need pregame.snapshot_rows to use the player's current team instead of the last played game's team.

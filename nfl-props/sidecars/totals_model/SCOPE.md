# Scope: NFL game totals (over/under) paper sidecar

- **Market:** the DraftKings full-game total points, read from the ESPN `_odds_` snapshots already saved by the capture loop. It uses `current.total`, `current.over` and `current.under`, falling back to the top-level `overUnder`, `overOdds` and `underOdds`, from provider id 100 ("DraftKings" or "Draft Kings"). No new feed, no Odds API, no Fliff.
- **History:** nflverse raw schedules (`data/cache/raw/schedules.parquet`): `total_line`, `over_odds`, `under_odds` and final scores. Both odds are complete from 2010 on.
- **2026 D coverage:** these are games with a priced DK total D, with the count in [kickoff−12h, kickoff−3h] in parentheses:

  | Week | Games with D (fresh) |
  |---|---|
  | 4 | 2 (2) |
  | 5 | 15 (14) |
  | 6 | 14 (14) |
  | 7 | 14 (14) |
  | 8 | 14 (13) |
  | 9 | 15 (2) |
  | 10 | 14 (2) |
  | 11 | 13 (13) |
  | 12 | 16 (4 locked so far, all before the forward start) |

  Weeks 9 and 10 are mostly stale because the Sunday price-shop passes were paused then. Sunday picks only happen if a capture lands in [kickoff−12h, kickoff−3h]. The 5-minute capture loop handles this when it is running.
- **Official vs research:** the official record is forward-only, from games whose D cutoff is at or after Thu Nov 26, 2026 4:00 PM PT. Everything before that is a labeled historical replay.
- **Card:** paper only. It stays off the real card and off FINAL CALL until about 100 forward in-band decided sides. Given the zero out-of-sample picks, it may never get there.
- **Hook (not wired):** add `grade_shadow.py --season 2026 --week <W> --picks-only` after the D lock in an existing NFL pregame or price-shop pass. Add the full `grade_shadow.py --season 2026 --week <W>` to the weekly grading routine. No routine has been created or changed.

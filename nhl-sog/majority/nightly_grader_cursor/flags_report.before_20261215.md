# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |      95 |       95 | 55-40 |   57.9 |    3.04 |  57.5 | 33-21        |           9.36 |         0 | 95/100     |
| flag O25 (OVER 2.5)                  |      20 |       20 | 13-7  |   65   |    5.88 |  51.3 | 11-6         |           5.63 |         0 | 20/100     |
| O25 forwards                         |      14 |       14 | 8-6   |   57.1 |    1.91 |  51.4 | 6-5          |           1.66 |         0 | 14/100     |
| O25 defensemen                       |       6 |        6 | 5-1   |   83.3 |    3.97 |  51   | 5-1          |           3.97 |         0 | 6/100      |
| flag HOT                             |      32 |       32 | 21-11 |   65.6 |    3.24 |  60   | 10-4         |           4.04 |         0 | 32/100     |
| flag MODEL_AHEAD                     |      19 |       19 | 10-9  |   52.6 |   -0.45 |  57.4 | 10-3         |           5.55 |         0 | 19/100     |
| flag GAME4                           |      41 |       41 | 23-18 |   56.1 |   -0.41 |  58.1 | 11-9         |           1.65 |         0 | 41/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |      59 |       59 | 36-23 |   61   |    5.75 |  57   | 23-11        |          10.3  |         0 | 59/100     |
| CLEAN list (none of the three)       |      36 |       36 | 19-17 |   52.8 |   -2.7  |  58.2 | 10-10        |          -0.94 |         0 | 36/100     |
| no flag at all (incl. GAME4)         |      19 |       19 | 12-7  |   63.2 |    2.53 |  57.9 | 7-5          |           1.7  |         0 | 19/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     267 |      266 | 141-125 |   53   |   -9.95 |  54.9 | 96-99        |         -10.16 |         0 |
| 4/7 with O25                               |      42 |       42 | 20-22   |   47.6 |   -2.99 |  49.9 | 17-22        |          -4.85 |         0 |
| 4/7 with HOT                               |      83 |       83 | 46-37   |   55.4 |   -2.28 |  57.3 | 28-24        |           0.58 |         0 |
| 4/7 with MODEL_AHEAD                       |      58 |       58 | 39-19   |   67.2 |   12.98 |  54.3 | 27-16        |           9.04 |         0 |
| 4/7 with none of the three                 |     110 |      109 | 52-57   |   47.7 |  -15.14 |  55   | 34-47        |         -15.86 |         0 |

## By day (graded)

|     date | 5+ W-L   | CLEAN W-L   | 4/7 W-L   |
|---------:|:---------|:------------|:----------|
| 20261207 | 2-1      | 0-1         | 7-4       |
| 20261208 | 10-8     | 6-3         | 27-15     |
| 20261209 | 3-2      | 0-2         | 15-5      |
| 20261210 | 7-10     | 3-5         | 37-29     |
| 20261211 | 10-7     | 2-2         | 9-6       |
| 20261212 | 18-6     | 8-2         | 34-43     |
| 20261213 | 2-1      | 0-0         | 2-3       |
| 20261214 | 3-5      | 0-2         | 10-20     |

Consistency: 362 ledger sides also in flags_log.csv (list-time record); 0 differ.

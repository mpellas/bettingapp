# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     252 |      252 | 142-110 |   56.3 |   -1.17 |  57.1 | 82-70        |           4.59 |         0 | 252/100    |
| flag O25 (OVER 2.5)                  |      64 |       64 | 39-25   |   60.9 |   12.23 |  51.5 | 34-22        |          12.1  |         0 | 64/100     |
| O25 forwards                         |      45 |       45 | 24-21   |   53.3 |    2.27 |  51.3 | 20-18        |           2.76 |         0 | 45/100     |
| O25 defensemen                       |      19 |       19 | 15-4    |   78.9 |    9.97 |  51.9 | 14-4         |           9.34 |         0 | 19/100     |
| flag HOT                             |      89 |       89 | 61-28   |   68.5 |   13.31 |  59.8 | 26-16        |           5.75 |         0 | 89/100     |
| flag MODEL_AHEAD                     |      47 |       47 | 19-28   |   40.4 |  -13.01 |  55.7 | 13-18        |          -6.4  |         0 | 47/100     |
| flag GAME4                           |     120 |      120 | 65-55   |   54.2 |   -4.09 |  56.8 | 38-34        |           1.67 |         0 | 120/100    |
| flagged (any of O25/HOT/MODEL_AHEAD) |     162 |      162 | 95-67   |   58.6 |    6.23 |  56.5 | 53-45        |           4.49 |         0 | 162/100    |
| CLEAN list (none of the three)       |      90 |       90 | 47-43   |   52.2 |   -7.4  |  58.2 | 29-25        |           0.1  |         0 | 90/100     |
| no flag at all (incl. GAME4)         |      46 |       46 | 25-21   |   54.3 |   -1.56 |  58.6 | 14-11        |           2    |         0 | 46/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     641 |      639 | 331-308 |   51.8 |  -37.08 |  54.7 | 222-247      |         -39.04 |         0 |
| 4/7 with O25                               |     109 |      109 | 54-55   |   49.5 |   -2.74 |  50   | 48-52        |          -3.44 |         0 |
| 4/7 with HOT                               |     191 |      191 | 110-81  |   57.6 |    3.36 |  57.2 | 67-50        |          10.06 |         0 |
| 4/7 with MODEL_AHEAD                       |     135 |      135 | 81-54   |   60   |   13.8  |  54.1 | 54-46        |           6.18 |         0 |
| 4/7 with none of the three                 |     269 |      267 | 127-140 |   47.6 |  -37.54 |  54.8 | 84-119       |         -41.74 |         0 |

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
| 20261215 | 17-15    | 6-1         | 30-37     |
| 20261216 | 7-2      | 3-2         | 11-14     |
| 20261217 | 11-3     | 4-2         | 30-25     |
| 20261218 | 12-11    | 4-3         | 30-16     |
| 20261219 | 8-10     | 2-3         | 25-26     |
| 20261220 | 12-12    | 3-7         | 22-17     |
| 20261221 | 3-7      | 1-3         | 8-11      |
| 20261222 | 17-10    | 5-5         | 34-37     |

Consistency: 893 ledger sides also in flags_log.csv (list-time record); 0 differ.

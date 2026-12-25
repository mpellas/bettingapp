# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     150 |      150 | 90-60 |   60   |    8.28 |  57.9 | 52-30        |          16.46 |         0 | 150/100    |
| flag O25 (OVER 2.5)                  |      33 |       33 | 22-11 |   66.7 |    8.78 |  52.9 | 18-9         |           8.3  |         0 | 33/100     |
| O25 forwards                         |      23 |       23 | 14-9  |   60.9 |    3.78 |  52.4 | 11-7         |           3.92 |         0 | 23/100     |
| O25 defensemen                       |      10 |       10 | 8-2   |   80   |    5    |  54   | 7-2          |           4.38 |         0 | 10/100     |
| flag HOT                             |      53 |       53 | 37-16 |   69.8 |    8.46 |  60.7 | 16-5         |           7.57 |         0 | 53/100     |
| flag MODEL_AHEAD                     |      28 |       28 | 11-17 |   39.3 |   -7.84 |  56.6 | 10-8         |           0.55 |         0 | 28/100     |
| flag GAME4                           |      69 |       69 | 38-31 |   55.1 |   -1.49 |  57.7 | 22-15        |           5.34 |         0 | 69/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |      96 |       96 | 58-38 |   60.4 |    5.86 |  57.7 | 34-18        |          12.12 |         0 | 96/100     |
| CLEAN list (none of the three)       |      54 |       54 | 32-22 |   59.3 |    2.42 |  58.2 | 18-12        |           4.34 |         0 | 54/100     |
| no flag at all (incl. GAME4)         |      29 |       29 | 18-11 |   62.1 |    3.33 |  58.1 | 10-6         |           3.71 |         0 | 29/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     414 |      413 | 211-202 |   51.1 |  -29.64 |  54.9 | 143-159      |         -25.95 |         0 |
| 4/7 with O25                               |      66 |       66 | 30-36   |   45.5 |   -7.52 |  50.1 | 27-34        |          -7.38 |         0 |
| 4/7 with HOT                               |     120 |      120 | 64-56   |   53.3 |   -7.51 |  57.7 | 40-32        |           3.03 |         0 |
| 4/7 with MODEL_AHEAD                       |      90 |       90 | 54-36   |   60   |    8.44 |  54   | 36-31        |           3.05 |         0 |
| 4/7 with none of the three                 |     173 |      172 | 84-88   |   48.8 |  -20.1  |  54.9 | 55-75        |         -24.16 |         0 |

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
| 20261217 | 11-3     | 4-2         | 29-26     |

Consistency: 564 ledger sides also in flags_log.csv (list-time record); 0 differ.

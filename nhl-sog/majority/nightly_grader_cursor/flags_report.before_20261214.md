# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |      87 |       87 | 52-35 |   59.8 |    5.23 |  57.7 | 30-18        |           9.55 |         0 | 87/100     |
| flag O25 (OVER 2.5)                  |      17 |       17 | 11-6  |   64.7 |    4.94 |  50.6 | 9-6          |           3.69 |         0 | 17/100     |
| O25 forwards                         |      13 |       13 | 8-5   |   61.5 |    2.91 |  50.5 | 6-5          |           1.66 |         0 | 13/100     |
| O25 defensemen                       |       4 |        4 | 3-1   |   75   |    2.03 |  50.8 | 3-1          |           2.03 |         0 | 4/100      |
| flag HOT                             |      30 |       30 | 20-10 |   66.7 |    3.37 |  60.2 | 9-3          |           4.17 |         0 | 30/100     |
| flag MODEL_AHEAD                     |      17 |       17 | 10-7  |   58.8 |    1.55 |  56.9 | 10-3         |           5.55 |         0 | 17/100     |
| flag GAME4                           |      37 |       37 | 22-15 |   59.5 |    1.72 |  58.5 | 10-6         |           3.78 |         0 | 37/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |      53 |       53 | 33-20 |   62.3 |    5.94 |  57.1 | 20-10        |           8.49 |         0 | 53/100     |
| CLEAN list (none of the three)       |      34 |       34 | 19-15 |   55.9 |   -0.7  |  58.6 | 10-8         |           1.06 |         0 | 34/100     |
| no flag at all (incl. GAME4)         |      19 |       19 | 12-7  |   63.2 |    2.53 |  57.9 | 7-5          |           1.7  |         0 | 19/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     237 |      236 | 132-104 |   55.9 |    3.89 |  54.7 | 90-84        |          -0.58 |         0 |
| 4/7 with O25                               |      38 |       38 | 18-20   |   47.4 |   -2.49 |  49.7 | 16-20        |          -3.76 |         0 |
| 4/7 with HOT                               |      75 |       75 | 42-33   |   56   |   -1.73 |  57.7 | 24-21        |           0.13 |         0 |
| 4/7 with MODEL_AHEAD                       |      52 |       52 | 37-15   |   71.2 |   15.83 |  53.9 | 27-13        |          12.04 |         0 |
| 4/7 with none of the three                 |      93 |       92 | 49-43   |   53.3 |   -3.71 |  54.8 | 32-37        |          -7.85 |         0 |

## By day (graded)

|     date | 5+ W-L   | CLEAN W-L   | 4/7 W-L   |
|---------:|:---------|:------------|:----------|
| 20261207 | 2-1      | 0-1         | 7-4       |
| 20261208 | 10-8     | 6-3         | 27-15     |
| 20261209 | 3-2      | 0-2         | 15-5      |
| 20261210 | 7-10     | 3-5         | 37-29     |
| 20261211 | 10-7     | 2-2         | 9-6       |
| 20261212 | 18-6     | 8-2         | 35-42     |
| 20261213 | 2-1      | 0-0         | 2-3       |

Consistency: 324 ledger sides also in flags_log.csv (list-time record); 0 differ.

# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |      84 |       84 | 50-34 |   59.5 |    4.72 |  57.6 | 29-18        |           8.64 |         0 | 84/100     |
| flag O25 (OVER 2.5)                  |      16 |       16 | 10-6  |   62.5 |    4.03 |  50.5 | 8-6          |           2.78 |         0 | 16/100     |
| O25 forwards                         |      12 |       12 | 7-5   |   58.3 |    2    |  50.4 | 5-5          |           0.75 |         0 | 12/100     |
| O25 defensemen                       |       4 |        4 | 3-1   |   75   |    2.03 |  50.8 | 3-1          |           2.03 |         0 | 4/100      |
| flag HOT                             |      27 |       27 | 18-9  |   66.7 |    2.85 |  60.3 | 8-3          |           3.26 |         0 | 27/100     |
| flag MODEL_AHEAD                     |      17 |       17 | 10-7  |   58.8 |    1.55 |  56.9 | 10-3         |           5.55 |         0 | 17/100     |
| flag GAME4                           |      37 |       37 | 22-15 |   59.5 |    1.72 |  58.5 | 10-6         |           3.78 |         0 | 37/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |      50 |       50 | 31-19 |   62   |    5.42 |  57   | 19-10        |           7.58 |         0 | 50/100     |
| CLEAN list (none of the three)       |      34 |       34 | 19-15 |   55.9 |   -0.7  |  58.6 | 10-8         |           1.06 |         0 | 34/100     |
| no flag at all (incl. GAME4)         |      19 |       19 | 12-7  |   63.2 |    2.53 |  57.9 | 7-5          |           1.7  |         0 | 19/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     232 |      231 | 130-101 |   56.3 |    4.85 |  54.8 | 88-81        |           0.38 |         0 |
| 4/7 with O25                               |      36 |       36 | 17-19   |   47.2 |   -2.84 |  49.8 | 15-19        |          -4.11 |         0 |
| 4/7 with HOT                               |      74 |       74 | 42-32   |   56.8 |   -0.73 |  57.7 | 24-20        |           1.13 |         0 |
| 4/7 with MODEL_AHEAD                       |      52 |       52 | 37-15   |   71.2 |   15.83 |  53.9 | 27-13        |          12.04 |         0 |
| 4/7 with none of the three                 |      90 |       89 | 48-41   |   53.9 |   -2.4  |  54.9 | 31-35        |          -6.54 |         0 |

## By day (graded)

|     date | 5+ W-L   | CLEAN W-L   | 4/7 W-L   |
|---------:|:---------|:------------|:----------|
| 20261207 | 2-1      | 0-1         | 7-4       |
| 20261208 | 10-8     | 6-3         | 27-15     |
| 20261209 | 3-2      | 0-2         | 15-5      |
| 20261210 | 7-10     | 3-5         | 37-29     |
| 20261211 | 10-7     | 2-2         | 9-6       |
| 20261212 | 18-6     | 8-2         | 35-42     |

Consistency: 316 ledger sides also in flags_log.csv (list-time record); 0 differ.

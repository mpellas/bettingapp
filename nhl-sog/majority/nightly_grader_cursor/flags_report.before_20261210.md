# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |      26 |       26 | 15-11 |   57.7 |   -0.76 |  59.3 | 6-5          |           0.01 |         0 | 26/100     |
| flag O25 (OVER 2.5)                  |       4 |        4 | 2-2   |   50   |   -0.09 |  49.3 | 1-2          |          -0.7  |         0 | 4/100      |
| O25 forwards                         |       4 |        4 | 2-2   |   50   |   -0.09 |  49.3 | 1-2          |          -0.7  |         0 | 4/100      |
| O25 defensemen                       |       0 |        0 | 0-0   |  nan   |    0    | nan   | 0-0          |           0    |         0 | 0/100      |
| flag HOT                             |       8 |        8 | 7-1   |   87.5 |    3.46 |  61.8 | 3-0          |           2.23 |         0 | 8/100      |
| flag MODEL_AHEAD                     |       4 |        4 | 2-2   |   50   |   -0.54 |  59.8 | 2-1          |           0.46 |         0 | 4/100      |
| flag GAME4                           |       8 |        8 | 4-4   |   50   |   -1.7  |  61.4 | 0-1          |          -1    |         0 | 8/100      |
| flagged (any of O25/HOT/MODEL_AHEAD) |      14 |       14 | 9-5   |   64.3 |    1.36 |  58.2 | 4-3          |           0.53 |         0 | 14/100     |
| CLEAN list (none of the three)       |      12 |       12 | 6-6   |   50   |   -2.13 |  60.5 | 2-2          |          -0.52 |         0 | 12/100     |
| no flag at all (incl. GAME4)         |       7 |        7 | 4-3   |   57.1 |   -0.32 |  61.4 | 2-1          |           0.48 |         0 | 7/100      |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |      73 |       73 | 49-24 |   67.1 |   16.2  |  55.2 | 33-17        |          14.18 |         0 |
| 4/7 with O25                               |      14 |       14 | 10-4  |   71.4 |    5.7  |  50.2 | 9-4          |           5.05 |         0 |
| 4/7 with HOT                               |      24 |       24 | 16-8  |   66.7 |    3.27 |  58.3 | 8-5          |           1.95 |         0 |
| 4/7 with MODEL_AHEAD                       |      19 |       19 | 16-3  |   84.2 |   10.57 |  54.4 | 12-2         |           9.24 |         0 |
| 4/7 with none of the three                 |      26 |       26 | 15-11 |   57.7 |    1.05 |  55.4 | 9-8          |           0.59 |         0 |

## By day (graded)

|     date | 5+ W-L   | CLEAN W-L   | 4/7 W-L   |
|---------:|:---------|:------------|:----------|
| 20261207 | 2-1      | 0-1         | 7-4       |
| 20261208 | 10-8     | 6-3         | 27-15     |
| 20261209 | 3-2      | 0-2         | 15-5      |

Consistency: 99 ledger sides also in flags_log.csv (list-time record); 0 differ.

# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     225 |      225 | 125-100 |   55.6 |   -5.48 |  57.4 | 70-62        |           1.13 |         0 | 225/100    |
| flag O25 (OVER 2.5)                  |      54 |       54 | 32-22   |   59.3 |    7.7  |  52   | 27-19        |           7.57 |         0 | 54/100     |
| O25 forwards                         |      39 |       39 | 20-19   |   51.3 |   -0.39 |  51.9 | 16-16        |           0.1  |         0 | 39/100     |
| O25 defensemen                       |      15 |       15 | 12-3    |   80   |    8.09 |  52.3 | 11-3         |           7.47 |         0 | 15/100     |
| flag HOT                             |      80 |       80 | 53-27   |   66.2 |    8.5  |  60   | 22-15        |           3.18 |         0 | 80/100     |
| flag MODEL_AHEAD                     |      43 |       43 | 17-26   |   39.5 |  -12.7  |  56   | 12-16        |          -5.55 |         0 | 43/100     |
| flag GAME4                           |     107 |      107 | 56-51   |   52.3 |   -7.94 |  57   | 32-31        |          -1.43 |         0 | 107/100    |
| flagged (any of O25/HOT/MODEL_AHEAD) |     145 |      145 | 83-62   |   57.2 |    0.76 |  56.9 | 45-40        |           1.27 |         0 | 145/100    |
| CLEAN list (none of the three)       |      80 |       80 | 42-38   |   52.5 |   -6.24 |  58.2 | 25-22        |          -0.14 |         0 | 80/100     |
| no flag at all (incl. GAME4)         |      43 |       43 | 24-19   |   55.8 |   -0.39 |  58.5 | 13-10        |           2.17 |         0 | 43/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     570 |      568 | 297-271 |   52.3 |  -26.92 |  54.7 | 200-217      |         -28.91 |         0 |
| 4/7 with O25                               |      97 |       97 | 49-48   |   50.5 |   -0.11 |  49.7 | 43-46        |          -1.81 |         0 |
| 4/7 with HOT                               |     166 |      166 | 96-70   |   57.8 |    3.7  |  57.3 | 59-43        |           9.72 |         0 |
| 4/7 with MODEL_AHEAD                       |     123 |      123 | 74-49   |   60.2 |   13.25 |  53.9 | 50-42        |           6.42 |         0 |
| 4/7 with none of the three                 |     240 |      238 | 115-123 |   48.3 |  -30.17 |  54.9 | 76-104       |         -33.94 |         0 |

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

Consistency: 795 ledger sides also in flags_log.csv (list-time record); 0 differ.

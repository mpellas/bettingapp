# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     337 |      337 | 197-140 |   58.5 |    9.13 |  57.4 | 112-87       |          13.95 |         0 | 337/100    |
| flag O25 (OVER 2.5)                  |      84 |       84 | 51-33   |   60.7 |   14.78 |  52   | 45-28        |          16.08 |         0 | 84/100     |
| O25 forwards                         |      63 |       63 | 34-29   |   54   |    2.42 |  52.2 | 29-24        |           4.34 |         0 | 63/100     |
| O25 defensemen                       |      21 |       21 | 17-4    |   81   |   12.37 |  51.3 | 16-4         |          11.74 |         0 | 21/100     |
| flag HOT                             |     125 |      125 | 82-43   |   65.6 |   13.49 |  59.6 | 38-23        |           9.03 |         0 | 125/100    |
| flag MODEL_AHEAD                     |      63 |       63 | 30-33   |   47.6 |  -10    |  56.7 | 17-19        |          -3.44 |         0 | 63/100     |
| flag GAME4                           |     154 |      154 | 90-64   |   58.4 |    5.34 |  57   | 51-39        |           8.4  |         0 | 154/100    |
| flagged (any of O25/HOT/MODEL_AHEAD) |     219 |      219 | 129-90  |   58.9 |    8.16 |  57   | 71-57        |           8.47 |         0 | 219/100    |
| CLEAN list (none of the three)       |     118 |      118 | 68-50   |   57.6 |    0.97 |  58.1 | 41-30        |           5.48 |         0 | 118/100    |
| no flag at all (incl. GAME4)         |      59 |       59 | 34-25   |   57.6 |    0.82 |  58.4 | 19-14        |           3.25 |         0 | 59/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     884 |      880 | 457-423 |   51.9 |  -50.65 |  54.8 | 298-336      |         -55.58 |         0 |
| 4/7 with O25                               |     155 |      155 | 77-78   |   49.7 |   -2.17 |  49.7 | 67-75        |          -5.33 |         0 |
| 4/7 with HOT                               |     261 |      259 | 150-109 |   57.9 |    3.85 |  57.5 | 87-68        |           9.08 |         0 |
| 4/7 with MODEL_AHEAD                       |     198 |      198 | 119-79  |   60.1 |   18.41 |  54.7 | 73-66        |           4.8  |         0 |
| 4/7 with none of the three                 |     360 |      358 | 173-185 |   48.3 |  -45.62 |  54.9 | 113-152      |         -47.58 |         0 |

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
| 20261226 | 14-5     | 1-1         | 26-31     |
| 20261227 | 8-7      | 6-1         | 19-18     |
| 20261228 | 10-6     | 2-1         | 22-16     |
| 20261229 | 16-10    | 11-4        | 45-36     |
| 20261230 | 7-2      | 1-0         | 14-14     |

Consistency: 1221 ledger sides also in flags_log.csv (list-time record); 0 differ.

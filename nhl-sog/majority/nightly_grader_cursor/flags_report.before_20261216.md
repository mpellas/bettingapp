# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L   |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     127 |      127 | 72-55 |   56.7 |    0.36 |  57.5 | 43-29        |           9.78 |         0 | 127/100    |
| flag O25 (OVER 2.5)                  |      29 |       29 | 18-11 |   62.1 |    5.91 |  52.1 | 16-9         |           6.66 |         0 | 29/100     |
| O25 forwards                         |      21 |       21 | 12-9  |   57.1 |    2.22 |  52   | 10-7         |           2.97 |         0 | 21/100     |
| O25 defensemen                       |       8 |        8 | 6-2   |   75   |    3.69 |  52.4 | 6-2          |           3.69 |         0 | 8/100      |
| flag HOT                             |      43 |       43 | 28-15 |   65.1 |    3.72 |  60.5 | 13-5         |           5.31 |         0 | 43/100     |
| flag MODEL_AHEAD                     |      27 |       27 | 10-17 |   37   |   -8.45 |  56.4 | 10-8         |           0.55 |         0 | 27/100     |
| flag GAME4                           |      60 |       60 | 31-29 |   51.7 |   -4.67 |  57.5 | 17-14        |           2.33 |         0 | 60/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |      84 |       84 | 47-37 |   56   |   -0.44 |  57.2 | 30-18        |           8.9  |         0 | 84/100     |
| CLEAN list (none of the three)       |      43 |       43 | 25-18 |   58.1 |    0.8  |  58.2 | 13-11        |           0.88 |         0 | 43/100     |
| no flag at all (incl. GAME4)         |      21 |       21 | 13-8  |   61.9 |    2.16 |  58.1 | 7-6          |           0.7  |         0 | 21/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     334 |      333 | 171-162 |   51.4 |  -22.47 |  55   | 116-125      |         -17.41 |         0 |
| 4/7 with O25                               |      54 |       54 | 23-31   |   42.6 |   -8.49 |  49.7 | 20-30        |          -9.35 |         0 |
| 4/7 with HOT                               |     103 |      103 | 55-48   |   53.4 |   -6.82 |  57.6 | 34-29        |           0.38 |         0 |
| 4/7 with MODEL_AHEAD                       |      70 |       70 | 45-25   |   64.3 |   12.17 |  54.1 | 31-21        |           8.06 |         0 |
| 4/7 with none of the three                 |     136 |      135 | 65-70   |   48.1 |  -17.81 |  55.2 | 42-57        |         -18.44 |         0 |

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

Consistency: 461 ledger sides also in flags_log.csv (list-time record); 0 differ.

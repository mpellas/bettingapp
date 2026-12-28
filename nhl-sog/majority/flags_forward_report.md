# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     271 |      271 | 156-115 |   57.6 |    4.4  |  57.1 | 88-73        |           7.6  |         0 | 271/100    |
| flag O25 (OVER 2.5)                  |      69 |       69 | 42-27   |   60.9 |   13.1  |  51.4 | 37-24        |          12.97 |         0 | 69/100     |
| O25 forwards                         |      50 |       50 | 27-23   |   54   |    3.14 |  51.2 | 23-20        |           3.63 |         0 | 50/100     |
| O25 defensemen                       |      19 |       19 | 15-4    |   78.9 |    9.97 |  51.9 | 14-4         |           9.34 |         0 | 19/100     |
| flag HOT                             |      98 |       98 | 68-30   |   69.4 |   16.22 |  59.9 | 29-16        |           8.41 |         0 | 98/100     |
| flag MODEL_AHEAD                     |      53 |       53 | 25-28   |   47.2 |   -8.45 |  56   | 15-18        |          -4.15 |         0 | 53/100     |
| flag GAME4                           |     128 |      128 | 73-55   |   57   |    2.04 |  56.8 | 42-34        |           5.52 |         0 | 128/100    |
| flagged (any of O25/HOT/MODEL_AHEAD) |     179 |      179 | 108-71  |   60.3 |   11.7  |  56.7 | 58-47        |           7.41 |         0 | 179/100    |
| CLEAN list (none of the three)       |      92 |       92 | 48-44   |   52.2 |   -7.3  |  58.1 | 30-26        |           0.2  |         0 | 92/100     |
| no flag at all (incl. GAME4)         |      47 |       47 | 25-22   |   53.2 |   -2.56 |  58.6 | 14-12        |           1    |         0 | 47/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     699 |      696 | 357-339 |   51.3 |  -47.51 |  54.8 | 236-269      |         -47.56 |         0 |
| 4/7 with O25                               |     124 |      124 | 61-63   |   49.2 |   -4.03 |  50   | 54-60        |          -5.37 |         0 |
| 4/7 with HOT                               |     209 |      208 | 118-90  |   56.7 |    0.3  |  57.3 | 71-55        |           8.55 |         0 |
| 4/7 with MODEL_AHEAD                       |     145 |      145 | 88-57   |   60.7 |   16.6  |  54   | 59-49        |           7.75 |         0 |
| 4/7 with none of the three                 |     289 |      287 | 135-152 |   47   |  -43.98 |  54.9 | 86-126       |         -46.59 |         0 |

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

Consistency: 970 ledger sides also in flags_log.csv (list-time record); 0 differ.

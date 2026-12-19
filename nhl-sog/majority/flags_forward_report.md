# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L    |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:-------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     173 |      173 | 102-71 |   59   |    5.97 |  57.5 | 57-40        |          11.01 |         0 | 173/100    |
| flag O25 (OVER 2.5)                  |      42 |       42 | 26-16  |   61.9 |    7.41 |  52.2 | 21-14        |           6.29 |         0 | 42/100     |
| O25 forwards                         |      28 |       28 | 15-13  |   53.6 |    0.52 |  51.8 | 11-11        |           0.02 |         0 | 28/100     |
| O25 defensemen                       |      14 |       14 | 11-3   |   78.6 |    6.89 |  52.8 | 10-3         |           6.27 |         0 | 14/100     |
| flag HOT                             |      62 |       62 | 43-19  |   69.4 |    9.51 |  60.3 | 18-8         |           6.39 |         0 | 62/100     |
| flag MODEL_AHEAD                     |      32 |       32 | 12-20  |   37.5 |   -9.74 |  55.4 | 11-11        |          -1.35 |         0 | 32/100     |
| flag GAME4                           |      82 |       82 | 45-37  |   54.9 |   -2.41 |  57.1 | 26-21        |           2.77 |         0 | 82/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |     112 |      112 | 66-46  |   58.9 |    3.76 |  57.1 | 37-26        |           7.13 |         0 | 112/100    |
| CLEAN list (none of the three)       |      61 |       61 | 36-25  |   59   |    2.21 |  58.3 | 20-14        |           3.88 |         0 | 61/100     |
| no flag at all (incl. GAME4)         |      32 |       32 | 20-12  |   62.5 |    3.57 |  58.5 | 10-6         |           3.71 |         0 | 32/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     460 |      459 | 242-217 |   52.7 |  -16.93 |  54.7 | 165-174      |         -18.36 |         0 |
| 4/7 with O25                               |      75 |       75 | 38-37   |   50.7 |   -0.03 |  49.7 | 33-37        |          -3.08 |         0 |
| 4/7 with HOT                               |     132 |      132 | 74-58   |   56.1 |   -1.95 |  57.8 | 45-34        |           5.71 |         0 |
| 4/7 with MODEL_AHEAD                       |     104 |      104 | 62-42   |   59.6 |   10.24 |  53.6 | 42-37        |           3.82 |         0 |
| 4/7 with none of the three                 |     191 |      190 | 96-94   |   50.5 |  -15.3  |  54.6 | 65-80        |         -19.57 |         0 |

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

Consistency: 387 ledger sides also in flags_log.csv (list-time record); 0 differ.

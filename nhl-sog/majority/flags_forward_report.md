# Display-only majority flags: FORWARD-ONLY record (list dates from 2026-12-07)

Paper only. Flags are tags, not gates; nothing on the real card changes. Flags are computed at list time from the frozen sheet (majority/majority_flags.py) and stored in majority/graded_sides.csv. Records at the posted price (Fliff if offered, else DK); in band = not worse than -150. Evidence bar before any flag can gate the card: ~100 graded sides per flag/track. In-sample history (Nov 5-Dec 5) is a separate file, majority/flags_insample_20261205.md, and does not count.

## 5+ of 7 list

| group                                |   sides |   graded | W-L    |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending | progress   |
|:-------------------------------------|--------:|---------:|:-------|-------:|--------:|------:|:-------------|---------------:|----------:|:-----------|
| 5+ of 7 list, all                    |     191 |      191 | 109-82 |   57.1 |    0.54 |  57.3 | 61-49        |           5.83 |         0 | 191/100    |
| flag O25 (OVER 2.5)                  |      47 |       47 | 28-19  |   59.6 |    6.45 |  52   | 23-16        |           6.32 |         0 | 47/100     |
| O25 forwards                         |      32 |       32 | 17-15  |   53.1 |    0.55 |  51.9 | 13-12        |           1.05 |         0 | 32/100     |
| O25 defensemen                       |      15 |       15 | 11-4   |   73.3 |    5.89 |  52.3 | 10-4         |           5.27 |         0 | 15/100     |
| flag HOT                             |      68 |       68 | 46-22  |   67.6 |    8.94 |  59.9 | 20-11        |           5.27 |         0 | 68/100     |
| flag MODEL_AHEAD                     |      36 |       36 | 13-23  |   36.1 |  -12.15 |  55.5 | 11-13        |          -3.35 |         0 | 36/100     |
| flag GAME4                           |      86 |       86 | 47-39  |   54.7 |   -2.67 |  57.1 | 27-22        |           2.97 |         0 | 86/100     |
| flagged (any of O25/HOT/MODEL_AHEAD) |     125 |      125 | 71-54  |   56.8 |   -0.03 |  56.7 | 40-33        |           3.21 |         0 | 125/100    |
| CLEAN list (none of the three)       |      66 |       66 | 38-28  |   57.6 |    0.57 |  58.4 | 21-16        |           2.62 |         0 | 66/100     |
| no flag at all (incl. GAME4)         |      37 |       37 | 22-15  |   59.5 |    1.94 |  58.7 | 11-8         |           2.45 |         0 | 37/100     |

## 4 of 7 list: LOGGED ONLY, NOT A LEAN

| group                                      |   sides |   graded | W-L     |   hit% |   units |   BE% | inband_W-L   |   inband_units |   pending |
|:-------------------------------------------|--------:|---------:|:--------|-------:|--------:|------:|:-------------|---------------:|----------:|
| 4 of 7 list, all (logged only, not a lean) |     512 |      510 | 267-243 |   52.4 |  -22.9  |  54.7 | 183-196      |         -24.45 |         0 |
| 4/7 with O25                               |      81 |       81 | 41-40   |   50.6 |   -0.76 |  49.8 | 35-40        |          -4.46 |         0 |
| 4/7 with HOT                               |     147 |      147 | 84-63   |   57.1 |    1.29 |  57.6 | 52-37        |           9.18 |         0 |
| 4/7 with MODEL_AHEAD                       |     113 |      113 | 67-46   |   59.3 |   10.61 |  53.7 | 46-41        |           3.55 |         0 |
| 4/7 with none of the three                 |     216 |      214 | 105-109 |   49.1 |  -23.78 |  54.7 | 71-93        |         -27.76 |         0 |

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
| 20261219 | 7-11     | 2-3         | 25-26     |

Consistency: 457 ledger sides also in flags_log.csv (list-time record); 0 differ.

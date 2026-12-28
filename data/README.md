# Season data

Added December 28, 2026: prior-season game logs and current-season data that were missing from this repository.

Season folders use the starting year. For example, data/nhl/2025/ is the 2025–26 NHL season, and 2026 is the current season. Files covering several seasons are under multi-season/.

- Parquet tables can be read with pandas.read_parquet(). Pickled game logs were converted to Parquet.
- records*.jsonl.gz bundles contain collections of smaller files. Each line has the original source path and its content (JSON), text, or base64 data.
- manifest.csv.gz maps each original project path to its exported file.
- Some data already present in the repository was refreshed at its original path.

This is a snapshot. Excluded exchange market data, credentials, private betting records, and MoneyPuck raw data that is not redistributed remain excluded.

| Folder | Files | Size (MB) |
|---|---:|---:|
| Existing data files refreshed | 17 | 4.59 |
| data/cfb/2019/ | 2 | 0.07 |
| data/cfb/2021/ | 2 | 0.08 |
| data/cfb/2022/ | 2 | 0.08 |
| data/cfb/2023/ | 2 | 0.09 |
| data/cfb/2024/ | 6 | 4.89 |
| data/cfb/2025/ | 11 | 17.11 |
| data/cfb/2026/ | 96 | 75.91 |
| data/multi-league/2025/ | 1 | 0.02 |
| data/multi-league/2026/ | 7 | 26.73 |
| data/nfl/2015/ | 4 | 0.75 |
| data/nfl/2016/ | 5 | 0.84 |
| data/nfl/2017/ | 5 | 0.83 |
| data/nfl/2018/ | 7 | 1.87 |
| data/nfl/2019/ | 64 | 35.36 |
| data/nfl/2020/ | 64 | 36.41 |
| data/nfl/2021/ | 63 | 37.69 |
| data/nfl/2022/ | 63 | 37.19 |
| data/nfl/2023/ | 23 | 26.51 |
| data/nfl/2024/ | 24 | 27.81 |
| data/nfl/2025/ | 32 | 33.24 |
| data/nfl/2026/ | 606 | 535.16 |
| data/nfl/multi-season/ | 14 | 151.13 |
| data/nhl/2021/ | 8 | 1.28 |
| data/nhl/2022/ | 8 | 1.20 |
| data/nhl/2023/ | 7 | 1.18 |
| data/nhl/2024/ | 7 | 1.17 |
| data/nhl/2025/ | 11 | 8.18 |
| data/nhl/2026/ | 885 | 121.21 |

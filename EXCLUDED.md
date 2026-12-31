# Excluded from this public export

This is the slim public review export created on December 28, 2026 (America/Los_Angeles). Original working files remain local and unchanged.

## Excluded categories

- **Novig data:** all Novig prices, fills, quotes, order books, probes, and market snapshots, including nhl-sog/novig_capture/probe/ and nhl-sog/novig_capture/snapshots/. Also excluded are nhl-sog/picks/*_novig* and nhl-sog/novig/post_log.csv, which contain suggested Novig posting and taking prices. Novig integration source code is included for review.
- **Raw odds captures and snapshot archives:** NHL captures, NFL and other snapshot archives, raw line pulls, and compressed archives.
- **Caches and environments:** Python caches, virtual environments, generated feature caches, and box-score caches.
- **OddsPapi test dumps:** test responses and account dumps. The associated source code and documentation remain.
- **Old reviewer folders:** large reviewer working copies and dumps. Lightweight audit and review documents are retained under reviews/.
- **Secrets and private records:** environment files, API keys, credentials, user betting records, bet-slip images, and credit logs.
- **Other data outside the slim scope:** historical NHL seasons before 2026, backups, runtime markers, older window logs, duplicate spreadsheet outputs, and large NFL pregame Parquet files containing full distribution quantiles. The corresponding NFL pregame CSV files, metadata, and checksums are included. College-football and helper projects retain their code and documentation.
- **Unrelated projects:** workout projects, browser profiles, and other unrelated local files.

The exclusions are also listed in .gitignore.

## Season data added December 28, 2026

The subsequent season-data export added previously omitted historical game logs
and current-season data under [data/](data/README.md), including compressed
captures and snapshots. The categories above describe the initial slim export.
Novig data, secrets, private records, and non-redistributable MoneyPuck data
remain excluded.

## 2026-12-31 cache trim
Regenerable caches were removed from the tracked tree (about 238 MB): NFL model prediction caches (`data/nfl/*/cache/preds/`, `ref_preds_*`), NFL feature caches (`data/nfl/multi-season/cache/features_*`), box-score caches (`box_cache/`) and the CFB prop-finder record caches. They can be rebuilt from the game logs and scripts. Game logs and raw data (player stats, snap counts, player lists, score files) stay in the repo. Older commits still contain the removed files.

## 2026-12-31 runtime logs

All capture, loop, window-pass, and other .log files were removed from tracking (48 files), including nhl-sog/logs/capture_loop.log, nfl-props/logs/snapshot_loop.log, and nfl-props/logs/ensure_capture.log. Runtime .log files, including those in nested logs/ directories, are excluded through .gitignore. The nfl-props/logs/snapshot_loop.log file is also large (about 23 MB). Original logs remain local and unchanged. Older commits still contain the removed files.

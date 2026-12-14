# Goalie confirmation log (Tester2, Sun Nov 29 2026, PT)

Paper only. Groundwork for a possible pregame saves scorer. Nothing in this folder feeds a pick, and nothing in `/workspace/nhl-sog` or any frozen file is read or written. No logins, keys, or paid sources.

## What it does

`goalie_log.py` has two modes.

- `snapshot` fetches one Daily Faceoff page and one GameDay Tweets page per slate date, plus the NHL schedule, and appends one row per team-game per source to `goalie_log.csv`. Raw HTML/JSON for the run is saved under `raw/snapshot_<timestamp>PT/`.
- `resolve` pulls NHL boxscores for games that are already final (`gameState` OFF or FINAL), writes `goalie_actuals.csv`, and prints guess-vs-actual and confirmed-vs-actual match rates plus median confirmation lead time, per source.

Times are Pacific (`YYYY-MM-DD HH:MM:SS PT`). Stdlib only.

## Commands

From this folder, or with an absolute path. Snapshot each NHL window pass (defaults to today and tomorrow PT):

```bash
python3 /workspace/tester2-review/goalie_log_20261129/goalie_log.py snapshot
```

Explicit dates, same thing:

```bash
python3 /workspace/tester2-review/goalie_log_20261129/goalie_log.py snapshot --dates 2026-11-29,2026-11-30
```

Resolve nightly, once games are final (defaults to today PT; pass yesterday too if a late slate was missed):

```bash
python3 /workspace/tester2-review/goalie_log_20261129/goalie_log.py resolve --dates 2026-11-29
```

A cross-checker can rebuild without hitting the network, using a saved raw folder:

```bash
python3 /workspace/tester2-review/goalie_log_20261129/goalie_log.py snapshot --dates 2026-11-29,2026-11-30 --from-raw raw/snapshot_YYYYMMDD_HHMMSSPT --out /tmp/goalie_xcheck
python3 /workspace/tester2-review/goalie_log_20261129/goalie_log.py resolve --dates 2026-11-29 --from-raw raw/resolve_YYYYMMDD_HHMMSSPT --out /tmp/goalie_xcheck
```

`--from-raw` looks for files named `dailyfaceoff_<date>.html`, `gamedaytweets_<date>.html`, `nhl_schedule_<date>.json`, and on resolve `boxscore_<gameId>.json` and `player_<playerId>.json`.

## Sources

1. Daily Faceoff, `https://www.dailyfaceoff.com/starting-goalies/YYYY-MM-DD`. Parsed from the `__NEXT_DATA__` JSON (Next.js), not from the visible DOM. Per team: `*GoalieName`, `*NewsStrengthName` (Confirmed / Likely / or Unconfirmed when the field is empty), `*NewsCreatedAt`, `*NewsSourceName` (beat writer). Start time comes from `dateGmt` (UTC) and is overwritten by the NHL schedule when the game matches.
2. GameDay Tweets, `https://www.gamedaytweets.com/goalies?date=YYYY-MM-DD`. Early rows are `Our Guess: <name> (<starter|alternating|back to back>)`, stored as status `Guess: starter` and so on. Once a confirmation tweet is posted, GDT replaces the guess with an embedded tweet. Those rows are stored as `Confirmed`, with the tweet handle as `confirm_source`. Tweet footers are a date only, so `confirm_time_pt` and `minutes_before_start` are usually blank for GDT.
3. NHL web API, no key: `api-web.nhle.com/v1/schedule/{date}` for game IDs and start times (the week payload is filtered to the requested slate date), `.../v1/gamecenter/{gameId}/boxscore` for the actual starter (`starter: true`, else the goalie with the most TOI), and `.../v1/player/{id}/landing` to expand the boxscore's short name (`F. Gustavsson`) to a full name.

Polite fetching: one GET per URL per run, a normal browser User-Agent, 30s timeout. The logger never fetches the undated landing pages, and `--from-raw` skips the network.

## Log format

`goalie_log.csv`, one row per snapshot per team-game per source:

`snapshot_time_pt, game_date, game_id, start_time_pt, team, source, goalie, status, confirm_time_pt, confirm_source, minutes_before_start`

`source` is `dailyfaceoff` or `gamedaytweets`. `team` is the official NHL abbreviation. `minutes_before_start` is signed minutes from confirmation to puck drop (negative means the confirmation landed after the start).

`goalie_actuals.csv`: `game_id, team, actual_starter`. Re-running resolve updates rows for that game and team and leaves other rows alone.

## Parsing notes / fragility

- Daily Faceoff depends on the `__NEXT_DATA__` shape (`homeGoalieName`, `homeNewsStrengthName`, `homeNewsCreatedAt`, `homeNewsSourceName`, and the `away*` twins, plus `dateGmt`). A redesign of that payload would break the parser even if the page still looks the same.
- DFO often lists a projected goalie name with no strength field; those are stored as `Unconfirmed`.
- GameDay Tweets drops `Our Guess` once tweets appear, so the early guess is lost unless a snapshot ran before the confirmation. Snapshot each window pass to keep that history.
- GDT frequently pastes the same combined tweet on both sides of a game (one tweet naming both starters, or even a skater). Tweet goalie assignment uses last names from the same-run Daily Faceoff (and any GDT guess) gazetteer; if the match is not unique to that team, `goalie` is left blank and status stays `Confirmed`. This is the most fragile step.
- GDT tweet timestamps are dates, not times, so GDT cannot contribute to median confirmation lead time unless the page later adds a real timestamp.
- The NHL schedule endpoint returns a week starting at the requested date. The logger keeps only that date's games. West-coast evening games that start after midnight UTC still sit on the correct slate date.
- Name compares for the summary are accent-insensitive last-name matches, plus first initial when both labels have one, so `F. Gustavsson` matches `Filip Gustavsson` and `Meriläinen` matches `Merilainen`.
- Official boxscore `gameState` values treated as final: `OFF`, `FINAL`. Live or `CRIT` games are left unresolved.

## This folder

- `goalie_log.py` — the logger
- `goalie_log.csv` — appended snapshots
- `goalie_actuals.csv` — resolved actuals
- `resolve_summary.txt` — latest resolve report
- `raw/` — one subfolder per run, with the HTML/JSON a cross-checker needs

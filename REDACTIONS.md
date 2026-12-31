# Redactions

The destination is a **public** GitHub repository. Live secrets were never
copied as-is. Originals on the box were not modified.

## Replacements made

| Export path | Kind | What was done |
|---|---|---|
| `nfl-props/.env` | Odds API key in an env file | **Not copied.** `nfl-props/.env.example` was written with `ODDS_API_KEY=REDACTED_ODDS_API_KEY`. |
| `nfl-props/data/secrets/odds_api_key` | Odds API key file | Placeholder file written containing only `REDACTED_ODDS_API_KEY`. |
| `nhl-sog/shadow/xlineup/raw/20261103_{1239,1307,1335,1436}/*.json` (22 files), plus the same 22 files copied under `reviews/tester1-review/nhl_check_20261126/in/shadow/xlineup/raw/` | X API `meta.next_token` pagination cursors | Each `next_token` value replaced with `REDACTED_X_NEXT_TOKEN`. Tweet bodies and public author metadata were left intact. These are search pagination cursors, not account bearer tokens. |

No source file in the export contains a live key or a leftover placeholder inside code. Python clients already load the Odds API key from `ODDS_API_KEY`, then `nfl-props/data/secrets/odds_api_key`, then `.env`, and interpolate `apiKey={key()}` (or equivalent) into request URLs. Those interpolations were left intact so the code still runs if a reviewer supplies a key.

A first automated scrub used a URL regex that treated `{key()}`, `{K}`, `{fp.key()}`, and `os.environ["ODDS_API_KEY"]` as secret values and would have broken those files. Those copies were restored from the unmodified originals. `nfl-props/sidecars/oddsapi/oddsapi.py` was also restored after a similar false positive on `line.startswith("ODDS_API_KEY=")`.

gitleaks also flagged six ESPN boxscore `publishedkey` fields (public recap content ids) in `nhl-sog/audit/20261031_yinzer/cfb/espn/` and `prop-finder/data/cache/`. Those were left unchanged.

## Scanners

See the Secret scanning section of the top-level README for gitleaks and custom-scan results.


## Ticket IDs, account balances, and copied bets files (added 2026-11-29)

The public export must not contain sportsbook ticket IDs or account balances, and it must not include copied user bets files that carry those values. This repository starts with a fresh history.

| Export path | Kind | What was done |
|---|---|---|
| `nhl-sog/NOTES.md` | DraftKings ticket IDs, Fliff pick/ticket IDs, DK/Fliff account balances | Each ID and balance amount replaced with `[redacted]`. Bet descriptions (player, line, result, stake) were left intact. |
| `props-finder/user_bets/NOTES.md` | Same | Same replacement. |
| `reviews/tester1-review/check_item7_clv/NOTES.md`, `reviews/tester1-review/papertest_audit_20261102/live_copy/NOTES.md`, `reviews/tester1-review/xcheck_fixes_20261109/nhl_NOTES.md` | Copies of the same NOTES block | Same replacement. |
| `reviews/tester2-review/20261103_stale_lineup.diff` | Diff hunk containing ticket IDs | Ticket IDs replaced with `[redacted]`. |
| `EXCLUDED.md` | Account balance amounts cited as the reason a slip or video was omitted | Dollar amounts next to "account balance" replaced with `[redacted]`. The omission reason itself was kept. |
| `nhl-sog/user_bets.csv`, `reviews/tester1-review/nhl_check_20261126/in/user_bets.csv`, `reviews/tester1-review/xcheck_majority_20261109/src/nhl-sog_user_bets.csv` | Copied bets files that included a DraftKings ticket ID and a Fliff pick ID | **Removed** from the export. |
| `reviews/tester1-review/xcheck_majority_20261109/src/user_bets/bets.csv`, `reviews/tester1-review/check_item7_clv/bets.csv` | Review copies of the user bets log | **Removed** from the export. |
| `props-finder/user_bets/bets.csv` (and dated backups) | Official real-bets log | **Kept.** These files have no ticket-ID or balance columns. Bet-slip stills under `nhl-sog/user_bets/` that already passed the no-balance screen were also kept. |

### Rules for future syncs

There is no checked-in sync script that copies live box paths into this repo. If one is added, or when a sync is done by hand:

- Do **not** edit the live working file `/workspace/nhl-sog/NOTES.md` on the box. That file may keep ticket IDs and balances for internal use.
- If `nhl-sog/NOTES.md` (or any other notes copy) is copied into the export, run `.export-meta/redact_on_export.py` on the export copy after the copy, so ticket IDs and account balances are replaced with `[redacted]` in the export only.
- Do not copy `user_bets.csv` files that contain ticket IDs or balances (including review-tree copies). `props-finder/user_bets/bets.csv` may be included only if it still has no ticket-ID or balance fields.
- Scan the export before publishing. This repository starts with a fresh history.

A helper at `.export-meta/redact_on_export.py` (gitignored export scaffolding, not part of this repo) applies the same replacements. It writes only to paths under the export checkout and refuses to edit the live working `/workspace/nhl-sog/NOTES.md`.

## 2026-12-14 snapshot

| Export path | Kind | What was done |
|---|---|---|
| `nhl-sog/NOTES.md`, `props-finder/user_bets/NOTES.md`, `reviews/tester1-review/check_item7_clv/NOTES.md`, `reviews/tester1-review/papertest_audit_20261102/live_copy/NOTES.md`, `reviews/tester1-review/xcheck_fixes_20261109/nhl_NOTES.md`, `reviews/tester2-review/20261103_stale_lineup.diff` | Ticket IDs and account balances | Re-copied from the box and re-run through `.export-meta/redact_on_export.py`; IDs and balances are `[redacted]`. |
| `nhl-sog/shadow/xlineup/raw/20261103_*/*.json` and the copies under `reviews/tester1-review/nhl_check_20261126/in/` (44 files) | X API `next_token` cursors | The existing redacted export copies were kept; the live files differ from them only in the `next_token` values. |
| `nhl-sog/oddspapi_test/betprops_xcheck_20261130/00_account_before.json`, `99_account_after.json` | OddsPapi account dumps containing the owner's email address | `email` replaced with `REDACTED`, matching the earlier account dumps. `api_key` was already `REDACTED` on the box. |
| `nfl-props/.env`, `nfl-props/data/secrets/odds_api_key` | Live Odds API key | Not copied; placeholders unchanged. |

## 2026-12-28 slim public export

- Excluded all nhl-sog/picks/*_novig* files and nhl-sog/novig/post_log.csv.
- Removed embedded Novig price-list sections from 33 exported
  room posts, window logs, and notes, retaining the surrounding review content.
- Removed assistant-product references from export documentation and comments.
  The two historical NFL pre-registration YAML files retain one incidental
  reference each, preserving their original published content and checksums.
- The historical redaction notes above describe earlier exports; some of the
  files they mention are not part of this slim export.

## 2026-12-31 sync

- Removed embedded Novig price-list sections from newly exported NHL room posts, using the same replacements as before.
- Kept existing redactions in copied notes and kept assistant-product references out of newly copied documentation and comments.
- Left out newly collected gameday-tweet web pages that the credential scan flagged.

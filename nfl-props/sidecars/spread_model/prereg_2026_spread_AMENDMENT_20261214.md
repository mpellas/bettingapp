# Amendment 1 to prereg_2026_spread_PUBLISHED_20261124.yaml

**Date:** Dec 14, 2026 (approved by yinzerduck, 7:44 PM PT)
**Status:** recorded after the fact; the published prereg file is unchanged.

## What changed
`grade_shadow.py` is pinned in the published prereg (`pins:` block, line 55).

| | sha1 |
| --- | --- |
| Pinned (Nov 24) | `e5030de979ee712d9fdc8bfada679161b1b7c247` |
| Current (live) | `b3e6230e38a471f3348252f56785ad021540dec4` |

The live file was last modified Dec 13, 2026, 10:41 AM PT. Repo history shows the pinned bytes at commits 5a33c24e and 91f4b8d8, and the new bytes first at 2456eb75 (Dec 14 sync).

## The edit
Only `_load_ledger()` changed. After reading the ledger CSV, five timestamp columns
(`first_scored_utc`, `close_captured_utc`, `first_written_utc`, `updated_utc`,
`D_captured_utc`) are cast to `object` dtype. When every value in one of those columns
is NA, pandas loads it as float64 and then rejects the first ISO timestamp written to it.

## Effect on the preregistered method
None. The edit touches no model input, feature, edge floor, price rule, pick selection,
or grading rule. `common.py`, `model.py`, `dlines.py` and `models/frozen_config.json`
are unchanged and still match their pins.

## Process note
The edit was made without a same-day amendment, and the weekly reports since then said no
frozen hashes changed. `verify_freeze` checks only model, common and dlines, so the
mismatch was caught by the Dec 14 code audit (reviews/code-audit/AUDIT.md, open item 1),
not by automation. From this date, the pin of record for `grade_shadow.py` is
`b3e6230e38a471f3348252f56785ad021540dec4`.

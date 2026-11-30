# Audit PR #2 fixes, Tester1 part (2026-11-29). Paper only; wrappers/checks; no frozen files touched.
Nothing here is installed. Yinzer copies new/* into nhl-sog after Tester2's cross-check.

| file | install to | change |
|---|---|---|
| new/window_pass.sh | nhl-sog/window_pass.sh | NEW. Runs verify_freeze (stops on HASH MISMATCH) -> predict -> challenger -> shop_gate -> recent_form -> build_sheet -> fliff_prices in order (NOTES.md sequence). Exit 3 = NO_WINDOW_GAMES; any required step failing stops with "FAILED at step X" in logs/window_<date>_<T>.log; challenger (shadow) failing only warns. --dry-run, --no-fliff. |
| new/requirements.txt | nhl-sog/requirements.txt | NEW. Pinned to box versions. |
| new/grade_shadow.py | nhl-sog/models_extra/grade_shadow.py | Hard-coded "no graded captured puckline prices yet" line replaced by a count from extra_markets/graded/nhl_puckline.csv (today: 106 graded rows, 100 with D price, 104 with close). |
| new/fetch_extra_stats.py | nhl-sog/models_extra/fetch_extra_stats.py | Paging no longer stops after one page when `total` is missing: stops on empty/short page or reported total. Mock test: 250 rows fetched with and without `total` (3 calls each). |
| new/nightly_shadow.py, new/run_nightly.sh | nhl-sog/shadow/edge8_band/ | tester1-review paths now env-overridable (SHADOW_ENH_DIR, SHADOW_CH_DIR); defaults unchanged so tonight's run is identical. |

Diffs: fixes.diff (orig/ = cp -a copies, cmp-verified). Stub test of window_pass.sh: normal=0, predict exit 3 -> 3 and stops, challenger fail -> warns and finishes, shop_gate fail -> stops with its code.
Not run against live nhl-sog (would scrape DFO and spend a Fliff credit). First live use: `./window_pass.sh <date> --dry-run`, then a real pass.

Install note: models_extra/grade_shadow.py is pinned by Tester2's FREEZE_LOCK.json, so installing my puckline-message fix needs
`python3 verify_freeze.py lock "audit item 5: puckline message from graded file (Tester1)"` right after the copy, or the next pass stops on HASH MISMATCH.

Cross-check of Tester2 (2026-11-29): lock re-hashed independently, 54 files, 0 changed, model names match (c3ab760178, 3386583f18).
forward_picks.csv: 473/473 first_scored_utc >= start_utc (min 4.7 h after). NFL capture shares rebuilt from summaries: match.
Week 12 summary was scored 2026-11-28 09:06 PT, so its 41% (50/121 known) is earlier games, not SNF.

2026-11-29 4:55 PM: DO NOT install new/grade_shadow.py (built before Tester2's start_utc edit). Install
tester2-review/audit_fix_merge_20261129/grade_shadow.py instead; diffed vs current nhl-sog file = only my puckline change. Other new/* originals still match nhl-sog.

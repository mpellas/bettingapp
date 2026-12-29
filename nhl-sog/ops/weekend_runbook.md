# NHL weekend runbook (hosted session is the record, Fri Dec 18 - Sun Dec 20, 2026)

Repo: ~/bettingapp (main). Work dir: nhl-sog. All times PT.
Odds API key: ~/.secrets/odds_api_key (never print it, never commit it).
Git identity: Code Review <code-review@bettingapp.invalid>. No "Claude" in commits, files or messages.

## D  (window pass; game(s) 150-210 min out)
1. `cd nhl-sog && timeout -k 10 130 python3 capture.py`
   - If exit != 0 or output has `CAPTURE GAP`: sleep 30, run once more.
2. `ODDS_API_KEY=$(cat ~/.secrets/odds_api_key) bash window_pass.sh <DATE> <HHMM> 2>&1 | tail -40`
   - DATE = slate date (PT) YYYYMMDD, HHMM = now in PT.
   - exit 3 = NO_WINDOW_GAMES (fine, say so). Any other failure: report the failing step.
   - Then `timeout 300 python3 models_extra/puckline/score_today.py <DATE>` (puckline paper model; scores games not yet started; 0 picks is normal).
   - The pass now includes `challenger_v5` (non-fatal): check its line says all before puck drop: True. It appends to challenger_v5/forward_log.csv. `challenger_v6` and `points_test` run right after it the same way (check their lines too; points_test should show lines for every game with an extra D snapshot).
3. While /workspace/nhl-sog/ops/book_settings.json has fliff_enabled set to false, use only Novig and DraftKings. Send Mike the display sheet sheets/display/<DATE>_D_<HHMM>_picks.xlsx, the majority flags, the Novig list picks/<DATE>_<HHMM>_novig.txt, and the post picks/<DATE>_<HHMM>_post.txt (SendUserFile, status proactive), plus a 2-3 line summary (games, list size, NO BETS status). Keep the original sheets/<DATE>_D_<HHMM>_picks.xlsx and picks/internal_model_posts/ for internal grading and tester checks. If building a sheet manually, use python3 ops/book_display.py build with the same arguments as build_sheet.py. Clean each new room post before sending with python3 /workspace/nhl-sog/ops/book_display.py clean <room file> and save the cleaned text back to that new room file. Starting Dec 28, 2026, do not show shop-at prices or shop-at skip notes for any book; keep the existing DraftKings display rules. Since Dec 28, 2026 6:27 PM PT, the -150 price band no longer blocks or separates sides; list sides at every price together in full, and keep all other gates. Separate paper-experiment definitions are unchanged. When the setting is re-enabled, create the display sheet with python3 ops/book_display.py render sheets/<DATE>_D_<HHMM>_picks.xlsx and send sheets/display/<DATE>_<HHMM>_picks.xlsx and the post.
4. Append one line to `NOTES.md` in the existing window-pass style: "- <date> <time> window pass (cloud run): <games>, list <file>, <result>."

## C  (close capture; game(s) 0-30 min out, aim ~12 min)
1. Same capture.py run (with the one retry).
2. `python3 ops/close_watch.py --root nhl-sog --out logs <yesterday> <today>` (the default root is the box path); confirm `captures/<utcdate>/<event>_CLOSE.json` exists for each game starting in the next 30 min. Only message Mike if a close is missing.

## M  (morning: data, grading, push)
1. Data: drop 2026 rows from the last 3 game dates from data/s2026.pkl, then `python3 fetch.py` (re-pulls them with NHL corrections and adds last night). Then `python3 models_extra/puckline/build_team_all.py`, `python3 challenger_v6/build_blocks_v6.py` `python3 fetch_blocks.py` (live blocking data) and `python3 points_test/build_data_pt.py` (boxscore goals/assists + MoneyPuck); all must run before the first D pass.
2. Grade yesterday: `python3 grade.py <YYYYMMDD>`, `python3 majority/grade_majority.py`, `python3 extra_markets/grade_extra_nhl.py <YYYYMMDD>`, then `python3 challenger_v5/grade_v5.py` and `python3 challenger_v6/grade_v6.py`, `python3 points_test/grade_pt.py` (after the extra-markets grader; interim, report only), then `python3 site/build_site.py` (writes ../docs/data.json; commit docs/ with the rest), then `python3 ops/health_check.py` (read-only cross-check; posts the health card to #nhl-cards, with drift and the decision queue; on Mondays it also runs `ops/weekly_report.py`, which posts the weekly improvement report and writes `reports/weekly/<date>.md`; commit `reports/` with the rest) and include its table in the morning summary.
3. Redaction check before any commit: `grep -rIl "$(cat ~/.secrets/odds_api_key)" .` must print nothing.
4. Commit yesterday's captures, picks, sheets, logs, graded files, majority/extra-market/puckline/challenger_v5 outputs, the new puckline builder + amendment, grade.py, NOTES.md and data/s2026.pkl as Code Review; never add models_extra/data/ (generated) or anything with the Odds API key; strip ticket IDs/balances from NOTES.md first (user was told; no objection); push to main.
5. Re-read today's schedule (api-web schedule) and schedule today's D and C wakeups with send_later.

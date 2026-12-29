# NFL Sunday runbook (hosted session, week 15, Sun Dec 20 2026) — user said "run nfl and nhl today like normal"
Repo: nfl-props (also reachable as /workspace/nfl-props; .venv/bin/python -> python3, untracked).
Raw snapshot JSON for Dec 9-14 was unpacked from the repo's per-day archives; 16 week-15 capture rows from a Dec 14 10:05 AM PT
box pass have no raw files here, so snaplines/pregame run UNCHANGED through ops/run_available_captures.py, which hands
them a capture log limited to rows whose raw files exist (only those 16 old rows drop out; D/C for today's games unaffected).
Kickoffs (PT): 10:00 AM x8 (ATL@WSH BAL@PIT CIN@CAR CLE@NYG IND@TEN JAX@HOU MIA@GB NO@TB); 1:05 PM NYJ@ARI; 1:25 PM DAL@LAR, DEN@LV;
5:20 PM DET@MIN (SNF). MNF NE@KC Mon 5:15 PM (needs Monday D ~2:10 PM + C; not covered unless Mike says so).
D = last capture >= 3 h before kickoff. C = last capture in the 30 min before kickoff.

CAPTURE (free, ESPN only):
  cd nfl-props && timeout 300 python3 -m nflprops.snapshot --min-interval 2 --far-interval 9 --near-minutes 60 > /tmp/nfl_snap.json 2>>/tmp/nfl_snap.err; python3 -c "import json;d=json.load(open('/tmp/nfl_snap.json'));print('lines',d.get('total_lines_by_market'),'next kickoff min',d.get('next_kickoff_min'))"
  Retry once after 30 s on failure.

D-LOCK (after a slot's D capture; run AFTER the slot's kickoff-3h has passed so picks-only writes picks):
  CAPTURE; then
  python3 ops/run_available_captures.py snaplines 2026 15 | tail -20
  timeout 900 python3 ops/run_available_captures.py nflprops.pregame --season 2026 --week 15 | tail -6
  timeout 300 python3 sidecars/spread_model/grade_shadow.py --season 2026 --week 15 --picks-only | tail -2
  timeout 300 python3 sidecars/totals_model/grade_shadow.py --season 2026 --week 15 --picks-only | tail -2
  python3 ops/catchup.py --dry-run | tail -8      (every game of the slot must be COVERED)
  If the spread/totals step wrote new picks, tell Mike in 2-3 lines (paper only). Append a NOTES.md line.

C-WINDOW (inside the 30 min before kickoff): CAPTURE every ~5 min (sleep 280 between, each command < 10 min) until 2 min
  before the last kickoff of the slot; at least 2 captures inside the window. Alert Mike only if a game has no C.

PRICE-SHOP (Sunday 8:50 and 11:50 AM; Odds API credits; floor 250 enforced by find.py):
  cd props-finder && ODDS_API_KEY=$(cat ~/.secrets/odds_api_key) bash run_sunday.sh 5 40 2>&1 | sed "s/$(cat ~/.secrets/odds_api_key)/[key]/g" | tail -40
  Send Mike the final-call list (analysis/<date>/...list.md or the printed FINAL CALL). Never print the key.
  While /workspace/nhl-sog/ops/book_settings.json has fliff_enabled set to false, recommend and show only Novig and DraftKings. Starting Dec 28, 2026, do not show shop-at prices or shop-at skip notes for any book; keep the existing DraftKings display rules. Since Dec 28, 2026 6:27 PM PT, the -150 price band no longer blocks or separates sides; list sides at every price together in full, and keep all other gates. Separate paper-experiment definitions are unchanged. Clean new lists and room posts with python3 /workspace/nhl-sog/ops/book_display.py clean <file> before sending. Leave historical lists unchanged.

END OF DAY: nothing to grade tonight (track week 15 runs Tuesday after MNF). Commit NFL captures/lines/predictions with the
  Monday morning push (never data/secrets, never the key).

MONDAY PUSH NOTE (for the Dec 21 final morning step):
- nfl-props/data/snapshots: the repo stores raw snapshot JSON as per-day .tar.gz. Pack ONLY data/snapshots/2026-12-20/ into
  data/snapshots/2026-12-20.tar.gz (tar -czf 2026-12-20.tar.gz 2026-12-20, from inside data/snapshots), then remove the
  extracted folders 2026-12-08 .. 2026-12-14 and 2026-12-20 (the earlier ones are already in their tars). Commit the new tar,
  capture_log.jsonl, manifest_log.txt, data/lines/snap_2026_wk15_*.csv, data/predictions/2026_wk15/*, sidecars/*/shadow
  updates, props-finder analysis/raw from today, and NOTES.md. Never commit .venv/ or /workspace, data/secrets, or the key.
- MNF (NE@KC Mon 5:15 PM PT) is not captured unless Mike says so (D needs a capture at or before 2:15 PM Mon).

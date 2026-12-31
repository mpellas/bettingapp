# nfl-props NOTES

## 2026-10-24: single-week summaries labeled INTERIM (labeling only; prereg untouched)
- Rule: a single week never gets PASS/FAIL. PASS/FAIL comes only from the pooled `track final --weeks 5-18`.
- src/nflprops/track.py is hash-pinned in prereg_2026_wk5-18_PUBLISHED_20261005.yaml (line 19), so it is NOT edited.
  Instead scripts/label_interim.py post-processes data/track/<S>_wkWW.summary.json (label -> INTERIM, raw label kept in
  decision_this_week_only.label_raw_week_only). Scores unchanged (wk6 re-run: only scored_at/label_note differ).
- Run weeks with scripts/track_week.sh --season 2026 --week N (track week + relabel), including the week 7 run.
- Test: tests/test_label_interim.py.

## 2026-10-24: track.py hash check + scope sidecar
- No mismatch: the prereg's file_sha1 is plain sha1 of file bytes (sha1sum = 0b5414dc...); 9542b1a2... is the git blob id
  (sha1 of "blob <len>\0"+bytes) of the same bytes. track.py has no commits after de029ac and is clean vs HEAD.
- Re-scored wk5 and wk6 with track.py extracted from de029ac in /tmp/pinned_track: summaries, parquets, voids identical to
  the repo outputs after re-scoring in order wk5 -> wk6 (the stacker for wk6 fits on settled wk5, so order matters).
  wk5 committed output was stale (Oct 16: 229 scored, 24 pending); now 253 scored, 0 pending, 27 void.
- scripts/add_scope_inputs.py (run by scripts/track_week.sh): data/track/<S>_wkWW_scope.csv with public_proj,
  is_proj_starter, position, scope_reason per line, from each line's pred_file. Backfilled wk5, wk6.
- wk6 out of scope 105 (direct): projection < 20 yds 73 (rec 56, rush 17); QB rushing 28; QB not projected starter 3;
  1 unexplained (Omar Cooper Jr. rec 16.5, public_proj 26.3 in its pred file yet out of scope) - to check.
- Omar Cooper Jr. (wk6 rec 16.5, public_proj 26.3): out of scope by markets.universe_mask's p_n_prior >= 2 (only wk1 played before wk6). track.py reads in_model_universe from the pred file, so it was right; the sidecar lacked the prior-games rule. Fixed: n_prior_games column + reason (wk6: 4 lines). No in-scope line has < 2 prior games.

- 2026-11-08 narrow recovery requested by user (no major audit): refreshed 2026 raw player stats, snap counts, schedules and player mapping via existing data loader; data_version 4dc36557. All saved model-led shadow files already have graded markers. Sunday and prime-time reporting now require a separate 4+/7 majority list using full current-pass evidence, with team/game/side/line and exclusion reason, even with NO BETS. No retroactive picks or closing prices. Current-week pregame prediction freeze remains a separate forward-input blocker; no week8 substitution.

- 2026-11-08 5:30 PM PT narrow backfill complete: ran existing scripts/track_week.sh for week8 using saved pregame files and actual results; 271 lines scored, 21 void, 0 pending. Retained original scope exclusions and INTERIM single-week labeling. No new picks, no major audit, no model or gate edits.

## 2026-11-09 new evidence tests (Yinzer; display only; cross-check: Tester1)
sidecars/evidence/nfl_evidence.py: x_hit (hit rate at line, this season >=4 g AND last 10, vs fair_prob; band 5 pts; no price when price_assumed) and
x_books (other books in the same input: median line diff >= max(1.5, 2%) or consensus no-vig vs this price > 2 pts). add_evidence.py writes sig_x_*, why_x_*,
agrees_all_n, tests_all_n, evidence_all_summary; agrees_n unchanged. Backups *.bak_20261109. Tester2 adds plays/game and rest via EXTRA_SIGS + add_evidence xs dict.
Found: builder all_sides CSVs have no player_id/game_id, so add_evidence scores 0 rows on them (tested nov02 1613); live analysis_*_live_*.csv works.

## Nov 9, 2026 fixes to display-only extra tests (Yinzer)
- x_books: de-vigs the same book's two sides at the same line before comparing to fair_prob (+/-2 pts); line-lean when median lines differ by >= max(1.5, 2%); 0 with no two-sided price.
- add_evidence: maps missing player_id/game_id from nflverse names+team and games.csv; prints "MAJORITY LIST UNAVAILABLE" when 0 rows score. Week-8 Nov 2 all_sides test: 371 of 419 rows scored.
- Tester2's x_pace and x_rest cross-checked by Yinzer (rebuilt from pbp/games.csv; matched). Data flag: NYJ@CHI week 4 shows only 32 Jets offensive plays; Tester2 confirmed it is real (all four quarters, matches player stats), and it lowers CHI plays-faced by about 4.
- Denominator: 7 existing tests + hit, books, pace, rest = 11.

## 2026-11-09 week-9 pregame file (Yinzer)
Root cause of the missing week-9 predictions: a capture outage, then the pregame step never ran. Snapshots stopped after Thu Nov 5 6:59 PM PT; there were none Fri or Sat, and Sunday captures did not resume until 3:56 PM PT, after every Sunday D window and the morning price-shop. Thu close (JAX@BAL) and almost all Sunday closes were missed (only TB@CHI has C). D lines were rebuilt Sunday 10:00 PM PT (243 then, later 246) but `python -m nflprops.pregame --season 2026 --week 9` was not run, so the Sun 4:14 PM PT pass failed on a missing week-9 pregame CSV (week 8 was not substituted).

Today (no model/track edits, no --rescore, no Odds API or Fliff credits, no retroactive picks): backed up snap_2026_wk9_{D,C,pulled}.csv, pred_log.jsonl, and the 2026 nflverse cache (*.bak_y_20261109); refreshed nflverse (free). I ran the normal pregame command at 12:37 PM PT as a safety file: data/predictions/2026_wk09/pregame_20261109T203732Z.csv. The Mon/Thu night-game capture routine later wrote the official file at 2:03 PM PT: pregame_20261109T220323Z.csv (244 predictions, data_cutoff 2026-11-05, BUF@MIN D captured 2:02:52 PM PT). I did not generate a third file. add_evidence --dlines --week 9 --no-net reads that official file and scored 488 of 492 sides. The 4:10 PM PT prime-time pass should now find data/predictions/2026_wk09/ and use the newest CSV.

## 2026-11-15 extra markets raw grading (user-approved; data-only, paper; pinned capture files untouched)
- The pinned loop already saves every raw DK-via-ESPN propBets page, so capture needed NO change. DK via ESPN has no prices in
  2026 (targets only); Anytime TD has neither line nor price -> not gradable, skipped. No Odds API / Fliff used.
- sidecars/extra_markets/grade_extra_nfl.py: O/U result AT THE LINE (D = last capture <= kickoff-3h; close = last capture in the
  final 30 min; same as snaplines) vs ESPN summary boxscore; price blank, no units. Markets: receptions, rush_att, pass_cmp,
  pass_att, pass_td, pass_int, rush_rec_yds, pass_rush_yds, longest_rec, longest_rush, tackles_solo, tackle_assists,
  tackles_total, sacks, fg_made, xp_made, kicking_pts. Outputs sidecars/extra_markets/graded/nfl_<market>.csv + nfl_summary.csv.
  Initial run graded weeks 4-10 from already-saved pre-game captures (real captured lines, actual results; nothing invented).
- Hooked at the end of scripts/track_week.sh (--week N, ~10-20 s; original exit status kept; backup .bak_extra_20261115).

## 2026-11-22 game spread ATS (data-only, paper; pinned capture files untouched)
- The pinned loop already saves the DraftKings-via-ESPN game odds file (spread + moneyline + total, WITH American prices)
  alongside every propBets snapshot, so capture needed NO change and the snapshot loop was not restarted (SNF close still pending).
- sidecars/extra_markets/grade_extra_nfl.py now also writes nfl_spread.csv: both sides, D and close (same windows as snaplines),
  ATS cover/push/loss at the captured price, units included. Player extras (pass_att, pass_cmp, kicking_pts, etc.) unchanged;
  kicker points already come from ESPN boxscore totalKickingPoints (present). Backup: grade_extra_nfl.py.bak_spread_20261122
  and graded_bak_20261122/. Still hooked only at the end of scripts/track_week.sh; no new routine.


- Clarification (Tester1, 2026-11-22): nfl_spread.csv grades BOTH sides of every game, so cover/loss are always
  symmetric and the units total is just the juice. It is raw ATS data, not a model result, and needs a side-picking
  spread model before the record means anything. See sidecars/extra_markets/NOTES.md.

## 2026-11-23 7:45 PM PT: weeks 9-11 scored on the frozen track (Yinzer; user asked in room to score tonight's lines)
- Backup first: /workspace/review_backups_20261123_track (data/track + extra graded). Ran existing scripts/track_week.sh for weeks 9, 10, 11
  (no model/track edits, no --rescore, nflverse cache from 1:59 PM PT today). Log: logs/track_wk9-11_20261123.log.
- wk9: 22 scored / 224 void (223 no pregame file before kickoff, the Nov 9 outage). wk10: 42 scored / 197 void (185 no closing C).
  wk11: 64 scored / 184 void (155 no closing C from the Nov 22 missed passes, 22 JAX@NYG kickoff_moved) / 23 pending (MNF CIN@WAS).
- In-scope hit_main: wk9 5/12, wk10 9/27, wk11 22/41 so far; pooled wk5-11 398/744 = 53.5%.
- One-off routine nfl-settle-mnf-cin-wsh-on-the-frozen-track-nov-2 (Tue Nov 24 ~9 AM PT) refreshes nflverse and reruns week 11 to settle MNF.
- 7:47 PM PT cross-check (Tester1, rebuilt from raw D/C + pred files + nflverse; tester1-review/xcheck_track_wk9_11_20261123/): all 756 wk9-11 lines match.
  JAX@NYG wk11: kickoff never moved (ESPN final + nflverse = 1:25 PM PT; D file kickoff_at_capture says 10:00 AM PT). The 22 lines' true reason is
  "no closing snapshot C" (last capture 12:39 PM PT, 46 min out), not kickoff_moved. Counts unchanged; label left as-is (track.py is pinned).

## 2026-11-24 NFL spread paper sidecar (Yinzer; scoped then approved)

- New sidecar `sidecars/spread_model/`, frozen as `nfl_spread_power_rating_v1` in
  `prereg_2026_spread_PUBLISHED_20261124.yaml`. Config sha1
  `a40512f3393f8dc7de4f91d7314a5529a388d3a9`. Paper only. Off the real card until
  ~100 forward in-band decided sides. Official paper starts 2026 week 12.
- Model: leak-free Massey power rating (prior weeks only; leakage test passed),
  5-pt edge floor, band only at −150, ATS at the captured DK D price, push = 0u,
  stale D skipped unless it falls in [kickoff-12h, kickoff-3h]. No Odds API, no
  invented prices, no edits to track.py / predict.py / the yards prereg / SOG.
- Walk-forward at nflverse closes (units only where both odds exist):
  2010-2022 860-826-36, +5.94u, 51.01% vs 50.84% BE; 2023-2025 OOS 218-237-9,
  −36.52u, 47.91% vs 52.13% BE; 2010-2025 1078-1063-45, −30.59u. Research 2026
  weeks 4-11 at captured DK D (not card picks): official (stale skipped) 9-27-1,
  −18.55u on 37. The holdout does not show a durable edge; stays off the card.
- Hook: trailing step on `scripts/track_week.sh` (backup
  `scripts/track_week.sh.bak_spread_model_20261124`). `timeout` + `|| true` so a
  sidecar failure cannot break the yards track. Picks themselves are decided at
  D (kickoff-3h), not at Tuesday grading. Week 12 D is not locked yet (first
  lock is Wed Nov 25, 2:00 PM PT for GB at LA, 5:00 PM PT kickoff). A one-line
  `--picks-only` call should be added to an existing pregame capture pass after
  D locks; no new routine was created. See `sidecars/spread_model/README.md`.


## Nov 29, 2026: NFL capture stop-rule decision (user-approved)

The user approved continuing the NFL lists and nightly grading while capture is fixed. Weeks 9–11 are marked capture failures (missing closes or pregame files) and are excluded from any edge claims. Capture fixes are in progress (Tester2 adds a missing-pregame-file count to the capture check).

Confirmed from `data/track/2026_wk09.summary.json`, `data/track/2026_wk10.summary.json`, and `data/track/2026_wk11.summary.json` (`n_lines_D`, `voids_by_reason`, and `share_started_no_C_capture_failure`). The published prereg YAML was not edited.

- Week 9: 223 of 246 D lines (90.7%) voided for "no pregame prediction file created before kickoff" (224 voids total; 22 scored). The prereg kill rule counts only missing closes, so this week was never flagged even though 90.7% of lines were lost to the capture/pregame outage.
- Week 10: 185 of 239 D lines (77.4%) voided for "no closing snapshot C" (`share_started_no_C_capture_failure` = 0.774; 197 voids total; 42 scored).
- Week 11: 155 of 271 D lines (57.2%) voided for "no closing snapshot C" (`share_started_no_C_capture_failure` = 0.572; 184 voids total; 87 scored after MNF settled).

Weeks 10 and 11 each exceed the prereg kill criterion of 20% of lines voided for missing closes. Two such weeks mean "stop and fix capture." This entry records the user's decision to keep publishing lists and nightly grades while that fix is underway, and to keep weeks 9–11 out of any edge claims.

- Nov 29, 2026 5:14 PM PT: refreshed data/cache/schedules.parquet from nflverse nfldata games.csv (same 7,548 rows and columns; backup schedules.parquet.bak_20261129). The stale Nov 26 cache had wrong week 12 kickoffs (LV@CLE 1:00 PM ET vs actual 8:20 PM ET; TEN@JAX; NE@LAC), which made snaplines void LV@CLE lines as kickoff_moved (found by Tester2). Data cache only; no frozen file, price or close changed.

## Dec 15, 2026: void-rule correction (user approved Dec 15, 2026, "Apply them"; paper only)

- Rule: a side/row is VOID only when the game is missing from the player's ESPN athlete gamelog (did not play). A player who played but has no row in the stat table (kick returns only, defense, zero touches) grades normally with 0. Changed in sidecars/extra_markets/grade_extra_nfl.py (stat() now returns 0 for a played player with no row, including longest_rec/longest_rush; new played_in_gamelog() fallback for players absent from the box tables), sidecars/evidence/majority/grade_majority_nfl.py (played_per_gamelog), and props-finder/analysis/grade_shadow_modelled.py. Backups: /workspace/review_backups_20261215_voidfix/.
- Extra markets: VOID_dnp 309 -> 72 (237 rows settled at 0, all previously VOID_dnp; 181 were absent from the box tables but in the ESPN gamelog, 56 were in the box with no row for that stat; 219 settled under at D, 18 had no D line). No OK row changed; spread file identical. Travis Hunter (JAX), PIT @ JAX, longest_rec 9.5: VOID_dnp -> under at 0. Changed rows: sidecars/extra_markets/graded_corrections_20261215.csv.
- Majority ledger: Ridley (TEN) U14.5, Horton (SEA) O7.5, Darnold (SEA) rush O8.5 voids -> W, L, L; exactly 4 of 7 26-33, 3 void, -10.00u -> 27-35, 0 void, -11.10u; 5+ of 7 unchanged 11-16, -6.22u.
- Dobbins: data/track void "player's last team (DEN) is not in this game" is not a stale map file; pregame.py (frozen) takes the team from the player's last played game in nflverse player_stats, and Dobbins' last game before Dec 14 was for DEN. Not editable without editing frozen pregame.py, so the track was NOT changed (no track file rewritten; yards track pooled hit_main untouched). 14 such rows in weeks 5-14 are listed with ESPN actuals and raw over/under at D in reports/traded_player_voids_actuals_20261215.csv (Dobbins rush_yds 15.5, actual 47, raw OVER). Fix would need pregame.snapshot_rows to use the player's current team instead of the last played game's team.

## 2026-12-20 Sun week 15: cloud session runs NFL captures, pregame and paper picks (user: "run nfl and nhl today like normal")
- nflverse data refreshed (data_version e7d29721). Raw snapshot JSON for Dec 9-14 unpacked from the per-day archives; 16 week-15 capture rows (Dec 14 10:05 AM PT box pass) have no raw files here, so snaplines/pregame run unchanged via a wrapper that hands them a capture log limited to rows with raw files (affects only those old rows, not D/C for today).
- 6:31 AM PT capture: 267 lines (26 pass, 79 rush, 162 rec). Pregame file pregame_20261220T143442Z (283 D lines) written at 6:34 AM as a floor; the official one follows the 6:55 D capture.
- Schedule: D 6:55 / 10:02 / 10:22 / 2:15, C windows before 10:00, 1:05-1:25 and 5:20, price-shop 8:50 and 11:50 (Odds API, floor 250). MNF (NE@KC) not covered unless asked.
- 2026-12-20 6:55 AM PT D capture (267 lines); 7:01 AM D-LOCK for the eight 10:00 AM games: D = 6:55:23 capture for all 8, pregame_20261220T150137Z, spread model 5 new paper picks, totals 0; catchup 0 missed.
- 2026-12-20 8:51 AM PT NFL price-shop pass (cloud run) for the 10:00 AM games: 35 candidates analyzed, final list 0 (no blended EV>0).
- 2026-12-20 NFL C window for the 10:00 AM games: captures 9:42, 9:47, 9:52, 9:57 AM PT (all inside the 30-min window).
- 2026-12-20 10:02 AM PT capture (D for NYJ@ARI 1:05 PM): 102 lines.
- 2026-12-20 10:22 AM PT D capture; 10:26 AM D-LOCK for NYJ@ARI (D 10:02), DAL@LAR and DEN@LV (D 10:22): pregame_20261220T182641Z, spread model 2 new paper picks, totals 0; catchup 0 missed.
- 2026-12-20 11:51 AM PT NFL price-shop pass (cloud run) for the 1:05/1:25 PM games: 11 candidates, final list 0; 9 credits, 262 left.
- 2026-12-20 NFL C window for 1:05/1:25 games: captures 12:40, 12:45, 12:50, 12:56, 1:02, 1:07, 1:12, 1:17, 1:22 PM PT.
- 2026-12-20 2:15 PM PT D capture; 2:21 PM D-LOCK for DET@MIN (D 2:15): pregame_20261220T222133Z, spread 1 new paper pick, totals 0; catchup 0 missed.
- 2026-12-20 SNF C window: captures 4:52, 4:57, 5:02, 5:07, 5:12 PM PT. Nothing to grade tonight (track week 15 runs after MNF).

## 2026-12-31 NFL paper grading fixes (user approved Dec 31, 2026)
Paper only. No live gates, models, or frozen files changed. No Odds API credits.

- Snap-count check added for future grading: sidecars/grading_fixes/snap_participation.py, called from sidecars/extra_markets/grade_extra_nfl.py, sidecars/evidence/majority/grade_majority_nfl.py, and /workspace/props-finder/analysis/grade_shadow_modelled.py. An offensive prop is void by this check ONLY when nflverse snap counts show 0 snaps of every kind (offense, defense and special teams). Unknown snap lookups keep the existing grade. This 0-total-snap void affects future rows only; no past row had 0 total snaps.
- Special-teams-only and defense-only players stay graded normally, per the rule approved Dec 15, 2026: a side is void only when the game is missing from the player's ESPN gamelog; a player who played but has no stat row (kick returns only, defense, zero touches) grades normally at 0. The special-teams-only rows briefly changed to void earlier today were restored to their prior graded results.
- Max Hurleman: Dec 14 shadow OVER 7.5 reception yards stays a loss at 0 (he had 8 offensive snaps). Week 12 track rec_yds 0.5 stays settled at 0.
- J.K. Dobbins week 14 rush_yds 15.5 stays void. The void comes from frozen pregame.py using his last played team (DEN). He played for JAX and gained 47 yards; the row is out of scope and has no model side.
- Travis Hunter: unchanged; his existing ledger grades are as before.
- Corrections: sidecars/grading_fixes/corrections_20261231.csv. Backups use suffix .bak_20261231_nflfix.

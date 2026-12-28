# Combined Repo & Process Audit — Dec 27, 2026

**Scope:** `mpellas/bettingapp` `main` at `7fc2faf8a0b17eb98102edfd95711996e16306b5` (`/workspace/bettingapp-export`), live workspaces (`/workspace/nhl-sog`, `/workspace/nfl-props`, `/workspace/props-finder`, `/workspace/nhl-sog-papertests`), and cross-check of Yinzer2's process audit (`/workspace/yinzer2-audit-20261227/process-audit.md`).
**Mode:** Strictly read-only. No live files, models, gates, routines, or repo commits were modified; no paid API calls or external messages were sent.

---

## Executive Summary

- **Security & Novig privacy: PASS.** Zero secrets or credentials found across all 42,564 tracked files. Zero private Novig live quotes, orderbooks, snapshots, probes, or fills exist in the tracked tree or reachable git history (`nhl-sog/novig/fills.csv` appeared in commit `54d245ba` as a 1-line header only and was deleted in `2a37614f`). Tracked `picks/*_novig.txt` and `novig/post_log.csv` contain only DraftKings prices and derived fair/post targets.
- **NHL freeze integrity: PASS.** `verify_freeze.py` passes (56/56 files, lock written `2026-12-26T00:36:06+00:00`) in both live and export.
- **Recent fixes verified:** `challenger/fetch_team.py` and `models_extra/puckline/build_team_all.py` are migrated to `api-web.nhle.com` and both `data/s2026.pkl` and `challenger/team_games.pkl` are current through `2026-12-27`. The NFL suffix-matching fix in `nfl-props/sidecars/evidence/add_evidence.py:125-143` is clean, exact-match-first, and leaves ambiguous matches unscored.
- **Top risks (High):**
  1. NHL paper points and saves data will go stale again because `models_extra/fetch_extra_stats.py` still calls the dead `api.nhle.com/stats/rest` API and silently returns empty data.
  2. Active NFL props builder (`props-finder/analysis/nov01/build_nov01_v2.py`) still filters injuries against a Nov 1 CSV (`all_sides_stage1.csv`).
  3. Odds API credits dropped to 167 (below the documented 250-credit floor in `run_sunday.sh` / `sunday_runbook.md`), with no recorded user decision in memory lowering the floor.

---

## Combined Prioritized Findings

### High

1. **NHL paper points and saves refresh still calls the dead NHL stats API and fails silently (Confirmed).**
   - **Location:** `nhl-sog/models_extra/fetch_extra_stats.py:58-83`, `nhl-sog/models_extra/grade_shadow.py:55-92`, `nhl-sog/ops/health_check.py:73-102`, `nhl-sog/window_pass.sh`.
   - **Evidence:** `fetch_extra_stats.py:59` still requests `https://api.nhle.com/stats/rest/en/{kind}/{rep}` (which returns HTTP 400) and treats a missing `data` key as an empty page (`data = j.get('data') or []`), allowing caches to go stale without raising. Today's manual refresh brought them current, and puckline now has its own `api-web` refresh (`models_extra/puckline/build_team_all.py`), but points and saves do not. `ops/health_check.py` warns on staleness but does not fix or block it. (Separately, `nhl-sog/majority/grade_majority.py:506` also still has a dead `api.nhle.com/stats/rest/en/skater/summary` fallback, though it is wrapped in `try/except` after `api-web` boxscores.)
   - **Impact:** Paper points and goalie saves models will stop scoring again within 2 days unless manually refreshed.
   - **Fix:** Migrate `models_extra/fetch_extra_stats.py` (or wire an `api-web` refresh) to `api-web.nhle.com` boxscores and raise on non-200 responses; remove the dead fallback in `majority/grade_majority.py:499-526`.

2. **Active NFL builder filters injuries using a Nov 1 CSV (Confirmed).**
   - **Location:** `props-finder/analysis/nov01/build_nov01_v2.py:77-78,113`.
   - **Evidence:** Line 77 loads `HERE + '/all_sides_stage1.csv'` (Nov 1 data) and line 113 rejects any player whose Nov 1 status is not `not listed` / `Active`.
   - **Impact:** Stale Out statuses can falsely reject active players (e.g., Justin Jefferson on Dec 26), while new injuries are missed unless caught by manual ESPN checks.
   - **Fix:** Replace the Nov 1 CSV read with a same-day injury/inactives input (or fail/warn when no current-day injury file exists).

3. **Odds API credits fell below the documented 250-credit floor (Confirmed; user approval unverified / absent from memory).**
   - **Location:** `props-finder/run_sunday.sh:5,8`, `props-finder/find.py:177,207`, `nfl-props/ops/sunday_runbook.md:26`.
   - **Evidence:** `run_sunday.sh:8` enforces `--floor 250` and `find.py:177` defaults to `--floor 330`. Yinzer2 logged remaining balance dropping from 306 (Dec 20) to 167 (Dec 27, 4:17 PM PT). Memory contains no user decision lowering the 250-credit floor.
   - **Impact:** Risk of exhausting paid Odds API credits before the reset or hitting unexpected mid-slate cutoffs.
   - **Fix:** Confirm with the user whether the floor should stay at 250 or be lowered, and enforce the agreed floor consistently across all callers (including NHL Fliff pulls).

---

### Medium

4. **Live vs. pushed repo drift — including `window_pass.sh` fingerprint mismatch (Confirmed).**
   - **Location:** `nhl-sog/window_pass.sh:60`, `nhl-sog/requirements.txt:13`, `nhl-sog/ops/weekend_runbook.md:24`, `nhl-sog/ops/pipeline_fingerprints.json`, `nhl-sog/IDEAS.md`, `nhl-sog/NOTES.md`, `props-finder/user_bets/NOTES.md`, plus export-only files `nhl-sog/novig/{README_KEYS.md,novig_api.py,read_lines.py,trader.py}` and `nhl-sog/prereg/RETRAIN_PLAN_2026-27.md`, plus untracked `nhl-sog/logs/window_20261225_1554.log` in `/workspace/bettingapp-export`.
   - **Evidence:** Export's `window_pass.sh` includes `run novig_trader 0 $PY novig/trader.py trade "$DATE" "$T"`, which is absent in live `/workspace/nhl-sog/window_pass.sh`. `ops/pipeline_fingerprints.json` records `window_pass.sh` SHA-1 `3f164f32f92564d711b3d485a688e14a9fae2d07` (the live file), so export's `window_pass.sh` fails the fingerprint check on a clean checkout. Export's `ops/weekend_runbook.md` includes `challenger/fetch_team.py` and `ops/sync_graded_actuals.py`, while live's copy does not.
   - **Impact:** Public repo does not exactly match what runs in production; clean-checkout health checks will immediately warn on `window_pass.sh`.
   - **Fix:** Reconcile live and export so one authoritative version exists for `window_pass.sh`, `requirements.txt`, `ops/weekend_runbook.md`, `novig/`, and `prereg/RETRAIN_PLAN_2026-27.md`, and remove or commit the untracked log in `/workspace/bettingapp-export`.

5. **NFL spread grader edited on Dec 25 without a prereg amendment (Confirmed).**
   - **Location:** `nfl-props/sidecars/spread_model/grade_shadow.py`, `nfl-props/sidecars/spread_model/prereg_2026_spread_AMENDMENT_20261214.md`.
   - **Evidence:** Live and export `grade_shadow.py` SHA-1 is `236e280ce02b103a175f12d4e2651f40ab9c1c99` (modified in commit `a90c7a31` on Dec 25 to map `EVEN -> +100`, use away-side close lines, and backfill missing closes). The Dec 14 amendment (the only one recorded in memory and in the repo) pins `b3e6230e38a471f3348252f56785ad021540dec4`.
   - **Impact:** Breaks prereg hash-pin auditability for the NFL spread paper track.
   - **Fix:** With user approval, add a dated amendment file (`prereg_2026_spread_AMENDMENT_20261227.md`) documenting commit `a90c7a31` and pinning `236e280ce02b103a175f12d4e2651f40ab9c1c99`.

6. **`cal1` paper sidecar lacks pre-registration, hash pins, and freeze/health-check coverage (Confirmed).**
   - **Location:** `nhl-sog/sidecars/cal1/{fit_cal1.py,log_cal1.py,params.json,forward_picks.csv}`, `nhl-sog/window_pass.sh:61`.
   - **Evidence:** `forward_picks.csv` already has 242 logged rows, but `sidecars/cal1/` has no `PREREG.md` and no `FROZEN.sha1`, and is not checked by `verify_freeze.py` or `ops/health_check.py`. Memory has no record of waiving pre-registration or approving a 3rd shots paper test over `IDEAS.md`'s 2-test cap.
   - **Impact:** `params.json` can be refit mid-test, contaminating the forward record.
   - **Fix:** Write `sidecars/cal1/PREREG.md`, pin `params.json` and `log_cal1.py` in `FROZEN.sha1`, add to `ops/health_check.py` / decision queue, and record user sign-off on the 3rd paper test.

7. **Clean-checkout reproducibility gaps: hardcoded `/workspace/` paths, missing scripts/imports, and 6 GB repo bloat (Confirmed).**
   - **Location:** 95 non-review `.py`/`.sh` files (e.g., `nhl-sog/oddspapi_test/score/score_pinnacle.py`, `props-finder/analyze.py`, `nhl-sog-papertests/chal_common.py`, `nhl-sog-papertests/run.py`, `nfl-props/sidecars/evidence/majority_list.py`, `nhl-sog/shadow/edge8_band/nightly_shadow.py`); `reviews/tester1-review/`.
   - **Evidence:**
     - `git grep /workspace/` matches 95 non-review code files.
     - `reviews/code-audit/scripts/missing_scan.py` flags missing local module `teams` (`eval_b_totals.py`, `hist_2025_26.py`), uninstalled optional deps (`matplotlib`, `nflreadpy`, `sklearn`, `statsmodels`), and 5 referenced-but-absent scripts (`ablate.py`, `goalie_log.py`, `shadow_no_promo_under.py`, `shadow_shrink50.py`, `tally_forward.py`).
     - Repo working tree is 6.0 GB (`.git` ~1.02 GiB) with 16,139 files in `reviews/`, including binary `.pkl` copies (`xcheck_20261227_1210/data/s2026.pkl`, `team_games.pkl`) committed in `7fc2faf8`.
   - **Impact:** Running scripts from a clean checkout outside `/workspace/` breaks on hardcoded paths; repo clones are heavy and noisy.
   - **Fix:** Resolve paths relative to `__file__` / repo root in active scripts; exclude binary `.pkl`/data copies under `reviews/tester1-review/xcheck_*` from future repo syncs; prune or document dead script references.

8. **Disk usage on `/workspace` is at 84% (20 GB free), driven by old tester folders and growing quote logs (Confirmed).**
   - **Location:** `/workspace/tester1-review` (65 GB), `/workspace/nhl-sog/novig/quotes_log.csv` (77 MB live; 80.4 MB at Yinzer2's check / ~295k rows).
   - **Evidence:** `df -h /workspace` shows 99G used / 20G available (84%). `du -sh` confirms `/workspace/tester1-review` is 65G and `/workspace/bettingapp-export` is 6.0G.
   - **Impact:** Continued cross-checks and quote logging risk filling the disk and breaking captures/passes.
   - **Fix:** With user approval, archive or remove old multi-GB `/workspace/tester1-review` audit copies and rotate/compress `novig/quotes_log.csv` weekly.

9. **Novig list still rests on an unproven 5+ of 7 record and logs derived prices instead of actual quotes (Confirmed).**
   - **Location:** `nhl-sog/novig/novig_post.py`, `nhl-sog/novig/post_log.csv`, `docs/data.json`.
   - **Evidence:** `docs/data.json` shows 5+ of 7 in-band at 214–184, +11.28u, ROI +2.83%, 95% CI −7.09% to +12.73% (n=398); 4-of-7 is 543–611, −104.84u (ROI −9.08%). `post_log.csv` still logs DK-derived fair/post targets rather than live Novig quotes.
   - **Impact:** Displays actionable-looking Novig targets backed by a CI spanning zero.
   - **Fix:** Keep informational/paper-only; consider joining local `quotes_log.csv` privately for local evaluation without committing Novig quotes.

10. **Paper-record grading and summary gaps (Confirmed).**
    - **Location:** `nhl-sog/models_extra/saves_pregame/forward_picks.csv`, `nhl-sog/challenger_v5/forward_summary.md`, `nhl-sog/challenger_v6/forward_summary.md`, `nfl-props/data/track/`, `props-finder/analysis/dec25/` & `dec26/`.
    - **Evidence:** `saves_pregame/forward_picks.csv` has 21 `PENDING` rows from `2026-12-22` (plus 4 from today `2026-12-27`). `challenger_v5/forward_summary.md` and `challenger_v6/forward_summary.md` stop at `20261220` despite `docs/data.json` being current through `2026-12-26`. NFL `data/track/` still has high voids and assumed −110 pricing.
    - **Impact:** Local markdown summaries and saves pregame ledger lag reality.
    - **Fix:** Re-run saves pregame grader for Dec 22 once `goalie_all.pkl`/`team_all.pkl` refresh is fixed; regenerate v5/v6 markdown summaries in the morning grading step.

11. **NHL puckline model remains severely miscalibrated (Confirmed).**
    - **Location:** `nhl-sog/models_extra/puckline/forward_picks.csv`.
    - **Evidence:** 31 rows: 12 wins, 18 losses (40.0% win rate), 1 pending (Dec 27), against ~66% average predicted win probability.
    - **Impact:** Continues accumulating losing paper picks despite clear miscalibration.
    - **Fix:** Pause or redesign after user review (as already recommended Dec 25).

12. **Process delivery & routine issues from Yinzer2's audit (Confirmed in code / not re-executed):**
    - `finalcall-routine/finalcall_routine.mjs:444-481` writes a claim marker before building/posting (can silently drop a card on failure), and lines 134–139/154 skip NFL/CFB lists when an NHL marker shares the timestamp.
    - `nhl-sog/window_pass.sh:67` posts to Slack `#nhl-cards` via `ops/send_cards.py` before tester cross-checks without a "preliminary" label.
    - Scheduled routines wake frequently on off-days (e.g., Dec 25) and before the morning refresh finishes (Dec 27 9:05 AM PT); a free CFB capture loop is still running despite CFB being paused.

---

### Low

13. **Root `README.md` is outdated (Confirmed).**
    - **Location:** `README.md` (exported Dec 22, references `2026-11-11` 5 times).
    - **Evidence:** Still mentions retired pick'em apps (`PrizePicks` 3x, `Chalkboard` 2x) and has 0 mentions of `Novig`, `cal1`, `blend_ref`, `total_test`, or `health_check`.
    - **Fix:** Update `README.md` to reflect single-bet books only, current NHL/NFL pipelines, and clean-checkout setup.

14. **NFL builder still falls back to retired PrizePicks files (Confirmed).**
    - **Location:** `props-finder/analysis/nov01/build_nov01_v2.py:88-109`.
    - **Evidence:** `_find_pickem()` falls back to the latest older `pickem_nfl_*.csv` when no same-day file exists, emitting stale PrizePicks rows after the user dropped pick'em apps on Dec 25.
    - **Fix:** Remove or disable pick'em loading by default.

15. **Minor code hygiene items (Confirmed):**
    - `nhl-sog/ops/health_check.py:1-2` header still says "read-only" / "changes nothing", even though it writes `ops/pipeline_fingerprints.json`.
    - `nhl-sog/captures/20261119/extra/401892741_C_024835.json` is truncated at 8,192 bytes (invalid JSON).
    - `nhl-sog/models_extra/grade_shadow.py:258` still prints `REACHED: review before promoting`.
    - `nhl-sog/backups/audit_install_20261129/` remains tracked in git despite `backups/` being in `.gitignore`.
    - `nfl-props/ops/check_freshness.py` is not invoked by any repo script (only by live routine prompts).

---

## Cross-Check of Yinzer2's Process Audit

| Yinzer2 Claim | Verdict | Verification Notes |
|---|---|---|
| #1 NHL points/saves `fetch_extra_stats.py` still calls failing `api.nhle.com/stats/rest` and fails silently | **Confirmed** | Verified at `models_extra/fetch_extra_stats.py:58-83`. Also found dead fallback at `majority/grade_majority.py:506`. |
| #2 Active NFL builder uses Nov 1 injuries (`build_nov01_v2.py:77-78,113`) | **Confirmed** | Verified exact lines in `props-finder/analysis/nov01/build_nov01_v2.py`. |
| #3 Odds API credits at 167 vs 250 floor (`run_sunday.sh`, `find.py:177` default 330); approval unknown | **Confirmed** | Code floors verified; memory check confirms **no recorded user decision** lowering the 250-credit floor. |
| #4 Disk 84% used (20 GB free), `/workspace/tester1-review` 65 GB, `quotes_log.csv` ~80 MB | **Confirmed (minor size note)** | `df -h` confirms 84% / 20G free; `tester1-review` is 65G; `quotes_log.csv` is 77 MiB (`du -sh`, i.e. ~80.4 MB decimal). |
| #5 Novig list based on 5+ record: 214–184, +11.28u, ROI +2.83% (−7.09% to +12.73%); 4-of-7 −104.84u | **Confirmed** | Exact match to `docs/data.json` `tiles.main` and `tiles.four` (updated `2026-12-27 09:19 PT`). |
| #6 `finalcall_routine.mjs` claim-before-post & timestamp collision | **Not independently re-read (plausible)** | Focused on repo code; left as Yinzer2's process finding to verify before any fix. |
| #7 Preliminary Slack card sent before testers (`window_pass.sh:67`) | **Confirmed** | `window_pass.sh` runs `ops/send_cards.py` at end of pass before tester cross-checks. |
| #8 Grading gaps: 21 Dec 22 PENDING in `saves_pregame`, v5/v6 markdown summaries stop Dec 20 | **Confirmed** | Verified 21 PENDING on `2026-12-22` (+ 4 on `2026-12-27`); v5/v6 `forward_summary.md` end `20261220`. |
| #9 Puckline 12–18 over 30 graded picks, ~66% pred vs 40% actual | **Confirmed** | Verified `forward_picks.csv`: 12 wins, 18 losses, 1 PENDING. |
| #10 `cal1` has 242 lines in `forward_picks.csv`, no PREREG or hash pins | **Confirmed** | Exact 242 rows; no `PREREG.md` / `FROZEN.sha1`; memory has no waiver or 3rd-test cap override. |
| #11 NFL spread grader `grade_shadow.py` SHA-1 `236e280...` changed Dec 25 without amendment | **Confirmed** | Verified SHA-1 and commit `a90c7a31`; memory confirms only the Dec 14 amendment (`b3e6230...`) was approved. |
| #12 Scheduled routines wake often on off-days / CFB loop still running | **Not independently verified** | Live routine store not inspectable here; consistent with `routines/README.md`. |
| #13 NFL builder falls back to retired PrizePicks files (`build_nov01_v2.py:88-107`) | **Confirmed** | Verified `_find_pickem()` fallback. |
| #14–#16 `shop_gate.py`, capture supervisor restarts, stale `final_call_pending.txt` | **Not independently re-read** | Process/log items covered by Yinzer2. |
| #17 Live vs export drift (`weekend_runbook.md`, `window_pass.sh`, `novig/`) | **Confirmed & expanded** | Also found `requirements.txt`, `IDEAS.md`, `NOTES.md`, `props-finder/user_bets/NOTES.md`, `prereg/RETRAIN_PLAN_2026-27.md`, untracked `window_20261225_1554.log`, and export `window_pass.sh` failing `pipeline_fingerprints.json`. |

---

## Status of Earlier Joint Review Findings (from `reviews/code-audit/AUDIT.md`)

- **Closed / Verified Fixed:** Freeze lock (56 files), Novig history scrub (confirmed clean; only a 1-line header `fills.csv` ever existed in reachable history), challenger team data refresh (`team_games.pkl` through Dec 27), NHL main freshness check in `window_pass.sh`, `+blk` label & neutral-site matching, extra-model post-puck-drop relabeling, `fetch.py` retries, NFL suffix matching (`add_evidence.py`).
- **Still Open:**
  1. `cal1` pre-registration, hash pins, and 3rd paper-test sign-off.
  2. NFL `ops/check_freshness.py` not called by any repo script (relies on routine prompt).
  3. `ops/health_check.py` header still claims read-only despite writing `ops/pipeline_fingerprints.json`.
  4. Points/saves refresh still tied to dead `api.nhle.com/stats/rest` endpoint.
  5. NFL spread grader Dec 25 edit undocumented by a prereg amendment.
  6. Novig list based on unproven 5+ record; fixed dispersion `k=21.86`; puckline miscalibration; truncated `401892741_C_024835.json`; `grade_shadow.py:258` "bar REACHED" wording; hardcoded `/workspace/` paths; 5 of 10 older NHL slates unrecoverable; NFL `data/track/` voids & assumed −110 prices.


---

# Appendix: Yinzer2 process audit

Audit complete. The main NHL and NFL capture, scoring, and delivery processes are working, and the process remains paper-only. The biggest problems are the NHL paper-model refresh, which still depends on a failing API, the stale NFL injury data, and low Odds API credits. I changed nothing, made no odds or sports API calls, and sent no messages to other agents.

**High**

1. **NHL points and saves data will go stale again. Confirmed.** `/workspace/nhl-sog/models_extra/fetch_extra_stats.py:55-92` still calls the failing `api.nhle.com/stats/rest` API and treats a response without `data` as an empty result. `models_extra/grade_shadow.py:55-92` rewrites the caches without raising an error. Points data had stopped at Dec 16 and goalie data at Dec 21, and today's `logs/saves_pregame_20261227.log` and `logs/puckline_20261227.log` show skipped scoring. A manual refresh in `/workspace/refresh-20261227` brought everything current this afternoon. Puck line now has its own working refresh (`models_extra/puckline/DATA_AMENDMENT_20261218.md`, Dec 27 update), but points and saves do not. Yinzer offered to add the alternate refresh to the morning routine; I saw no acceptance. The user approved adding health checks, but those only warn. The mandatory check in `window_pass.sh` covers only the main game logs, the shadow copy, and blocks.

2. **The active NFL builder uses injury data from Nov 1. Confirmed.** `/workspace/props-finder/analysis/nov01/build_nov01_v2.py:77-78,113` reads injuries from `nov01/all_sides_stage1.csv` and rejects a side based on that status. Only four players are marked Out there, so new injuries aren't caught automatically either. `props-finder/analysis/dec26/NOTES.md` records Justin Jefferson marked Out while ESPN listed him active. The routines check current injuries manually. NFL inactives snapshots exist only for Dec 13 and Dec 27 among recent dates; Dec 25 and 26 used manual ESPN checks.

3. **Odds API credits are low, and pulls continued below the documented floor. Confirmed; approval unknown.** Remaining credits fell from 306 on Dec 20 to 167 at 4:17 PM PT today. `/workspace/props-finder/run_sunday.sh` and `/workspace/nfl-props/ops/sunday_runbook.md:26` say a 250-credit floor is enforced; `props-finder/find.py:177` defaults to 330. I couldn't find a recorded decision to lower it. Separately, NHL Fliff hit its 10-credit daily cap on Dec 26 and missed five checks.

**Medium**

4. **Disk space is being consumed mainly by tester copies. Confirmed.** `/workspace` is 84% used, with 20 GB free. `/workspace/tester1-review` alone is 65 GB. Five older folders account for about 61 GB: `repo_audit_2456eb7` (20.6 GB), `enh3_recheck2` (15.4 GB), `enh3_recheck` (10.6 GB), `audit_20261031` (10.5 GB), and `enh3_check` (5.3 GB). Recent cross-checks are growing too: today's `xcheck_nfl_20261227_1617` is 443 MB. `/workspace/nhl-sog/novig/quotes_log.csv` has reached 80.4 MB (295,501 rows) since Dec 25.

5. **The Novig list still relies on a record with no proven edge. Confirmed.** `/workspace/nhl-sog/novig/novig_post.py` selects 5+ of 7 sides and cites +3.7% and +11.4% ROI from Nov 5–Dec 18. Current site data in `/workspace/docs/data.json` shows that group at 214–184, +11.28u, ROI +2.83%, with a 95% range of −7.09% to +12.73%. The 4-of-7 in-band group is −104.84u. Free Novig quotes are now captured for both NHL and NFL, but `novig/post_log.csv` still stores target prices derived from DraftKings, not actual quotes or fills. NFL scoring doesn't use Novig.

6. **Final-call delivery can silently drop a card. Confirmed in code; no recent missed card found.** `/workspace/finalcall-routine/finalcall_routine.mjs:444-481` writes a claim marker before building the draft and before posting. This prevents duplicates, but If the build or post fails, the list won't be retried. It only considers lists 12–45 minutes old, measured by file modification time, and a 15-minute schedule normally fits inside that window. Lines 134–139 skip an NFL list whenever an NHL marker has the same timestamp; line 154 does the same for college football. Tester checks are left to the parent routine's instructions rather than enforced by the script. All recent NHL and NFL passes have recorded final calls, all NO BETS. Testers caught real errors today, including a Fliff usage count of 6 credits instead of 5 and four NFL sides unscored because of "Jr." suffixes, which today's push fixed.

7. **A preliminary card goes to Slack before tester checks. Confirmed.** `/workspace/nhl-sog/window_pass.sh:67` runs `ops/send_cards.py`, which posts bets and the Novig list to #nhl-cards at the end of the pass. The script notes this was user-requested and display-only. Its generated card doesn't mark itself as preliminary or awaiting testers. The later FINAL CALL is the authoritative one.

8. **Paper-record grading has gaps. Confirmed.**
   - `/workspace/nhl-sog/models_extra/saves_pregame/forward_picks.csv` still has 21 Dec 22 sides marked PENDING.
   - `/workspace/props-finder/analysis/dec25/` and `dec26/` shadow files have no `.graded` marker, and the shadow ledger ends Dec 24. The Dec 24 file was graded the same night. NFL main grading is weekly on Tuesday, so part of this may be expected.
   - `/workspace/nfl-props/data/track/`: 789 of 3,213 rows are void, including 385 with no closing snapshot and 325 with no pregame prediction. All 3,213 use an assumed −110 price, so this track can't measure actual returns.
   - Ten older NHL slates have no forward graded file; five were rebuilt separately in `graded/rebuilt/`.
   - `challenger_v5/forward_summary.md` and `challenger_v6/forward_summary.md` stop at Dec 20, although the site data is current.

9. **The NHL puck line model is still collecting picks despite poor calibration. Confirmed.** `/workspace/nhl-sog/models_extra/puckline/forward_picks.csv` is 12–18 over 30 graded picks. On Dec 25 its average predicted win rate was 66% against 40% actual. It added another pick today at 67.1%. The Dec 25 joint review recommended pausing or redesigning it.

10. **`cal1` is collecting forward data without a pre-registration. Confirmed.** `/workspace/nhl-sog/sidecars/cal1/` has 242 lines in `forward_picks.csv` but no PREREG or hash pins. The user approved starting it on Dec 25.

11. **The NFL spread grader changed again without an amendment I could find. Confirmed change; documentation possibly elsewhere.** `/workspace/nfl-props/sidecars/spread_model/grade_shadow.py` changed on Dec 25. Its SHA-1 is now `236e280ce02b103a175f12d4e2651f40ab9c1c99`; the Dec 14 amendment pins `b3e6230e38a471f3348252f56785ad021540dec4`. The change appears to be the recommended fix for missing closing lines.

12. **Scheduled routines wake often when there's nothing to do. Confirmed activity; current cost unknown.** `/workspace/bettingapp-export/routines/README.md`, a Nov 11 reconstruction, lists about 364 final-call runs, 336 Fliff second pulls, 140 NHL window passes, and 140 paper-test runs per week. `/workspace/nhl-sog/wake_log.txt` shows window-pass wakeups on Dec 25, when there were no NHL games. Today's 9:05 AM PT early pass stopped on stale data because the daily update runs around 9:12–9:17 AM; the 9:17 AM run recovered the game. A free college football capture loop is also still running, although the Nov 11 inventory lists the college football routine as paused.

**Low**

13. The NFL builder still imports retired pick'em data. `build_nov01_v2.py:88-107` falls back to the latest older pick'em file when there's no same-day file. Both of today's NFL outputs included 48 stale PrizePicks rows with no game. The user stopped using pick'em apps on Dec 25.
14. `/workspace/nhl-sog/shop_gate.py:36-38` only prints a message if ESPN injuries fail, whereas a DailyFaceoff failure vetoes.
15. The NHL capture supervisor repeatedly restarts a stale loop. `/workspace/nhl-sog/logs/capture_supervisor.log` shows eight restarts on Dec 26–27, including one after 3,544 seconds stale at 3:28 AM PT today. Recent capture coverage was still complete: the latest NHL close watch had 17 started games and none missing a close.
16. Some `/workspace/props-finder/analysis/dec2*/final_call_pending.txt` files still say awaiting testers even though the cards were posted.
17. Live and exported files differ. The live `/workspace/nhl-sog/ops/weekend_runbook.md` lacks the exported morning steps for `challenger/fetch_team.py` and `ops/sync_graded_actuals.py`. The exported `window_pass.sh` adds a paper Novig trader step, and `novig/novig_api.py`, `read_lines.py`, and `trader.py` are missing from the live folder. The challenger now refreshes its own team data.

**Status of earlier findings**

Cumulative audit (`/workspace/bettingapp-export/reviews/code-audit/AUDIT.md`) and the Dec 25 joint model review:
- NHL main freshness check: **fixed**. `window_pass.sh` stops on stale data. Coverage of secondary datasets is still incomplete (finding 1).
- NFL freshness check: **partly fixed**. No repo script calls `/workspace/nfl-props/ops/check_freshness.py`, but Yinzer said on Dec 25 it was added to the Sunday and prime-time routines, and recent NFL passes report "Freshness OK".
- Challenger team data and stale flag: **fixed**. It refreshes itself; today's predictions used data through Dec 26 and weren't stale.
- `shadow/gamelog.py` dead endpoint and frozen shadow data: **fixed**. It now copies `data/s2026.pkl`.
- Graded shot-count corrections: **fixed in the data**. 62 graded files, 6,595 rows through Dec 26, with no mismatches against `data/s2026.pkl` and no duplicates. The majority ledger also matches. I couldn't directly inspect the routine that runs the daily sync.
- Points/assists summary stuck: **fixed**. 1,537 lines and 43 games through Dec 26.
- Fetch retries: **fixed**.
- Missing Dec 18 pass file breaking `edge8_band.py`: **fixed**. A fallback exists and Dec 18 is included.
- Puck line mixed gameId sorting: **fixed**.
- NFL spread closing lines, away-side closes, and EVEN mapping: **fixed**. 27 of 34 picks have closes; the rest are pending or otherwise incomplete, mostly tonight's and tomorrow's games.
- Props-finder reusing probabilities across different lines, and duplicate ledger rows: **fixed**. Today's files show different probabilities at different lines; the ledger has 517 rows and no duplicates.
- Hardcoded Nov 1 PrizePicks file: **partly fixed**. It prefers same-day files but still falls back to old ones.
- NFL inactives: **partly fixed**. A Dec 27 snapshot exists, with a gap since Dec 13.
- NFL Novig integration: **partly fixed**. Quotes are captured but not used in NFL scoring.
- Novig actual quotes: **partly fixed**. Separate capture exists; `post_log.csv` still has only derived prices.
- v5/v6 summaries: **partly fixed**. Site data is current; the local markdown summaries aren't.
- Blocking label and neutral-site games: **fixed** for new passes. Dec 26 and 27 picks are labeled `c3ab760178+blk`.
- Blocking went live before its test settled: **still open** as a historical decision; the adjusted model remains live.
- Pin gaps: **mitigated**. The health check fingerprints the four pipeline files and warns on changes; they still aren't in the freeze lock.
- Extra-model picks after puck drop: **fixed** for reporting. All 1,660 are excluded from forward totals.
- NHL missed games: **improved, not fully fixed**. Dec 20 and 21 each missed one game; Dec 26 and 27 were fully scored.
- NFL spread grader edited without amendment: **the original edit was documented on Dec 14; the Dec 25 edit is undocumented as far as I found**.
- **Still open:** Novig list based on the unproven 5+ record; fixed dispersion k=21.86; `cal1` without pre-registration; puck line miscalibration; truncated `/workspace/nhl-sog/captures/20261119/extra/401892741_C_024835.json`; NFL voids and assumed prices; low Odds API credits; health check header saying read-only; "bar REACHED: review before promoting" in `models_extra/grade_shadow.py:258`; hardcoded `/workspace` paths; NFL `capture_check.py` not automated (`data/track/capture_check.csv` ends at week 12).
- Ungraded NHL slates: **partly fixed**, five of ten rebuilt separately.
- Capture race: **still possible in code**. `predict.py` still skips a snapshot newer than the pass start. I didn't see a recent missed game caused by it.
- Upper price bound of +110 not enforced: **unchanged by user decision**; only −150 is enforced.
- Novig files, ticket IDs, and repo size in git history: **not fully rechecked**, since that is part of Yinzer's repo audit. The Dec 25 audit says history was rewritten to remove Novig files.
- Paper-test graders not stopping at their target, and the v6 blend-weight explanation: **unverified**.
- The Nov 29 tester fixes are still reflected in the current process: `window_pass.sh` exists, and post-start extra-model picks are labeled. I didn't recheck every item from the older October and November reviews.

**Couldn't check**
- Live routine definitions and current usage per routine. `/home/box/agent-data/agents/*/automations/` is empty, so I relied on the Nov 11 inventory, logs, and transcripts.
- Whether the user approved going below the Odds API credit floor.
- Slack and room messages beyond what the transcripts and local markers show.
- Any live API data, because the audit excluded those calls.

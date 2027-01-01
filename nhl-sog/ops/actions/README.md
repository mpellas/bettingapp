# NHL pipeline on GitHub Actions

Runs the NHL shots pipeline on GitHub's servers, with no box:
- line captures;
- window passes;
- the Slack card and the FINAL CALL;
- the morning data refresh and grading.

The repo is public, so Actions minutes are free.

## Schedule
| Workflow | When | What |
| --- | --- | --- |
| `NHL game day` (`.github/workflows/nhl-gameday.yml`) | Every hour at :07 (UTC) | Loops for up to about 5.7 h while a game starts within 5 h. Each round runs `capture.py`, `ops/close_watch.py`, then `window_pass.sh` when a D snapshot was taken. On a scored pass it also runs the saves paper model, champion leans and `final_call.py`. It commits after every round, about every 10 min (about 4 min near puck drop). When the next game is 5–9 h away it waits inside the job; when none is within 9 h it exits. |
| `NHL morning` (`.github/workflows/nhl-morning.yml`) | 4:23 AM PST / 5:23 AM PDT | `refresh_data.sh` (game logs with stat corrections, live copy, blocks, team games, puck line and points data, gap check). Then it grades yesterday (`grade.py`, majority, extra markets, v5, v6, points, `pick_rule_test`, `cal2`), rebuilds the site and runs the health check. Monday's health check also runs the weekly report. On Wednesdays it also writes the weekly drill (`status/drill_<date>.txt`, `research/kit/examples/weekly_drill.py`), which the Wednesday idea scout reports on. When it finishes it requests a game-day run and a cards-page rebuild. A scheduled start that GitHub fires after that day's run already finished skips itself. |

- Both workflows share one concurrency group, so they never overlap.
- An hourly run that arrives while a job is running waits, then starts right after.
- **GitHub skips many scheduled starts** (on Jan 1, 2027 the morning run never fired and the hourly one fired 3 times in 16 h), so the pipeline also starts itself:
  - **Chaining:** a game-day job requests the next run itself (`workflow_dispatch` with the job's token, `actions: write`) when it reaches its time budget with a game still ahead, or when waiting for the next game would run past the budget. The new run starts as soon as the current job ends. A job whose loop crashes after 30+ min requests one too (a job that hits GitHub's time limit is cancelled instead; the watchdog covers that). The morning job requests a game-day run when it finishes.
  - **Waiting:** when the next game is 5–9 h away, the job waits inside itself instead of exiting (except before 8 AM PT while that day's morning job hasn't run, so the morning job isn't stuck behind it).
  - **Watchdog:** a scheduled check outside GitHub at 5:41, 11:41 and 2:41 PT starts the morning job if it hasn't run that day, and the game-day job if a game is still ahead, but only when nothing is running (a kick push cancels a running job). Together with the waiting rule, the 5:41 check covers first games up to about 2:40 PM and the 11:41 check everything later.
- GitHub can start scheduled runs 5–15 min late. That's fine for passes (the D window is 60 min). Close captures repeat every ~4 min in the last 30 min before puck drop.

## Cards page (GitHub Pages)
- **https://mpellas.github.io/bettingapp/**: today's cards; each day has its own page under `d/<YYYYMMDD>.html`, linked at the bottom. Each pick shows the model-check call (the hourly alert's rules), the pass's self-check, both testers' findings and W/L once the game is final.
- Built by `ops/actions/cards_page.py` (stdlib only) and deployed by `.github/workflows/nhl-cards-page.yml` after each FINAL CALL and hourly while a game-day job runs, after the morning job, after tester pushes, and hourly as a backup.
- One-time setup: repo **Settings → Pages → Source: GitHub Actions**. Pages deploys only from main, so a run started by a push to the pipeline branch re-runs itself on main.
- Corrections: `ops/actions/status/notes_<YYYYMMDD>.txt` lines `HHMM: <note>` show under that pass; `HHMM pick: <FINAL CALL pick line>` adds a corrected pick.
- **Keep the workflow files on the pipeline branch the same as main's.** Runs started by a push to the pipeline branch (kicks, tester pushes) use that branch's copy, and the job's token can't update workflow files, so copy them over by hand after any change.

## Where things live
- **Code:** `main`.
- **State:** the pipeline's outputs (captures, picks, sheets, graded files, logs) live on the `pipeline` branch.
- **Pipeline code is copied from main each run.** `sync_code.sh` copies `main`'s code and pin files, so the pipeline always runs the current model and rules.
- **Not saved:**
  - Novig prices, which the member agreement bars from redistribution: `.gitignore`, plus `commit_state.sh` refuses them.
  - Secrets.
  - MoneyPuck raw data, which is kept in an Actions cache instead of git.
- **Logs:**
  - Every run is listed under the repo's **Actions** tab, with each step's output.
  - Each job also keeps a one-line-per-event log in `nhl-sog/ops/actions/status/<date>.txt`: source probe, captures, passes, FINAL CALLs and exits. Full data-refresh output goes to `status/refresh_<date>_<HHMM>.txt`.
  - Both are readable on the `pipeline` branch from a phone.

## Secrets (repo Settings → Secrets and variables → Actions)
| Secret | Needed for | Without it |
| --- | --- | --- |
| `SLACK_WEBHOOK_URL` | Posting cards, FINAL CALLs, health and weekly reports to #nhl-cards | Everything still runs and is saved; nothing is posted (shadow mode) |
| `ODDS_API_KEY` | `fliff_prices.py`, only while Fliff isn't paused (`ops/book_settings.json`) | Fliff prices are skipped (they are today: Fliff is paused) |

## Shadow mode (now) and going live
**Shadow:** no `SLACK_WEBHOOK_URL` secret. The pipeline runs and saves its cards on `pipeline` (`picks/<date>_<HHMM>_card.txt` and `_final_call.txt`), while Grok keeps posting from the box. Compare the two for a few days.

**Go live:**
1. Add the `SLACK_WEBHOOK_URL` secret (the same "NHL Cards" webhook the box uses).
2. Stop Grok's routine and capture loop, so cards aren't posted twice.
3. Optional, later: move the state to `main`:
   - set `STATE_BRANCH: main` and `ref: main` in both workflows;
   - drop the "use main's code" step;
   - merge `pipeline` into `main` once.

## Self-check on every pass (replaces the box's Tester1/Tester2 cross-check)
After each scored pass, `pass_audit.py` checks the pass before the FINAL CALL is written:
1. the model lock verified;
2. no step failed (a failed challenger is a FAIL, because it lowers every vote count);
3. every line has a challenger probability;
4. the D snapshots were 150–215 min before puck drop and taken before the pass;
5. the 7 votes match an independent rebuild (`research/kit/votes.py`, which matched 2,325 of 2,325 historical sides);
6. the shots card equals the card rule applied to the sheet;
7. no game was scored twice;
8. lineup sources (information only).

The result goes to `status/audit_<date>_<HHMM>.txt` and the status log. On a FAIL, the FINAL CALL becomes a **HOLD**: picks are shown but marked not bets until checked. The hourly phone alert reports both.

## Runner quirks (handled)
- **NHL API rate limits:** `api-web.nhle.com` answers HTTP 429 to bursts from GitHub's shared IPs. NHL-heavy steps run through `throttle.py`, which uses 2 threads and backs off and retries on 429/5xx, without editing the scripts.
- **DailyFaceoff blocks some runner requests** with a Cloudflare challenge (HTTP 403).
  - When it does, the captured lineups are missing and the gates use their last-game fallback (the box notes call this `last_game_fallback`).
  - The lineup vote is then 0. The Dec 29 vote audit found that vote adds no edge.
  - The status line counts missing lineups ("DailyFaceoff lineups missing x/y").
- **Data refresh is non-destructive:** `data/s2026.pkl` is backed up and restored if the re-pull fails or would lose rows. It runs at most once per job.
- **Manual start:** commit a change to `nhl-sog/ops/actions/kick_gameday.txt` (or `kick_morning.txt`) on the `pipeline` branch. That restarts the job with the latest code.

## Differences from the box routine
- **The FINAL CALL is scripted** (`final_call.py`) from the official card and posted right after it. The routine wrote it by hand, 10–20 min later.
- **A pass with nothing due posts nothing.** The routine posted "NO BETS - no games were due".
- **Novig decision-time quotes aren't kept**, since there's no safe place for them in a public repo. The Novig list (display only) is still built.
- **Missing-close alerts go to the run log.** They aren't relayed to Slack yet.

## Local test
```
cd nhl-sog
NO_COMMIT=1 MAX_MINUTES=1 python3 ops/actions/gameday.py   # one round, no commit
python3 ops/actions/final_call.py YYYYMMDD HHMM --dry-run   # print a FINAL CALL from an existing card
```

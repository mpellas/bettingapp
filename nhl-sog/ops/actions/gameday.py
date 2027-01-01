"""Game-day loop for GitHub Actions: replaces the box's capture loop, window-pass wakeups and close safety net.

Each iteration (run from nhl-sog/):
  1. capture.py (DraftKings lines via ESPN + DailyFaceoff lineups); one quick retry on failure or a CAPTURE GAP.
  2. ops/close_watch.py for yesterday and today (missing-close alerts).
  3. If a game had a D snapshot this round: window_pass.sh <today PT> <HHMM>. predict.py itself decides which games are
     due (exit 3 = nothing new), so calling it every round is safe and never re-scores a posted game.
     When a pass scores games: the saves paper model, champion leans and the FINAL CALL (ops/actions/final_call.py).
     A pass that stops on stale inputs triggers the data refresh once (refresh_data.sh) and is retried.
  4. Commit and push everything to the state branch (commit_state.sh).
Sleeps as capture.py asks (NEXT_SLEEP: 10 min normally, ~4 min near puck drop).
Job chaining (GitHub skips many scheduled starts, so the day does not depend on the hourly schedule):
  - next game 300-540 min away: wait inside this job until it is 300 min away (no restart needed), except before
    8 AM PT while today's morning job hasn't run (it would sit behind this job; it starts game day when it ends);
  - time budget (MAX_MINUTES, default 340) nearly used while a game is still ahead, or the wait would run past the
    budget: request the next run (workflow_dispatch with the job's token; it starts as soon as this job ends) and exit;
  - capture.py gave no schedule (crash): retry in 3 min rather than treating it as "no games" (exit after 10 such
    rounds in a row, about 30 min, so a broken capture can't chain runs all day);
  - no game ahead, or the next one is over 540 min away: exit. The morning job, the hourly schedule or the daily
    watchdog starts the next job.
Local test: NO_COMMIT=1 MAX_MINUTES=1 python3 ops/actions/gameday.py   (NO_COMMIT also skips the dispatch)
"""
import datetime as dt, os, re, subprocess, sys, time, zoneinfo

PT = zoneinfo.ZoneInfo('America/Los_Angeles')
NHL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = os.path.dirname(NHL)
MAX_MIN = float(os.environ.get('MAX_MINUTES', '340'))
IDLE_EXIT_MIN = 300
WAIT_MAX_MIN = 540   # next game 300-540 min away: wait in this job instead of exiting
T0 = time.time()
REFRESHED = False   # the data refresh runs at most once per job
BAD_ROUNDS = 0      # rounds in a row where capture.py printed no schedule line


STATUS_DIR = os.path.join(NHL, 'ops', 'actions', 'status')


def log(msg):
    print(f"[{dt.datetime.now(PT):%Y-%m-%d %H:%M:%S} PT] {msg}", flush=True)


def status(msg):
    """One line per event in ops/actions/status/<date PT>.txt (committed), so runs can be followed from the branch."""
    os.makedirs(STATUS_DIR, exist_ok=True); now = dt.datetime.now(PT)
    with open(os.path.join(STATUS_DIR, f'{now:%Y%m%d}.txt'), 'a') as f:
        f.write(f'{now:%H:%M:%S} {msg}\n')
    log('STATUS ' + msg)


def run(cmd, timeout=900, cwd=NHL):
    log('RUN ' + ' '.join(cmd))
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or '') + (p.stderr or '')
        rc = p.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = f'TIMEOUT after {timeout}s\n{e.stdout or ""}', 124
    keep = 400 if any('refresh_data' in c or 'probe' in c for c in cmd) else 25
    tail = '\n'.join(out.strip().splitlines()[-keep:])
    if tail:
        print(tail, flush=True)
    log(f'exit {rc}')
    return rc, out


def capture():
    rc, out = run(['timeout', '-k', '10', '130', sys.executable, 'capture.py'], timeout=150)
    if rc != 0 or 'CAPTURE GAP' in out:
        time.sleep(30)
        rc, out = run(['timeout', '-k', '10', '130', sys.executable, 'capture.py'], timeout=150)
    return rc, out


def refresh():
    """Data refresh; its full output is kept in ops/actions/status/refresh_<date>_<HHMM>.txt for review."""
    rc, out = run(['bash', 'ops/actions/refresh_data.sh'], timeout=3000)
    os.makedirs(STATUS_DIR, exist_ok=True); now = dt.datetime.now(PT)
    open(os.path.join(STATUS_DIR, f'refresh_{now:%Y%m%d_%H%M}.txt'), 'w').write(out)
    for l in out.splitlines():
        if l.startswith(('REFRESH:', 'WARN', 'OK:', 'STALE:')):
            status('refresh ' + l[:220])
    return rc, out


def window_pass(date, hhmm):
    rc, out = run(['bash', 'window_pass.sh', date, hhmm], timeout=1500)
    global REFRESHED
    if rc == 1 and 'STALE' in out and not REFRESHED:
        REFRESHED = True
        status('pass found stale inputs: running the data refresh once, then retrying')
        refresh()
        rc, out = run(['bash', 'window_pass.sh', date, hhmm], timeout=1500)
    return rc, out


def commit(msg):
    if os.environ.get('NO_COMMIT'):
        log(f'NO_COMMIT set; would commit: {msg}'); return
    run(['bash', os.path.join(NHL, 'ops', 'actions', 'commit_state.sh'), msg], timeout=300, cwd=REPO)


def next_step(nxt, used, sleep_s, known=True, morning_pending=False):
    """After a round: ('sleep', seconds), ('wait', minutes) = idle in this job until the next game is 300 min away,
    ('chain', why) = request the next run and exit, or ('exit', why). nxt = minutes to the next puck drop (None: none);
    known = capture.py printed its schedule line; morning_pending = before 8 AM PT and today's morning job hasn't run."""
    if not known:
        if BAD_ROUNDS >= 10:
            return 'exit', 'capture gave no schedule 10 rounds in a row'
        if used + 3 + 5 > MAX_MIN:
            return 'chain', 'capture gave no schedule at the end of the time budget'
        return 'sleep', 180
    if nxt is None:
        return 'exit', 'no upcoming games'
    if nxt > IDLE_EXIT_MIN:
        if nxt > WAIT_MAX_MIN:
            return 'exit', f'next game {nxt:.0f} min away (over {WAIT_MAX_MIN})'
        if morning_pending:
            return 'exit', f'next game {nxt:.0f} min away; the morning job runs first and starts game day when it ends'
        wait = nxt - IDLE_EXIT_MIN + 1
        if used + wait + 5 > MAX_MIN:
            return 'chain', f'next game {nxt:.0f} min away, past this job\'s budget'
        return 'wait', wait
    if used + sleep_s / 60 > MAX_MIN:
        return 'chain', f'time budget used ({used:.0f} min), next game in {nxt:.0f} min'
    return 'sleep', sleep_s


def dispatch(workflow, why, quiet=False):
    """Request a run of another workflow on main. A workflow_dispatch made with the job's token creates a run (a push
    made with it would not). quiet: log only a failure."""
    tok, repo = os.environ.get('GH_DISPATCH_TOKEN'), os.environ.get('GITHUB_REPOSITORY')
    if os.environ.get('NO_COMMIT') or not tok or not repo:
        if not quiet:
            status(f'{workflow} not requested ({why}; local test or no token)')
        return False
    import requests
    try:
        r = requests.post(f'https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches',
                          headers={'Authorization': f'Bearer {tok}', 'Accept': 'application/vnd.github+json',
                                   'X-GitHub-Api-Version': '2022-11-28'},
                          json={'ref': os.environ.get('DISPATCH_REF', 'main')}, timeout=30)
        ok = r.status_code == 204
        if not ok or not quiet:
            status(f'{workflow} requested ({why}): HTTP {r.status_code}' + ('' if ok else ' ' + r.text[:200]))
        return ok
    except Exception as e:
        status(f'{workflow} request failed ({why}): {e}'); return False


def dispatch_next(why):
    """Request the next game-day run; it waits in the nhl-pipeline concurrency group and starts when this job ends."""
    return dispatch('nhl-gameday.yml', why)


LAST_PAGE = 0.0   # when the cards page was last rebuilt (after each scored pass, else hourly)
ROUND_SCORED = []  # set when this round posted a FINAL CALL


def main():
    status(f"job start (run {os.environ.get('GITHUB_RUN_ID', 'local')}, budget {MAX_MIN:.0f} min)")
    prc, pout = run([sys.executable, 'ops/actions/probe.py'], timeout=300)
    for l in pout.strip().splitlines():
        status('probe ' + l[:220])
    rc, out = run([sys.executable, 'ops/check_freshness.py'], timeout=300)
    if rc != 0:
        status('inputs stale at job start: running the data refresh')
        refresh()
        rc, out = run([sys.executable, 'ops/check_freshness.py'], timeout=300)
        status('freshness after refresh: ' + (out.strip().splitlines() or ['?'])[-1][:200])
    global REFRESHED
    REFRESHED = True
    commit('pipeline - job start')
    while True:
        now = dt.datetime.now(PT); date, hhmm = now.strftime('%Y%m%d'), now.strftime('%H%M')
        rc, out = capture()
        saved = re.findall(r'^(?:saved|archived only \(main kept\)) captures/\d{8}/(\d+)_([DC])\.json (.+?) (\d+)min lines=(\d+)', out, re.M)
        dfo_bad = dfo_total = 0
        for eid, t, *_ in saved:
            try:
                import json, glob
                f = sorted(glob.glob(os.path.join(NHL, 'captures', '*', f'{eid}_{t}.json')))[-1]
                lu = json.load(open(f)).get('lineups', {})
                dfo_total += len(lu); dfo_bad += sum(1 for v in lu.values() if v.get('error'))
            except Exception:
                pass
        status(f"capture rc {rc}: " + ('; '.join(f'{n} {t} {m}m {l} lines' for _, t, n, m, l in saved) or 'no D/C games') +
               (f' | DailyFaceoff lineups missing {dfo_bad}/{dfo_total}' if dfo_bad else '') +
               (' | CAPTURE GAP' if 'CAPTURE GAP' in out else ''))
        y = (now - dt.timedelta(days=1)).strftime('%Y%m%d')
        run([sys.executable, 'ops/close_watch.py', '--root', NHL, '--out', 'logs', y, date], timeout=180)
        did = []
        if re.search(r'^(saved|archived only \(main kept\)) captures/\d{8}/\d+_D\.json', out, re.M):
            commit(f"pipeline - {date} {hhmm} PT capture")
            prc, pout = window_pass(date, hhmm)
            status(f'window pass {hhmm}: exit {prc}' + (' (nothing new)' if prc == 3 else ''))
            if prc != 3:   # keep the pass log (logs/ is git-ignored) and flag any non-fatal step that failed
                lf = os.path.join(NHL, 'logs', f'window_{date}_{hhmm}.log')
                if os.path.exists(lf):
                    txt = open(lf).read(); open(os.path.join(STATUS_DIR, f'window_{date}_{hhmm}.log.txt'), 'w').write(txt)
                    warns = re.findall(r'WARN step (\w+) exit (\d+)', txt)
                    if warns:
                        status('pass steps failed (non-fatal): ' + ', '.join(f'{n} (exit {c})' for n, c in warns))
            if prc == 0:
                did.append('pass')
                run([sys.executable, 'models_extra/saves_pregame/score_today.py', date], timeout=600)
                run([sys.executable, 'sidecars/champion_leans.py', f'{date}_{hhmm}'], timeout=300)
                arc, aout = run([sys.executable, 'ops/actions/pass_audit.py', date, hhmm], timeout=600)
                al = aout.strip().splitlines()
                head = next((l for l in al if l.startswith(('PASS', 'WARN', 'FAIL'))), 'FAIL pass audit did not run')
                bad = [l for l in al if l.startswith(('FAIL ', 'WARN ')) and 'pass audit' not in l]
                status('audit: ' + head.split(' pass audit')[0] + (' | ' + ' | '.join(b[5:].strip() for b in bad))[:500] if bad else 'audit: ' + head.split(' pass audit')[0])
                frc, fout = run([sys.executable, 'ops/actions/final_call.py', date, hhmm], timeout=120)
                status('final call: ' + ' / '.join(l.strip() for l in fout.splitlines() if l.strip() and not l.startswith('final_call'))[:600])
                ROUND_SCORED.append(True)
            elif prc != 3:
                did.append(f'pass failed {prc}')
        commit(f"pipeline - {date} {hhmm} PT round{' + ' + ', '.join(did) if did else ''}")
        global LAST_PAGE
        scored = bool(ROUND_SCORED); ROUND_SCORED.clear()
        if scored or time.time() - LAST_PAGE > 3600:   # rebuild the cards page after a FINAL CALL, else hourly
            if dispatch('nhl-cards-page.yml', 'cards page', quiet=True):
                LAST_PAGE = time.time()
        m = re.search(r'NEXT_SLEEP (\d+)', out); sleep = int(m.group(1)) if m else 180
        nxt = re.search(r'next puck drop in (-?\d+) min', out)
        nxt = float(nxt.group(1)) if nxt else None
        used = (time.time() - T0) / 60
        known = bool(re.search(r'NEXT_SLEEP \d+', out))
        global BAD_ROUNDS
        BAD_ROUNDS = 0 if known else BAD_ROUNDS + 1
        morning_pending = now.hour < 8 and not os.path.exists(os.path.join(STATUS_DIR, f'health_{date}.txt'))
        if not known:
            status('capture gave no schedule line; retrying in 3 min')
        act, arg = next_step(nxt, used, sleep, known, morning_pending)
        if act == 'exit':
            status(f'{arg}; exiting'); break
        if act == 'chain':
            dispatch_next(arg); status(f'{arg}; exiting, the next run takes over'); break
        if act == 'wait':
            status(f'next game {nxt:.0f} min away; waiting {arg:.0f} min in this job'); commit('pipeline - waiting')
            time.sleep(arg * 60); continue
        log(f'sleeping {arg}s' + (f' (next puck drop in {nxt:.0f} min)' if nxt is not None else ''))
        time.sleep(arg)


if __name__ == '__main__':
    main()

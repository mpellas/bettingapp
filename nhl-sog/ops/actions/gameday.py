"""Game-day loop for GitHub Actions: replaces the box's capture loop, window-pass wakeups and close safety net.

Each iteration (run from nhl-sog/):
  1. capture.py (DraftKings lines via ESPN + DailyFaceoff lineups); one quick retry on failure or a CAPTURE GAP.
  2. ops/close_watch.py for yesterday and today (missing-close alerts).
  3. If a game had a D snapshot this round: window_pass.sh <today PT> <HHMM>. predict.py itself decides which games are
     due (exit 3 = nothing new), so calling it every round is safe and never re-scores a posted game.
     When a pass scores games: the saves paper model, champion leans and the FINAL CALL (ops/actions/final_call.py).
     A pass that stops on stale inputs triggers the data refresh once (refresh_data.sh) and is retried.
  4. Commit and push everything to the state branch (commit_state.sh).
Sleeps as capture.py asks (NEXT_SLEEP: 10 min normally, ~4 min near puck drop). Exits when the job's time budget
(MAX_MINUTES, default 340) is nearly used, or when no game starts within 300 min; the hourly schedule starts the next job.
Local test: NO_COMMIT=1 MAX_MINUTES=1 python3 ops/actions/gameday.py
"""
import datetime as dt, os, re, subprocess, sys, time, zoneinfo

PT = zoneinfo.ZoneInfo('America/Los_Angeles')
NHL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = os.path.dirname(NHL)
MAX_MIN = float(os.environ.get('MAX_MINUTES', '340'))
IDLE_EXIT_MIN = 300
T0 = time.time()


def log(msg):
    print(f"[{dt.datetime.now(PT):%Y-%m-%d %H:%M:%S} PT] {msg}", flush=True)


def run(cmd, timeout=900, cwd=NHL):
    log('RUN ' + ' '.join(cmd))
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or '') + (p.stderr or '')
        rc = p.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = f'TIMEOUT after {timeout}s\n{e.stdout or ""}', 124
    tail = '\n'.join(out.strip().splitlines()[-25:])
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


def window_pass(date, hhmm):
    rc, out = run(['bash', 'window_pass.sh', date, hhmm], timeout=1500)
    if rc == 1 and 'STALE' in out:
        log('inputs stale: running the data refresh, then retrying the pass')
        run(['bash', 'ops/actions/refresh_data.sh'], timeout=3000)
        rc, out = run(['bash', 'window_pass.sh', date, hhmm], timeout=1500)
    return rc, out


def commit(msg):
    if os.environ.get('NO_COMMIT'):
        log(f'NO_COMMIT set; would commit: {msg}'); return
    run(['bash', os.path.join(NHL, 'ops', 'actions', 'commit_state.sh'), msg], timeout=300, cwd=REPO)


def main():
    while True:
        now = dt.datetime.now(PT); date, hhmm = now.strftime('%Y%m%d'), now.strftime('%H%M')
        rc, out = capture()
        y = (now - dt.timedelta(days=1)).strftime('%Y%m%d')
        run([sys.executable, 'ops/close_watch.py', '--root', NHL, '--out', 'logs', y, date], timeout=180)
        did = []
        if re.search(r'^(saved|archived only \(main kept\)) captures/\d{8}/\d+_D\.json', out, re.M):
            prc, pout = window_pass(date, hhmm)
            if prc == 0:
                did.append('pass')
                run([sys.executable, 'models_extra/saves_pregame/score_today.py', date], timeout=600)
                run([sys.executable, 'sidecars/champion_leans.py', f'{date}_{hhmm}'], timeout=300)
                run([sys.executable, 'ops/actions/final_call.py', date, hhmm], timeout=120)
            elif prc != 3:
                did.append(f'pass failed {prc}')
        commit(f"pipeline: {date} {hhmm} PT capture{' + ' + ', '.join(did) if did else ''}")
        m = re.search(r'NEXT_SLEEP (\d+)', out); sleep = int(m.group(1)) if m else 180
        nxt = re.search(r'next puck drop in (-?\d+) min', out)
        nxt = float(nxt.group(1)) if nxt else None
        used = (time.time() - T0) / 60
        if used + sleep / 60 > MAX_MIN:
            log(f'time budget used ({used:.0f} min); exiting so the next scheduled job takes over'); break
        if nxt is None or nxt > IDLE_EXIT_MIN:
            log(f'no game within {IDLE_EXIT_MIN} min (next: {nxt}); exiting'); break
        log(f'sleeping {sleep}s (next puck drop in {nxt:.0f} min)')
        time.sleep(sleep)


if __name__ == '__main__':
    main()

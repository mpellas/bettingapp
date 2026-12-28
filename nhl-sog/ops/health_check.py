"""Daily health check: a read-only cross-check of the NHL pipeline, posted to Slack #nhl-cards (same webhook as send_cards.py).
Run each morning after grading, the graders and site/build_site.py. It changes nothing and always exits 0.

Usage (from nhl-sog/):  python3 ops/health_check.py [--date YYYYMMDD] [--dry-run]
  --date   the slate to report as "yesterday" (default: yesterday in PT)
  --dry-run  print the card instead of posting it

Checks:
  1. Data freshness: game logs (data/s2026.pkl), blocking data (data/team_blocks_2026.csv and challenger_v6's copy),
     points-test box scores (points_test/player_box.csv) and the MoneyPuck cache, against the latest slate that has a pass file.
  2. Locks: verify_freeze.py, plus the FROZEN.sha1 pins of challenger_v5, challenger_v6 and points_test.
  3. Yesterday's grading: graded/<date>.csv statuses and the majority list's graded sides.
  4. 5+ of 7 in band: W-L, units and ROI (game-clustered 95% range), season and last 7 days.
  5. Closing-line value of 5+ sides: DK no-vig at close minus at D, in points toward the side (same line only).
  6. Drift: last 14 days, mean predicted over rate (model, DK) vs actual, by line; warns at |model - actual| >= 3 SE.
  7. Paper tests: progress and interim primary comparison (from ../docs/data.json, built by site/build_site.py;
     counted from the forward logs if that file is missing).
  8. Decision queue: paper tests that reached their target or end date, retrain R1 (Feb 1), and flags from the latest
     weekly report. Anything listed waits for the owner and a review; nothing changes automatically.
  9. Paper points and saves freshness: models_extra/data/forward/{skater_all,goalie_all,team_all}.pkl, same tolerance.
 10. Outside sources: one small free request per source; failures only warn on this card.
On Mondays (PT) it then runs ops/weekly_report.py for the week just ended, once (skipped if that report exists)."""
import glob, hashlib, json, os, subprocess, sys, datetime as dt, time, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
DRY = '--dry-run' in sys.argv
PT = dt.timezone(dt.timedelta(hours=-8))
day = sys.argv[sys.argv.index('--date') + 1] if '--date' in sys.argv else (dt.datetime.now(PT).date() - dt.timedelta(days=1)).strftime('%Y%m%d')
iso = lambda d: f'{d[:4]}-{d[4:6]}-{d[6:]}'
OK, WARN = '\u2705', '\u26a0\ufe0f'
lines, warns = [], 0


def say(ok, text):
    global warns
    warns += 0 if ok else 1
    lines.append(f'{OK if ok else WARN} {text}')


def boot_ci(vals, groups, n=2000, seed=5):
    vals = np.asarray(vals, float); groups = np.asarray(groups); ug = np.unique(groups)
    if len(ug) < 5: return None, None
    idx = {g: np.where(groups == g)[0] for g in ug}; rng = np.random.default_rng(seed)
    b = [vals[np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])].mean() for _ in range(n)]
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def pct(x): return 'n/a' if x is None else f'{x * 100:+.1f}%'


# 1. freshness: compare each source's last date with the latest slate that has a pass file
try:
    passes = sorted(f[:8] for f in os.listdir('picks') if f[:8].isdigit() and '_D_' in f)
    last_slate = passes[-1] if passes else day
    need = (pd.Timestamp(iso(last_slate)) - pd.Timedelta(days=2)).strftime('%Y-%m-%d')
    def fresh(label, last):
        if last is None: say(False, f'{label}: missing'); return
        say(str(last)[:10] >= need, f'{label}: through {str(last)[:10]}')
    s = pd.read_pickle('data/s2026.pkl'); fresh('Game logs', s.gameDate.astype(str).max())
    for f, lab in (('data/team_blocks_2026.csv', 'Blocking data (live)'), ('challenger_v6/team_blocks_2026.csv', 'Blocking data (v6)')):
        fresh(lab, pd.read_csv(f).gameDate.astype(str).max() if os.path.exists(f) else None)
    f = 'points_test/player_box.csv'; fresh('Points-test box scores', pd.read_csv(f, usecols=['gameDate']).gameDate.astype(str).max() if os.path.exists(f) else None)
    f = 'points_test/data/mp_all_teams.csv'
    if os.path.exists(f):
        m = pd.read_csv(f, usecols=['season', 'gameDate'], low_memory=False); g = str(m[m.season == m.season.max()].gameDate.max())
        fresh('MoneyPuck', f'{g[:4]}-{g[4:6]}-{g[6:8]}')
    else:
        say(False, 'MoneyPuck cache: missing')
except Exception as e:
    say(False, f'Freshness check failed ({type(e).__name__}: {e})')

# 1b. paper points and saves freshness: the exact files read by models_extra/grade_shadow.py and saves_pregame
try:
    try:
        paper_passes = sorted(f[:8] for f in os.listdir('picks') if f[:8].isdigit() and '_D_' in f)
        paper_slate = paper_passes[-1] if paper_passes else day
    except Exception:
        paper_slate = day
    paper_need = (pd.Timestamp(iso(paper_slate)) - pd.Timedelta(days=2)).strftime('%Y-%m-%d')
    for path, label in (
        ('models_extra/data/forward/skater_all.pkl', 'Paper points data'),
        ('models_extra/data/forward/goalie_all.pkl', 'Paper goalie saves data'),
        ('models_extra/data/forward/team_all.pkl', 'Paper saves team data'),
    ):
        try:
            if not os.path.exists(path):
                say(False, f'{label}: missing'); continue
            frame = pd.read_pickle(path)
            if frame is None or len(frame) == 0:
                say(False, f'{label}: empty'); continue
            dates = pd.to_datetime(frame['gameDate'], errors='coerce').dropna()
            if dates.empty:
                say(False, f'{label}: no valid game dates'); continue
            last = dates.max().strftime('%Y-%m-%d')
            ok = last >= paper_need
            say(ok, f'{label}: through {last}' + ('' if ok else f' (stale; expected {paper_need} or later)'))
            del frame
        except Exception as e:
            say(False, f'{label}: check failed ({type(e).__name__})')
except Exception as e:
    say(False, f'Paper data freshness check failed ({type(e).__name__})')


# 1c. outside sources: one small free request each, warning only
def check_outside_sources():
    import csv, io, re, threading, urllib.error
    from urllib.parse import urlencode

    class ProbeError(Exception):
        pass

    def require(condition, message='invalid or empty response'):
        if not condition:
            raise ProbeError(message)

    deadline = time.monotonic() + 10
    sample = None
    for path in ('data/s2026.pkl', 'models_extra/data/forward/skater_all.pkl',
                 'models_extra/data/forward/goalie_all.pkl', 'models_extra/data/forward/team_all.pkl'):
        try:
            cached = s if path == 'data/s2026.pkl' and 's' in globals() else pd.read_pickle(path)
            rows = cached[['gameId', 'gameDate']].dropna()
            rows = rows[rows['gameId'].astype(str).str.match(r'^\d{4}02\d{4}$')]
            if rows.empty:
                continue
            row = rows.sort_values(['gameDate', 'gameId']).iloc[-1]
            gid = int(row['gameId'])
            gdate = pd.Timestamp(row['gameDate']).strftime('%Y-%m-%d')
            sample = (gid, gdate)
            break
        except Exception:
            continue

    def fetch(url, cap=2_000_000, prefix=False):
        headers = {'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'}
        if prefix:
            headers['Range'] = f'bytes=0-{cap - 1}'
        req = urllib.request.Request(url, headers=headers)
        try:
            resp = urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as e:
            code = e.code
            e.close()
            raise ProbeError(f'HTTP {code}') from None
        with resp:
            status = resp.status
            require(status in ((200, 206) if prefix else (200,)), f'HTTP {status}')
            if status == 206:
                require(str(resp.headers.get('Content-Range', '')).startswith('bytes 0-'), 'unexpected byte range')
            require(str(resp.headers.get('Content-Encoding', 'identity')).lower() in ('', 'identity'), 'unexpected content encoding')
            chunks, size = [], 0
            limit = cap if prefix else cap + 1
            while size < limit:
                if time.monotonic() >= deadline:
                    raise TimeoutError()
                chunk = resp.read1(min(65536, limit - size))
                if not chunk:
                    break
                chunks.append(chunk); size += len(chunk)
            data = b''.join(chunks)
            require(bool(data), 'empty response')
            require(len(data) <= cap, 'response larger than expected')
            return data

    def get_json(url):
        try:
            return json.loads(fetch(url))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ProbeError('invalid JSON response') from None

    def game():
        require(sample is not None, 'no local completed game available for the check')
        return sample

    def scores():
        date = sample[1] if sample else iso(day)
        j = get_json(f'https://api-web.nhle.com/v1/score/{date}')
        require(isinstance(j, dict) and j.get('currentDate') == date and isinstance(j.get('games'), list))
        require(any(isinstance(g, dict) and g.get('id') and g.get('awayTeam') and g.get('homeTeam') for g in j['games']))

    def boxscore():
        gid, _ = game()
        j = get_json(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore')
        require(isinstance(j, dict) and str(j.get('id')) == str(gid))
        players = j.get('playerByGameStats') or {}
        require(all(isinstance(players.get(side), dict) and players[side].get('forwards') for side in ('homeTeam', 'awayTeam')))

    def ice_time():
        gid, _ = game()
        season = int(str(gid)[:4]); label = f'{season}{season + 1}'
        text = fetch(f'https://www.nhl.com/scores/htmlreports/{label}/TH{str(gid)[4:]}.HTM').decode('utf-8', errors='replace')
        found = False
        for block in re.split(r'<td[^>]*class="playerHeading[^"]*"[^>]*>', text)[1:]:
            parts = block.split('>TOT<', 1)
            if len(parts) < 2:
                continue
            cells = [re.sub(r'<[^>]+>', '', x).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>', parts[1].split('</tr>')[0], re.S)]
            if len(cells) >= 6 and all(re.fullmatch(r'\d+:\d{2}', cells[i]) for i in (4, 5)):
                found = True; break
        require(found)

    def shifts():
        gid, _ = game()
        j = get_json(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}')
        data = j.get('data') if isinstance(j, dict) else None
        require(isinstance(data, list) and any(
            isinstance(x, dict) and str(x.get('gameId')) == str(gid) and x.get('playerId')
            and x.get('startTime') and x.get('endTime') for x in data))

    def moneypuck():
        # MoneyPuck may ignore Range and return 200; always close after reading only the beginning.
        data = fetch('https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv', cap=8192, prefix=True)
        rows = data.decode('utf-8-sig').splitlines()
        require(len(rows) >= 2)
        header = next(csv.reader(io.StringIO(rows[0])))
        first = next(csv.reader(io.StringIO(rows[1])))
        require({'team', 'season', 'gameId', 'gameDate'} <= set(header) and len(header) == len(first))
        record = dict(zip(header, first))
        require(bool(record['team']) and bool(re.fullmatch(r'\d{8}', record['gameDate'])) and bool(record['gameId']))

    def novig():
        j = get_json('https://api.novig.com/v3/public/catalog/events?league=NHL&limit=1')
        items = j.get('items') if isinstance(j, dict) else None
        require(isinstance(items, list) and any(
            isinstance(e, dict) and e.get('eventId') and e.get('startsTs') for e in items))

    def stats():
        gid, date = game()
        season = int(str(gid)[:4])
        end = (dt.date.fromisoformat(date) + dt.timedelta(days=1)).isoformat()
        params = {
            'isAggregate': 'false', 'isGame': 'true', 'start': 0, 'limit': 1,
            'sort': '[{"property":"gameId","direction":"ASC"},{"property":"playerId","direction":"ASC"}]',
            'cayenneExp': f'seasonId={season}{season+1} and gameTypeId=2 and gameDate>="{date}" and gameDate<"{end}"',
        }
        j = get_json('https://api.nhle.com/stats/rest/en/skater/summary?' + urlencode(params))
        data = j.get('data') if isinstance(j, dict) else None
        require(isinstance(data, list) and any(
            isinstance(x, dict) and x.get('playerId') and x.get('gameId')
            and x.get('gameDate') and x.get('points') is not None for x in data))

    checks = [
        ('NHL scores', scores), ('NHL box scores', boxscore), ('NHL ice-time report', ice_time),
        ('NHL shift charts', shifts), ('MoneyPuck', moneypuck), ('Novig public catalog', novig),
        ('NHL stats API', stats),
    ]
    results = {}

    def run(label, fn):
        try:
            fn()
            results[label] = (True, f'{label} endpoint: responding')
        except ProbeError as e:
            results[label] = (False, f'{label} endpoint: {e}')
        except Exception as e:
            reason = e.reason if isinstance(e, urllib.error.URLError) else e
            detail = 'timed out' if isinstance(reason, TimeoutError) else type(e).__name__
            results[label] = (False, f'{label} endpoint: check failed ({detail})')

    threads = []
    for label, fn in checks:
        try:
            t = threading.Thread(target=run, args=(label, fn), daemon=True)
            t.start(); threads.append(t)
        except Exception:
            results[label] = (False, f'{label} endpoint: check could not start')
    for t in threads:
        t.join(max(0, deadline - time.monotonic()))
    lines.append('*Outside sources (warning only):*')
    for label, _ in checks:
        ok, text = results.get(label, (False, f'{label} endpoint: timed out'))
        say(ok, text)


try:
    check_outside_sources()
except Exception as e:
    say(False, f'Outside source checks failed ({type(e).__name__})')

# 2. locks
try:
    r = subprocess.run([sys.executable, 'verify_freeze.py'], capture_output=True, text=True, timeout=120)
    say(r.returncode == 0, 'Model lock (verify_freeze): ' + ('OK' if r.returncode == 0 else (r.stdout + r.stderr).strip().splitlines()[-1][:120]))
except Exception as e:
    say(False, f'Model lock check failed ({type(e).__name__})')
for folder in ('challenger_v5', 'challenger_v6', 'points_test'):
    try:
        bad = []
        for ln in open(os.path.join(folder, 'FROZEN.sha1')):
            h, f = ln.split(); p = os.path.normpath(os.path.join(folder, f))
            if hashlib.sha1(open(p, 'rb').read()).hexdigest() != h: bad.append(f)
        say(not bad, f'{folder} pins: ' + ('OK' if not bad else 'CHANGED ' + ', '.join(bad)))
    except Exception as e:
        say(False, f'{folder} pins: check failed ({type(e).__name__})')

# 2b. unpinned pipeline file fingerprints (fetch.py, capture.py, grade.py, window_pass.sh)
PIPELINE_FILES = ('fetch.py', 'capture.py', 'grade.py', 'window_pass.sh')
FP_PATH = os.path.join(HERE, 'pipeline_fingerprints.json')


def check_pipeline_fingerprints(persist=True):
    cur = {}
    for rel in PIPELINE_FILES:
        p = os.path.join(ROOT, rel)
        cur[rel] = hashlib.sha1(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else None
    now_utc = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    prev = json.load(open(FP_PATH)) if os.path.exists(FP_PATH) else None
    if prev is None:
        rec = {'updated_utc': now_utc, 'current': cur, 'history': [{'utc': now_utc, 'event': 'baseline', 'current': cur}]}
        if persist:
            json.dump(rec, open(FP_PATH, 'w'), indent=2, sort_keys=True)
        return True, f'Pipeline fingerprints: baseline recorded ({len(cur)}/{len(PIPELINE_FILES)} files)'
    old = prev.get('current', {})
    changes = {k: {'old': old.get(k), 'new': cur[k]} for k in PIPELINE_FILES if old.get(k) != cur[k]}
    if changes:
        hist = list(prev.get('history', []))
        hist.append({'utc': now_utc, 'event': 'changed', 'changes': changes})
        if persist:
            json.dump({'updated_utc': now_utc, 'current': cur, 'history': hist}, open(FP_PATH, 'w'), indent=2, sort_keys=True)
        summary = ', '.join(f'{k} ({(v["old"] or "none")[:8]}->{(v["new"] or "missing")[:8]})' for k, v in changes.items())
        return False, f'Pipeline fingerprints: CHANGED {summary}'
    if persist:
        prev['checked_utc'] = now_utc
        json.dump(prev, open(FP_PATH, 'w'), indent=2, sort_keys=True)
    short = ', '.join(f'{k}:{cur[k][:7]}' for k in PIPELINE_FILES if cur[k])
    return True, f'Pipeline fingerprints: OK ({len(PIPELINE_FILES)}/{len(PIPELINE_FILES)} unchanged · {short})'


try:
    ok_fp, msg_fp = check_pipeline_fingerprints(persist=not DRY)
    say(ok_fp, msg_fp)
except Exception as e:
    say(False, f'Pipeline fingerprints: check failed ({type(e).__name__}: {e})')

# 3. yesterday's grading
G = None
try:
    G = pd.read_csv(f'graded/{day}.csv'); st = G.status.value_counts().to_dict()
    say(True, f'Graded {iso(day)}: {len(G)} lines (' + ', '.join(f'{k} {v}' for k, v in st.items()) + ')')
except FileNotFoundError:
    say(not os.path.exists(f'picks/{day}_D.csv'), f'Graded {iso(day)}: no graded file' + (' (no slate)' if not os.path.exists(f'picks/{day}_D.csv') else ''))

# 4 + 5. majority list record and closing-line value
try:
    S = pd.read_csv('majority/graded_sides.csv'); S['date'] = S.date.astype(str)
    S = S[S.result.isin(['W', 'L'])]; M = S[(S.agrees_n >= 5) & (S.in_band.astype(str) == 'True')]
    def rec(X, label):
        u = X[X.units.notna()]; lo, hi = boot_ci(u.units, u.gameId) if len(u) else (None, None)
        w, l = int((X.result == 'W').sum()), int((X.result == 'L').sum())
        lines.append(f'\u2022 {label}: {w}-{l}, {u.units.sum():+.1f}u, ROI {pct(u.units.mean() if len(u) else None)} (95% {pct(lo)} to {pct(hi)})')
    lines.append('*5+ of 7, in band:*')
    rec(M, 'Season'); wk = (pd.Timestamp(iso(day)) - pd.Timedelta(days=6)).strftime('%Y%m%d'); rec(M[M.date >= wk], 'Last 7 days')
    rec(M[M.date == day], iso(day))
    # CLV: join each 5+ side to its slate's graded file (D and close no-vig at the same line)
    rows = []
    for d, grp in M.groupby('date'):
        f = f'graded/{d}.csv'
        if not os.path.exists(f): continue
        g = pd.read_csv(f).drop_duplicates(['nhl_id', 'line'])
        if not {'nv_over_C', 'line_C'} <= set(g.columns): continue  # older graded files have no close columns
        j = grp.merge(g[['nhl_id', 'line', 'nv_over', 'nv_over_C', 'line_C']], on=['nhl_id', 'line'])
        j = j[j.nv_over_C.notna() & (j.line_C == j.line)]
        sgn = np.where(j.side.str.upper() == 'OVER', 1, -1)
        rows.append(pd.DataFrame(dict(date=d, gameId=j.gameId, clv=sgn * (j.nv_over_C - j.nv_over) * 100)))
    C = pd.concat(rows) if rows else pd.DataFrame(columns=['date', 'gameId', 'clv'])
    if len(C):
        lo, hi = boot_ci(C.clv, C.gameId); y = C[C.date == day]
        lines.append(f'\u2022 Closing-line value (pts toward side): season {C.clv.mean():+.2f} (95% {lo:+.2f} to {hi:+.2f}, n={len(C)})'
                     + (f'; {iso(day)} {y.clv.mean():+.2f} (n={len(y)})' if len(y) else ''))
except Exception as e:
    say(False, f'Majority record check failed ({type(e).__name__}: {e})')

# 6. drift: last 14 days, predicted vs actual over rate by line
try:
    lo14 = (pd.Timestamp(iso(day)) - pd.Timedelta(days=13)).strftime('%Y%m%d'); fr = []
    for f in sorted(glob.glob('graded/2026[01][0-9][0-9][0-9].csv')):
        s = os.path.basename(f)[:8]
        if lo14 <= s <= day: fr.append(pd.read_csv(f, usecols=lambda c: c in ('line', 'p_model_over', 'nv_over', 'actual', 'status')))
    R = pd.concat(fr); R = R[(R.status == 'OK') & R.actual.notna()]
    lines.append('*Drift, last 14 days* (over rate %: model / DK / actual):')
    for ln in (1.5, 2.5, 3.5):
        x = R[R.line == ln]
        if len(x) < 30: continue
        a, p, k = (x.actual > x.line).mean(), x.p_model_over.mean(), x.nv_over.mean(); z = (p - a) / np.sqrt(max(a * (1 - a), 1e-6) / len(x))
        say(abs(z) < 3, f'Line {ln}: {p * 100:.1f} / {k * 100:.1f} / {a * 100:.1f} (n {len(x)})' + (f' · model off {(p - a) * 100:+.1f} pts (z {z:+.1f})' if abs(z) >= 3 else ''))
except Exception as e:
    say(False, f'Drift check failed ({type(e).__name__}: {e})')

# 7. paper tests (from the site data built this morning; counted from the forward logs if it is missing)
def count_test(name, folder, start):
    t = dict(name=name, target_lines=1500, target_games=100, end='2027-01-31', lines=0, games=0)
    f = os.path.join(folder, 'forward_log.csv')
    if not os.path.exists(f): return t
    L = pd.read_csv(f, dtype={'event': str}); L = L[(L.written_before_start.astype(str) == 'True') & (pd.to_datetime(L.scored_utc, utc=True) >= pd.Timestamp(start))]
    gr = [pd.read_csv(f'graded/{s}.csv')[['nhl_id', 'gameId', 'line', 'status']] for s in sorted(L.slate.astype(str).unique()) if os.path.exists(f'graded/{s}.csv')]
    if not gr: return t
    M = L.merge(pd.concat(gr).drop_duplicates(['nhl_id', 'gameId', 'line']), on=['nhl_id', 'gameId', 'line'])
    M = M[M.status == 'OK'].drop_duplicates(['nhl_id', 'gameId', 'line'])
    return dict(t, lines=int(len(M)), games=int(M.gameId.nunique()))
T = None
try:
    D = json.load(open(os.path.join(os.path.dirname(ROOT), 'docs', 'data.json')))
    say(D.get('updated', '')[:10] >= (pd.Timestamp(iso(day)) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'), f'Site data updated {D.get("updated", "?")}')
    T = D.get('tests', [])
except Exception as e:
    say(False, f'Site data missing ({type(e).__name__}); run site/build_site.py after the graders')
    try:
        T = [count_test('Challenger v5', 'challenger_v5', '2026-12-18T21:00:00+00:00'), count_test('Challenger v6', 'challenger_v6', '2026-12-19T12:00:00+00:00')]
        pj = 'points_test/forward_summary.json'
        T.append(json.load(open(pj)) if os.path.exists(pj) else dict(name='Assists/points test', target_lines=6000, target_games=200, end='2027-01-31', lines=0, games=0))
    except Exception:
        T = None
if T is not None:
    lines.append('*Paper tests:*')
    for t in T:
        c = (t.get('comparisons') or [None])[0]
        lines.append(f"\u2022 {t['name'].split(':')[0]}: {t['lines']}/{t['target_lines']} lines, {t['games']}/{t['target_games']} games"
                     + (f" \u00b7 {c['label']}: {c['diff']:+.4f} ({c['lo']:+.4f} to {c['hi']:+.4f})" if c and c.get('lo') is not None else ''))

# 8. decision queue: nothing here changes the model; each item waits for the owner and a review
today = dt.datetime.now(PT).strftime('%Y-%m-%d'); queue = []
for t in T or []:
    if (t['lines'] >= t['target_lines'] and t['games'] >= t['target_games']) or today > t.get('end', '9999'):
        queue.append(f"{t['name'].split(':')[0]}: ready for a decision ({t['lines']}/{t['target_lines']} lines, {t['games']}/{t['target_games']} games)")
if '2027-01-31' <= today <= '2027-02-07':
    queue.append('Retrain R1: train Mon Feb 1 on games through Jan 31 (prereg/RETRAIN_PLAN_2026-27.md)')
try:
    W = json.load(open('reports/weekly/latest.json'))
    if W.get('date', '') >= (pd.Timestamp(iso(day)) - pd.Timedelta(days=7)).strftime('%Y%m%d'):
        queue += ['Weekly flag: ' + f for f in W.get('flags', [])]
except Exception:
    pass
if queue:
    lines.append('*Decision queue* (say "run a review" before anything changes):'); lines += ['\U0001f514 ' + q for q in queue]
else:
    nxt = sorted(((min(t['lines'] / t['target_lines'], t['games'] / t['target_games']), t['name'].split(':')[0]) for t in T or [] if t['target_lines']), reverse=True)
    lines.append('*Decision queue:* nothing due' + (f" \u00b7 closest: {nxt[0][1]} at {nxt[0][0]:.0%}" if nxt else '') + ' \u00b7 retrain R1 Feb 1')

head = f"*NHL health check \u00b7 {iso(day)}* \u00b7 " + (f'{OK} all clear' if warns == 0 else f'{WARN} {warns} warning' + ('s' if warns > 1 else ''))
msg = '\n'.join([head] + lines)
if DRY:
    print(msg); sys.exit(0)
url = os.environ.get('SLACK_WEBHOOK_URL', '').strip()
f = os.path.join(ROOT, 'data', 'secrets', 'slack_webhook')
if not url and os.path.exists(f): url = open(f).read().strip()
if not url:
    print(msg); print('health_check: no webhook URL; printed only')
else:
    err = None
    for i in range(2):
        try:
            req = urllib.request.Request(url, data=json.dumps({'text': msg}).encode(), headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=15) as r: print(f'health_check: posted ({r.status})'); break
        except Exception as e:
            time.sleep(3); err = e
    else:
        print(f'health_check: post failed ({type(err).__name__})')

# Mondays (PT): the weekly improvement report for the week just ended, once
if dt.datetime.now(PT).weekday() == 0 and '--no-weekly' not in sys.argv and not os.path.exists(f'reports/weekly/{day}.md'):
    try:
        r = subprocess.run([sys.executable, os.path.join('ops', 'weekly_report.py'), '--date', day], capture_output=True, text=True, timeout=900)
        print((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else 'weekly_report: no output')
    except Exception as e:
        print(f'weekly_report failed ({type(e).__name__})')

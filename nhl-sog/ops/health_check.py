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
  6. Paper tests: progress and interim primary comparison (from ../docs/data.json, built by site/build_site.py)."""
import hashlib, json, os, subprocess, sys, datetime as dt, time, urllib.request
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

# 6. paper tests (from the site data built this morning)
try:
    D = json.load(open(os.path.join(os.path.dirname(ROOT), 'docs', 'data.json')))
    upd = D.get('updated', '')[:10]
    say(upd >= (pd.Timestamp(iso(day)) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'), f'Site data updated {D.get("updated", "?")}')
    lines.append('*Paper tests:*')
    for t in D.get('tests', []):
        c = (t.get('comparisons') or [None])[0]
        lines.append(f"\u2022 {t['name'].split(':')[0]}: {t['lines']}/{t['target_lines']} lines, {t['games']}/{t['target_games']} games"
                     + (f" \u00b7 {c['label']}: {c['diff']:+.4f} ({c['lo']:+.4f} to {c['hi']:+.4f})" if c and c.get('lo') is not None else ''))
except Exception as e:
    say(False, f'Paper-test summary unavailable ({type(e).__name__})')

head = f"*NHL health check \u00b7 {iso(day)}* \u00b7 " + (f'{OK} all clear' if warns == 0 else f'{WARN} {warns} warning' + ('s' if warns > 1 else ''))
msg = '\n'.join([head] + lines)
if DRY:
    print(msg); sys.exit(0)
url = os.environ.get('SLACK_WEBHOOK_URL', '').strip()
f = os.path.join(ROOT, 'data', 'secrets', 'slack_webhook')
if not url and os.path.exists(f): url = open(f).read().strip()
if not url:
    print(msg); print('health_check: no webhook URL; printed only'); sys.exit(0)
for i in range(2):
    try:
        req = urllib.request.Request(url, data=json.dumps({'text': msg}).encode(), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=15) as r: print(f'health_check: posted ({r.status})'); break
    except Exception as e:
        time.sleep(3); err = e
else:
    print(f'health_check: post failed ({type(err).__name__})')

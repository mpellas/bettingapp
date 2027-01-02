"""Build the phone-readable cards site (GitHub Pages): one page per day with each FINAL CALL pick, a model-check call,
the per-pass self-check, both testers' findings and, once games are final, W/L. Display only; reads pipeline files.

Usage (from nhl-sog/):  python3 ops/actions/cards_page.py --out ../_site [--days 21]
Reads:  picks/<D>_<T>_final_call.txt, picks/<D>_D_<T>.csv (market %), ops/actions/status/audit_<D>_<T>.txt,
        ops/actions/status/tester1_<D>.txt, tester2_<D>.txt, notes_<D>.txt, graded/<D>.csv,
        extra_markets/graded/nhl_puckline.csv. Live NHL api-web (score, boxscore, schedule) only for today and yesterday.
notes_<D>.txt lines:  "HHMM: <note>" shows under that pass; "HHMM pick: <FINAL CALL pick line>" adds a corrected pick.
Calls follow the hourly alert's rules (model check only; prices are the user's call)."""
import csv, glob, html, json, os, re, sys, urllib.request
import datetime as dt
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
ST = 'ops/actions/status'
ABBR = {
    'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY',
    'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ',
    'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
    'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL', 'Montréal Canadiens': 'MTL',
    'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR',
    'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS',
    'Seattle Kraken': 'SEA', 'St. Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR',
    'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH',
    'Winnipeg Jets': 'WPG',
}
E = html.escape


def get_json(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as r:
            return json.load(r)
    except Exception:
        return None


def read(path):
    try:
        return open(path, encoding='utf-8').read()
    except OSError:
        return ''


def hhmm_label(t):
    h, m = int(t[:2]), int(t[2:])
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def game_abbr(game):
    a, _, h = game.partition(' at ')
    return f"{ABBR.get(a.strip(), a.strip())} @ {ABBR.get(h.strip(), h.strip())}"


# ---------- parsing ----------
PICK_SHOTS = re.compile(r'^(?P<player>.+?) \((?P<team>[^)]+)\), (?P<game>.+? at .+?), (?P<start>[\d:]+ [AP]M PT), '
                        r'(?P<side>OVER|UNDER) (?P<line>[\d.]+) shots - why: (?P<why>.*)$')
PICK_PUCK = re.compile(r'^(?P<team>[A-Z]{2,3}) (?P<line>[+-][\d.]+) puck line, (?P<game>.+? at .+?), (?P<start>[\d:]+ [AP]M PT)'
                       r' - why: (?P<why>.*)$')


def parse_pick(line):
    line = line.strip()
    m = PICK_SHOTS.match(line)
    if m:
        d = m.groupdict(); d.update(kind='shots', line=float(d['line']), team=ABBR.get(d['team'], d['team']))
        return d
    m = PICK_PUCK.match(line)
    if m:
        d = m.groupdict(); d.update(kind='puck', line=float(d['line']), player=None, side=None)
        return d
    return None


def passes_for(day):
    out = []
    for f in sorted(glob.glob(f'picks/{day}_*_final_call.txt')):
        t = os.path.basename(f).split('_')[1]
        txt = read(f)
        hold = 'HOLD' in txt.splitlines()[0] if txt else False
        picks = [p for p in (parse_pick(x) for x in txt.splitlines()[1:]) if p]
        out.append(dict(t=t, picks=picks, hold=hold, nobets='NO BETS' in (txt.splitlines()[0] if txt else '')))
    for ln in read(f'{ST}/notes_{day}.txt').splitlines():
        m = re.match(r'^(\d{4}) pick: (.*)$', ln.strip())
        if m:
            p = parse_pick(m.group(2))
            if p:
                p['corrected'] = True
                ps = next((x for x in out if x['t'] == m.group(1)), None)
                if ps is None:
                    ps = dict(t=m.group(1), picks=[], hold=False, nobets=False); out.append(ps)
                ps['picks'].append(p)
    return sorted(out, key=lambda x: x['t'])


MAJ = re.compile(r'^- (?:\[[^\]]*\] )?(?P<player>.+?) \((?P<team>[A-Z]{2,3})\) (?P<side>OVER|UNDER) (?P<line>[\d.]+), '
                 r'(?P<game>.+? at .+?), (?P<ag>\d) of 7, DK (?P<price>[+-]?\d+)')


def also_5plus(day, t, picks):
    """5+ of 7 sides from the pass's majority list that are not card picks, plus notes lines 'HHMM also: <list line>'."""
    lines, on = [], False
    for ln in read(f'picks/{day}_{t}_majority_flags.txt').splitlines():
        if ln.startswith('5 or more of 7'):
            on = True; continue
        if on and not ln.strip():
            break
        if on:
            lines.append(ln.strip())
    for ln in read(f'{ST}/notes_{day}.txt').splitlines():
        m = re.match(rf'^{t} also: (.*)$', ln.strip())
        if m:
            lines.append(m.group(1) if m.group(1).startswith('- ') else '- ' + m.group(1))
    taken = {(p['player'], p['side'], p['line']) for p in picks if p['kind'] == 'shots'}
    D = {}
    try:
        for r in csv.DictReader(open(f'picks/{day}_D_{t}.csv', encoding='utf-8')):
            D[(r.get('player'), float(r.get('line') or 0))] = r
    except (OSError, ValueError):
        pass
    why = {}
    try:   # the pass's own skip reason, where the card file lists the side
        for r in csv.DictReader(open(f'picks/{day}_{t}_card.csv', encoding='utf-8')):
            if r.get('status_reason'):
                why[(r.get('player'), r.get('side'), float(r.get('line') or 0))] = r['status_reason']
    except (OSError, ValueError):
        pass
    out = []
    for ln in dict.fromkeys(lines):
        m = MAJ.match(ln)
        if not m:
            continue
        g = m.groupdict(); g['line'] = float(g['line']); g['ag'] = int(g['ag'])
        if (g['player'], g['side'], g['line']) in taken:
            continue
        r = D.get((g['player'], g['line'])) or {}
        try:
            pm, nv = float(r['p_model_over']), float(r['nv_over'])
            g['edge'] = round(((pm - nv) if g['side'] == 'OVER' else (nv - pm)) * 100, 1)
            g['mkt'] = round((nv if g['side'] == 'OVER' else 1 - nv) * 100)
        except (KeyError, ValueError):
            g['edge'] = g['mkt'] = None
        g['d'] = str(r.get('slot', '')).startswith('D')
        g['why'] = why.get((g['player'], g['side'], g['line'])) or ('the card takes overs only' if g['side'] == 'UNDER' else
                    f"model edge under 5 pts" if g['edge'] is not None and g['edge'] < 5 else
                    'did not clear the card\'s other checks (price, value or form)')
        out.append(g)
    return sorted(out, key=lambda g: (not (g['side'] == 'OVER' and g['line'] == 1.5), -(g['edge'] or 0)))


def notes_for(day):
    n = {}
    for ln in read(f'{ST}/notes_{day}.txt').splitlines():
        m = re.match(r'^(\d{4}): (.*)$', ln.strip())
        if m:
            n.setdefault(m.group(1), []).append(m.group(2))
    return n


def audit_for(day, t):
    lines = [x for x in read(f'{ST}/audit_{day}_{t}.txt').splitlines() if x.strip()]
    if not lines:   # no audit file (e.g. the check crashed): use the status log's "audit:" line for this pass
        best = None
        for ln in read(f'{ST}/{day}.txt').splitlines():
            m = re.match(r'^(\d{2}):(\d{2}):\d{2} audit: (\w+)(.*)$', ln)
            if m and m.group(1) + m.group(2) >= t and (best is None or m.group(1) + m.group(2) < best[0]):
                best = (m.group(1) + m.group(2), m.group(3), m.group(4).strip(' |'))
        if best and best[0] <= f'{int(t[:2]) + 1:02d}{t[2:]}':
            return best[1], ([best[2]] if best[2] else ['no reasons recorded'] if best[1] != 'PASS' else [])
        return None, []
    head = lines[0].split()[0]
    issues = [re.sub(r'\s+', ' ', (x.split(None, 1) + [''])[1]) for x in lines[1:] if x.split()[0] in ('WARN', 'FAIL')]
    return head, issues


def testers_for(day):
    t1, t2, t2ctx, missed = {}, {}, [], []
    for ln in read(f'{ST}/tester1_{day}.txt').splitlines():
        m = re.match(r'^\S+ pass (\d{1,2}:?\d{2}): (.*)$', ln.strip())
        if m:
            t1[m.group(1).replace(':', '').zfill(4)] = m.group(2)
        elif 'MISSED' in ln:
            missed.append(ln.split(' ', 1)[1] if ' ' in ln else ln)
    for ln in read(f'{ST}/tester2_{day}.txt').splitlines():
        m = re.match(r'^\S+ pass (\d{1,2}:?\d{2}): (.*)$', ln.strip())
        if m:
            t2.setdefault(m.group(1).replace(':', '').zfill(4), []).append(m.group(2))
            continue
        m = re.match(r'^\S+ context (.*)$', ln.strip())
        if m:
            t2ctx.append(m.group(1))
    return t1, t2, t2ctx, missed


SUFFIX = {'jr', 'jr.', 'sr', 'sr.', 'ii', 'iii', 'iv'}


def tester2_for(pick, lines):
    if pick['kind'] == 'shots':
        parts = [w for w in pick['player'].split() if w.lower() not in SUFFIX]
        last, first = parts[-1].lower(), parts[0].lower()
        cands = [ln for ln in lines if last in ln.lower() and pick['team'] in ln]
        if len(cands) > 1:   # same last name and team (e.g. brothers): prefer the first name, then the line value
            cands = [ln for ln in cands if first in ln.lower()] or [ln for ln in cands if f"{pick['line']:g}" in ln] or cands[:1]
    else:
        cands = [ln for ln in lines if f"{pick['team']} +" in ln or f"{pick['team']} {pick['line']:+g}" in ln]
    if not cands:
        return None, None
    ln = cands[0]
    verdict = 'flag' if re.search(r'-\s*Flag', ln) else ('confirm' if re.search(r'-\s*Confirm', ln) else 'note')
    text = re.split(r'\s-\s(?=Flag|Confirm)', ln, maxsplit=1)
    return verdict, (re.sub(r'^(Flag|Confirm):?\s*', '', text[1]) if len(text) > 1 else ln)


def nhl_id_of(day, t, pick):
    try:
        for r in csv.DictReader(open(f'picks/{day}_D_{t}.csv', encoding='utf-8')):
            if r.get('player') == pick['player'] and float(r.get('line') or 0) == pick['line']:
                return int(float(r['nhl_id']))
    except (OSError, ValueError, KeyError):
        pass
    return None


_SLOTS = {}


def slot_tag(day, t, player, line):
    """DailyFaceoff slot the pass saw (GATE ev_base) -> (tag text, css class). D pairs 1-2 and bottom-six forwards are
    marked (IDEAS rows 40-41: display only)."""
    if (day, t) not in _SLOTS:
        m = {}
        try:
            for r in csv.DictReader(open(f'picks/{day}_D_{t}_GATE.csv', encoding='utf-8')):
                m[(r.get('player'), float(r.get('line') or 0))] = (r.get('ev_base') or '').strip().lower()
        except (OSError, ValueError):
            pass
        _SLOTS[(day, t)] = m
    ev = _SLOTS[(day, t)].get((player, float(line)), '')
    if ev in ('d1', 'd2'):
        return f'D pair {ev[1]}', 'tg good'
    if ev == 'd3':
        return 'D pair 3', 'tg'
    if ev in ('f3', 'f4'):
        return f'bottom-six F (line {ev[1]})', 'tg bad'
    if ev in ('f1', 'f2'):
        return f'line {ev[1]}', 'tg'
    return '', ''


def market_pct(day, t, pick):
    if pick['kind'] != 'shots':
        m = re.search(r'market (\d+)%', pick['why'])
        return int(m.group(1)) if m else None
    m = re.search(r'market (\d+)%', pick['why'])
    if m:
        return int(m.group(1))
    try:
        for r in csv.DictReader(open(f'picks/{day}_D_{t}.csv', encoding='utf-8')):
            if r.get('player') == pick['player'] and float(r.get('line') or 0) == pick['line']:
                nv = float(r['nv_over'])
                return round((nv if pick['side'] == 'OVER' else 1 - nv) * 100)
    except (OSError, ValueError, KeyError):
        pass
    return None


def call_for(pick, mkt, t2verdict, t2text, hold):
    if hold:
        return 'hold', 'Hold', 'Failed the self-check: not a bet until checked.'
    if t2verdict == 'flag':
        return 'dis', 'Disagree', f'Tester 2 flag: {t2text}'
    if pick['kind'] == 'puck':
        return 'dis', 'Disagree', 'No edge: puck lines win at the rate the price implies, and the juice makes them lose.'
    side, line = pick['side'], pick['line']
    ag = re.search(r'(\d) of 7', pick['why']); ag = int(ag.group(1)) if ag else 0
    ed = re.search(r'model \+?(-?[\d.]+) pts', pick['why']); ed = float(ed.group(1)) if ed else None
    if side == 'OVER' and line == 1.5 and ag >= 5:
        if mkt is not None and mkt > 60:
            return 'thin', 'Agree, thin', 'Market already above 60%, where the edge has been near zero.'
        return 'agree', 'Agree (strong)', 'Over 1.5 at 5+ of 7 is the best-supported pick type.'
    if (side == 'OVER' and line >= 3.5) or (side == 'UNDER' and line >= 2.5):
        return 'dis', 'Disagree', 'This pick type has lost money.'
    if ed is not None and ed >= 4 and (mkt is None or mkt <= 60):
        return 'thin', 'Agree, thin', 'A weaker record than Over 1.5 at 5+ of 7.'
    return 'dis', 'Disagree', 'Edge under 4 pts or market above 60%.'


# ---------- results ----------
def results(day, live):
    """{('shots', nhl_id-or-name, line): sog} and {('puck', team): (team_score, opp_score, final)}"""
    shots, puck = {}, {}
    try:
        for r in csv.DictReader(open(f'graded/{day}.csv', encoding='utf-8')):
            try:
                if r.get('actual') not in (None, ''):
                    shots[(int(float(r['nhl_id'])), float(r['line']))] = float(r['actual'])
            except (KeyError, ValueError):
                continue
    except OSError:
        pass
    try:
        for r in csv.DictReader(open('extra_markets/graded/nhl_puckline.csv', encoding='utf-8')):
            try:
                if r.get('date') == day and r.get('home_score') not in (None, ''):
                    hs, as_ = float(r['home_score']), float(r['away_score'])
                    puck[r['team']] = (hs, as_, True) if r['side'] == 'home' else (as_, hs, True)
            except (KeyError, ValueError):
                continue
    except OSError:
        pass
    return shots, puck


def live_results(day, picks):
    iso = f'{day[:4]}-{day[4:6]}-{day[6:]}'
    sc = get_json(f'https://api-web.nhle.com/v1/score/{iso}') or {}
    shots, puck, final_games = {}, {}, {}
    for g in sc.get('games', []):
        fin = g.get('gameState') in ('OFF', 'FINAL')
        a, h = g['awayTeam'], g['homeTeam']
        if fin:
            puck[a['abbrev']] = (a.get('score', 0), h.get('score', 0), True)
            puck[h['abbrev']] = (h.get('score', 0), a.get('score', 0), True)
        final_games[(a['abbrev'], h['abbrev'])] = (g['id'], fin)
    need = {(ABBR.get(p['game'].split(' at ')[0].strip()), ABBR.get(p['game'].split(' at ')[1].strip()))
            for p in picks if p['kind'] == 'shots'}
    for k in need:
        gid, fin = final_games.get(k, (None, False))
        if not (gid and fin):
            continue
        bx = get_json(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore') or {}
        for side in ('homeTeam', 'awayTeam'):
            st = (bx.get('playerByGameStats') or {}).get(side) or {}
            ab = (bx.get(side) or {}).get('abbrev')
            for grp in ('forwards', 'defense'):
                for pl in st.get(grp) or []:
                    if pl.get('playerId'):
                        shots[int(pl['playerId'])] = pl.get('sog', 0)
    return shots, puck


def outcome(pick, shots, puck, live_shots, nid=None):
    if pick['kind'] == 'puck':
        r = puck.get(pick['team'])
        if not r:
            return None
        mine, opp, _ = r
        return 'W' if mine + pick['line'] > opp else 'L'
    v = shots.get((nid, pick['line'])) if nid else None
    if v is None and nid:
        v = live_shots.get(nid)
    if v is None:
        return None
    hit = v > pick['line']
    return ('W' if hit else 'L') if pick['side'] == 'OVER' else ('L' if hit else 'W')


def upcoming(today, now):
    iso = today.isoformat()
    sc = get_json(f'https://api-web.nhle.com/v1/schedule/{iso}')
    if sc is None:
        return None
    out = []
    for d in sc.get('gameWeek', [])[:1]:
        for g in d.get('games', []):
            st = dt.datetime.fromisoformat(g['startTimeUTC'].replace('Z', '+00:00')).astimezone(PT)
            w = st - dt.timedelta(minutes=210)
            if w > now:
                out.append((w, st, f"{g['awayTeam']['abbrev']} @ {g['homeTeam']['abbrev']}"))
    return sorted(out)


# ---------- page ----------
CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#0a0d18);--ink:light-dark(#0b0d12,#eef1f8);--mute:light-dark(#5b6275,#9aa3b8);
--zone:light-dark(#eef2ff,#141a2e);--line:light-dark(#d9def0,#232b45);--blue:#1240e0;--ok:light-dark(#0b7a3b,#5fd68f);
--no:light-dark(#b42318,#ff8a80);--warn:light-dark(#8a5a00,#f2c14e)}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Inter,system-ui,-apple-system,sans-serif}
h1,h2,h3{font-family:"Space Grotesk",Inter,system-ui,sans-serif;font-weight:600;margin:0;line-height:1.1}
header{background:var(--blue);color:#fff;padding:20px 16px 18px}header div{max-width:760px;margin:0 auto}
header h1{font-size:clamp(30px,8vw,44px)}header p{margin:6px 0 0;opacity:.92}header a{color:#fff}
main{max-width:760px;margin:0 auto;padding:0 16px 40px}
.sum{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:14px 0 4px}
.sum div{background:var(--zone);border-radius:10px;padding:10px 12px}.sum b{display:block;font:600 26px/1 "Space Grotesk",Inter,sans-serif}
.sum span{font-size:13px;color:var(--mute)}
h2.pass{font-size:18px;margin:22px 0 2px}.passmeta{font-size:14px;color:var(--mute);margin:0 0 6px}
.card{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-top:10px}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 12px;font-size:14px;color:var(--mute)}
.pick{font-size:20px;margin:6px 0 2px}.why{margin:0 0 8px;font-size:15px}
.call{display:inline-block;font-weight:600;font-size:14px;padding:3px 10px;border-radius:999px;border:2px solid currentColor}
.agree,.thin{color:var(--ok)}.dis{color:var(--no)}.hold{color:var(--warn)}
.res{float:right;font:600 18px/1.4 "Space Grotesk",Inter,sans-serif}.W{color:var(--ok)}.L{color:var(--no)}
.reason{font-size:14px;color:var(--mute);margin:6px 0 0}
.t2{font-size:14px;margin:8px 0 0;padding-top:8px;border-top:1px solid var(--line)}.flag{color:var(--no);font-weight:600}
.note{background:var(--zone);border-radius:8px;padding:8px 10px;font-size:14px;margin-top:8px}
.warn{color:var(--warn);font-weight:600}.bad{color:var(--no);font-weight:600}
.days{display:flex;flex-wrap:wrap;gap:6px;margin:24px 0 0}.days a{padding:6px 10px;border:1px solid var(--line);border-radius:8px;color:var(--ink);text-decoration:none;font-size:14px}
.days a.on{background:var(--blue);color:#fff;border-color:var(--blue)}
ul.up{padding-left:18px;margin:6px 0}
details.also{margin-top:10px;border:1px dashed var(--line);border-radius:12px;padding:10px 14px}details.also summary{font-weight:600;cursor:pointer;min-height:28px}
details.also ul{padding-left:18px;margin:8px 0 0}details.also li{margin:0 0 8px;font-size:15px}.mute{color:var(--mute);font-size:13px}
.o15{color:var(--ok);font-weight:600}
.tg{font-size:13px;font-weight:600;color:var(--mute)}.tg.good{color:var(--ok)}.tg.bad{color:var(--no)}footer{margin-top:20px;font-size:13px;color:var(--mute)}"""


def page(day, today, now, all_days, rel):
    ps = passes_for(day)
    notes = notes_for(day)
    t1, t2, t2ctx, missed = testers_for(day)
    shots, puck = results(day, day >= (today - dt.timedelta(days=1)).strftime('%Y%m%d'))
    live_shots = {}
    if day >= (today - dt.timedelta(days=1)).strftime('%Y%m%d'):
        ls, lp = live_results(day, [p for x in ps for p in x['picks']])
        live_shots = ls
        for k, v in lp.items():
            puck.setdefault(k, v)
    cards, n_ag, n_dis, rec, shown = [], 0, 0, {'ag': [0, 0]}, set()
    body = []
    for x in ps:
        t = x['t']
        head, issues = audit_for(day, t)
        sc = '' if head is None else f"Self-check {head}" + (f" ({'; '.join(issues)[:160]})" if issues else '')
        meta = [m for m in (sc, f"Tester 1: {t1[t]}" if t in t1 else 'Tester 1: not yet') if m]
        cls = 'bad' if head == 'FAIL' else ('warn' if head == 'WARN' else '')
        body.append(f'<h2 class="pass">Pass {E(hhmm_label(t))}</h2><p class="passmeta"><span class="{cls}">{E(meta[0])}</span>'
                    + ''.join(f' · {E(m)}' for m in meta[1:]) + '</p>')
        for n in notes.get(t, []):
            body.append(f'<div class="note">{E(n)}</div>')
        if not x['picks']:
            body.append('<div class="card"><p class="why">No bets this pass.</p></div>')
        extra = also_5plus(day, t, x['picks'])
        for p in x['picks']:
            mkt = market_pct(day, t, p)
            v, vt = tester2_for(p, t2.get(t, []))
            ck, label, reason = call_for(p, mkt, v, vt, x['hold'])
            o = outcome(p, shots, puck, live_shots, nhl_id_of(day, t, p) if p['kind'] == 'shots' else None)
            if ck in ('agree', 'thin'):
                n_ag += 1
                if o: rec['ag'][o == 'L'] += 1
            else:
                n_dis += 1
            title = (f"{p['player']} ({p['team']}) {p['side']} {p['line']:g} shots" if p['kind'] == 'shots'
                     else f"{p['team']} {p['line']:+g} puck line")
            why = p['why'].rstrip('.')
            if mkt is not None and 'market' not in why:
                why += f'; market {mkt}%'
            t2html = ''
            if v:
                t2html = f'<p class="t2"><span class="{"flag" if v == "flag" else ""}">Tester 2: {E("Flag" if v == "flag" else "Confirm" if v == "confirm" else "Note")}</span>' \
                         + (f' · {E(vt)}' if vt and v != 'confirm' else '') + '</p>'
            else:
                t2html = '<p class="t2">Tester 2: not yet checked</p>'
            ab = game_abbr(p['game'])
            ctx = [c for c in t2ctx if all(s in c for s in ab.replace(' ', '').split('@')) and (t, c) not in shown]
            shown.update((t, c) for c in ctx)
            body.append(
                f'<article class="card"><div class="top"><span>{E(ab)} · {E(p["start"].replace(" PT", ""))}</span>'
                + (lambda tg: f'<span>{"corrected pick · " if p.get("corrected") else ""}'
                   + (f'<span class="{tg[1]}">{E(tg[0])}</span>' if tg[0] else '') + '</span></div>')(
                    slot_tag(day, t, p['player'], p['line']) if p['kind'] == 'shots' else ('', ''))
                + (f'<span class="res {o}">{o}</span>' if o else '')
                + f'<h3 class="pick">{E(title)}</h3><p class="why">{E(why)}</p>'
                f'<span class="call {ck}">{E(label)}</span><p class="reason">{E(reason)}</p>{t2html}'
                + ''.join(f'<div class="note">{E(c)}</div>' for c in ctx) + '</article>')
        if extra:
            body.append('<details class="also" open><summary>Also at 5+ of 7, not on the card: ' + str(len(extra)) + '</summary><ul>' + ''.join(
                f'<li><b>{E(g["player"])}</b> ({E(g["team"])}) {E(g["side"])} {g["line"]:g} · {g["ag"]} of 7'
                + (lambda tg: f' · <span class="{tg[1]}">{E(tg[0])}</span>' if tg[0] else (' · D' if g['d'] else ''))(slot_tag(day, t, g['player'], g['line']))
                + (f' · model {g["edge"]:+.1f}' if g['edge'] is not None else '') + (f' · market {g["mkt"]}%' if g['mkt'] is not None else '')
                + (' · <span class="o15">Over 1.5</span>' if g['side'] == 'OVER' and g['line'] == 1.5 else '')
                + f'<br><span class="mute">{E(g["why"])}</span></li>' for g in extra) + '</ul><p class="mute">Display only, not picks.</p></details>')
    if not ps:
        body.append('<div class="card"><p class="why">No cards yet.</p></div>')
    if day == today.strftime('%Y%m%d'):
        up = upcoming(today, now)
        if up:
            body.insert(0, '<h2 class="pass">Next passes (PT)</h2><ul class="up">' + ''.join(
                f'<li>~{E(w.strftime("%-I:%M %p"))}: {E(g)} ({E(s.strftime("%-I:%M %p"))})</li>' for w, s, g in up[:10]) + '</ul>')
        elif up is not None and ps:
            body.insert(0, '<p class="passmeta">No more passes today.</p>')
    for m in dict.fromkeys(missed):
        body.append(f'<div class="note bad">{E(m)}</div>')
    d = dt.date(int(day[:4]), int(day[4:6]), int(day[6:]))
    label = d.strftime('%a %b %-d')
    recs = lambda r: f'{r[0]}-{r[1]}' if sum(r) else '–'
    days = ''.join(f'<a class="{"on" if x == day else ""}" href="{rel}d/{x}.html">'
                   f'{E(dt.date(int(x[:4]), int(x[4:6]), int(x[6:])).strftime("%b %-d"))}</a>' for x in all_days)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>NHL cards · {E(label)}</title><style>{CSS}</style></head><body>
<header><div><h1>{E(label)} cards</h1><p>Model check only; prices are your call. · <a href="{rel}index.html">Today</a></p></div></header>
<main><div class="sum"><div><b>{n_ag}</b><span>picks I agree with</span></div><div><b>{n_dis}</b><span>I disagree with</span></div>
<div><b>{recs(rec['ag'])}</b><span>agree picks W-L</span></div></div>
{''.join(body)}
<nav class="days">{days}</nav>
<footer>Updated {E(now.strftime('%b %-d, %-I:%M %p PT'))}. Built from the GitHub pipeline after each pass and tester check.
Tags: <span class="tg good">D pair 1–2</span> (5+ of 7 defensemen 112-58 this season) and <span class="tg bad">bottom-six F</span>
(their overs 20-33) are display only, not part of the card rule.</footer>
</main></body></html>"""


def main():
    a = sys.argv[1:]
    out = a[a.index('--out') + 1] if '--out' in a else '../_site'
    ndays = int(a[a.index('--days') + 1]) if '--days' in a else 21
    now = dt.datetime.now(PT); today = now.date(); tk = today.strftime('%Y%m%d')
    days = sorted({os.path.basename(f)[:8] for f in glob.glob('picks/*_final_call.txt')} |
                  {os.path.basename(f)[6:14] for f in glob.glob(f'{ST}/notes_*.txt')} | {tk}, reverse=True)[:ndays]
    os.makedirs(os.path.join(out, 'd'), exist_ok=True)
    def safe(d, rel):
        try:
            return page(d, today, now, days, rel)
        except Exception as x:   # one bad input must not stop the whole site from updating
            print(f'cards page {d}: {type(x).__name__}: {x}')
            return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
                    f'initial-scale=1"><title>NHL cards</title><style>{CSS}</style></head><body><header><div><h1>{E(d)} cards</h1></div>'
                    f'</header><main><div class="card"><p class="why">This page could not be built ({E(type(x).__name__)}). '
                    f'The cards are in the pipeline log ops/actions/status/{E(d)}.txt.</p></div></main></body></html>')
    for d in days:
        open(os.path.join(out, 'd', f'{d}.html'), 'w', encoding='utf-8').write(safe(d, '../'))
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(safe(tk, ''))
    open(os.path.join(out, '.nojekyll'), 'w').close()
    print(f'cards site: {len(days)} day(s) -> {out}')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Standalone, read-only capture of live Novig NHL prices from Novig's PUBLIC (no key, no login) catalog.
Added 2026-12-21 for the Novig capture check. NOT wired into window_pass.sh, cron, or any routine.
Costs zero Odds API / OddsPapi credits. Never places orders. Does not touch models/, challenger/, prereg/ or captures/.

Usage:
  python3 novig_capture/novig_capture.py                 # all OPEN_PREGAME NHL games
  python3 novig_capture/novig_capture.py --include-live  # also OPEN_INGAME games (live books)
  python3 novig_capture/novig_capture.py --dk            # also join free ESPN/DraftKings game lines for comparison
  python3 novig_capture/novig_capture.py --event "New Jersey"   # only games whose description contains this

Source: https://api.novig.com/v3/public/catalog/events?league=NHL and /v3/public/catalog/markets?event=<id>&limit=5000
The catalog lists best BIDS per outcome (price = probability 0-1, qty = resting size). On Novig the price to TAKE a side
is 1 - best bid on the opposite side (buying Over = filling against an Under bid). So for each market:
  take_over  = 1 - bid_under ;  take_under = 1 - bid_over     (same for home/away)
Checked against The Odds API novig feed on 2026-12-21: Odds API prices match these take prices.
Outputs: novig_capture/snapshots/<YYYYMMDD_HHMMSS>/  raw_<event>.json, events.json, novig_sog.csv, novig_gamelines.csv
Novig prices stay local (user's pinned note: Novig prices/fills stay out of the public repo).
"""
import argparse, csv, datetime as dt, json, os, sys, time, unicodedata, urllib.request
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 'https://api.novig.com/v3/public/catalog'
UA = {'User-Agent': 'Mozilla/5.0 (read-only price capture)'}

def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:  # retry transient errors only
            last = e; time.sleep(1.5 * (i + 1))
    raise last

def american(p):
    if p is None or p <= 0 or p >= 1: return None
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)

def r4(x): return None if x is None else round(x, 4)

def bids(m):
    out = {}
    for o in m.get('outcomes', []):
        side = (o.get('side') or o.get('name') or '').upper()
        b = o.get('bid')
        out[side] = (float(b['price']), b.get('qty')) if b else (None, None)
        out['_name_' + side] = o.get('name')
    return out

def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return ''.join(ch for ch in s if ch.isalnum())

def dk_lines(dates):
    """Free ESPN scoreboard DraftKings game lines keyed by normalized 'away@home'."""
    res = {}
    for d in dates:
        try: sb = get(f'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={d}')
        except Exception as e: print('DK join skipped:', e, file=sys.stderr); continue
        for e in sb.get('events', []):
            c = e['competitions'][0]
            teams = {x['homeAway']: x['team']['displayName'] for x in c['competitors']}
            o = (c.get('odds') or [{}])[0]
            def g(mm, side, k='close'):
                try: return mm[side][k]['odds']
                except Exception: return None
            tot = o.get('total', {}); ml = o.get('moneyline', {})
            res[norm(teams.get('away')) + '@' + norm(teams.get('home'))] = dict(
                dk_total=o.get('overUnder'), dk_over=g(tot, 'over'), dk_under=g(tot, 'under'),
                dk_ml_away=g(ml, 'away'), dk_ml_home=g(ml, 'home'))
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--include-live', action='store_true')
    ap.add_argument('--dk', action='store_true')
    ap.add_argument('--event', default='')
    ap.add_argument('--out', default=os.path.join(HERE, 'snapshots'))
    a = ap.parse_args()
    now = dt.datetime.now(PT)
    snap = os.path.join(a.out, now.strftime('%Y%m%d_%H%M%S')); os.makedirs(snap, exist_ok=True)
    ev = get(f'{BASE}/events?league=NHL&limit=100')
    json.dump(ev, open(os.path.join(snap, 'events.json'), 'w'))
    ok = {'OPEN_PREGAME'} | ({'OPEN_INGAME'} if a.include_live else set())
    games = [e for e in ev.get('items', []) if e.get('status') in ok and ' @ ' in e.get('description', '')
             and a.event.lower() in e.get('description', '').lower()]
    sog_rows, gl_rows, dates = [], [], set()
    for e in games:
        start = dt.datetime.fromtimestamp(e['startsTs'] / 1000, PT)
        dates |= {start.strftime('%Y%m%d'), (start - dt.timedelta(days=1)).strftime('%Y%m%d')}
        d = get(f"{BASE}/markets?event={e['eventId']}&limit=5000")
        json.dump(d, open(os.path.join(snap, 'raw_' + e['description'].replace(' ', '_').replace('@', 'at') + '.json'), 'w'))
        away, home = [x.strip() for x in e['description'].split(' @ ', 1)]
        base = dict(captured_pt=now.isoformat(timespec='seconds'), game=e['description'], away=away, home=home,
                    start_pt=start.isoformat(timespec='minutes'), event_status=e['status'], novig_event_id=e['eventId'])
        for m in d.get('items', []):
            mt = m.get('marketType')
            if mt == 'SHOTS_ON_GOAL':
                b = bids(m); bo, bu = b.get('OVER', (None, None)), b.get('UNDER', (None, None))
                take_o = 1 - bu[0] if bu[0] is not None else None
                take_u = 1 - bo[0] if bo[0] is not None else None
                player = m['description'].replace(f" {m.get('strike')} SHOTS_ON_GOAL", '').strip()
                two = take_o is not None and take_u is not None
                s = (take_o + take_u) if two else None
                mid_o = ((bo[0] + take_o) / 2) if (bo[0] is not None and take_o is not None) else None
                sog_rows.append(dict(base, market_id=m['marketId'], player=player, line=m.get('strike'), market_status=m.get('status'),
                    bid_over=bo[0], bid_over_qty=bo[1], bid_under=bu[0], bid_under_qty=bu[1],
                    take_over_p=r4(take_o), take_over_american=american(take_o), take_under_p=r4(take_u), take_under_american=american(take_u),
                    both_sides_takeable=two, take_sum=r4(s), tight_two_sided=(two and s <= 1.10),
                    mid_over_p=r4(mid_o), volume=m.get('volume'), open_interest=m.get('openInterest')))
            elif mt in ('MONEY', 'TOTAL', 'SPREAD'):
                outs = m.get('outcomes', [])
                row = dict(base, market_id=m['marketId'], market=mt, strike=m.get('strike'), description=m.get('description'),
                           volume=m.get('volume'), open_interest=m.get('openInterest'))
                for i, o in enumerate(outs[:2]):
                    other = [x for x in outs if x is not o]
                    ob = other[0].get('bid') if other else None
                    take = 1 - float(ob['price']) if ob else None
                    k = 'a' if i == 0 else 'b'
                    row[f'outcome_{k}'] = o.get('name')
                    row[f'bid_{k}'] = float(o['bid']['price']) if o.get('bid') else None
                    row[f'bid_{k}_qty'] = o['bid'].get('qty') if o.get('bid') else None
                    row[f'take_{k}_p'] = r4(take); row[f'take_{k}_american'] = american(take)
                ta, tb = row.get('take_a_p'), row.get('take_b_p')
                row['take_sum'] = r4(ta + tb) if ta is not None and tb is not None else None
                # distance of the take-price midpoint from 50/50: smallest = main line
                row['main_dist'] = r4(abs(((ta + (1 - tb)) / 2) - 0.5)) if ta is not None and tb is not None else None
                gl_rows.append(row)
        time.sleep(0.25)
    # mark main total / main spread per game
    for g in {r['game'] for r in gl_rows}:
        for mt in ('TOTAL', 'SPREAD'):
            cand = [r for r in gl_rows if r['game'] == g and r['market'] == mt and r['main_dist'] is not None]
            if cand:
                best = min(r['main_dist'] for r in cand)
                near = [r for r in cand if r['main_dist'] - best <= 0.0101]  # ties (e.g. 5.5 and 6.5 equally balanced) all flagged
                for r in cand: r['is_main'] = r in near
                for r in near: r['main_tied'] = len(near) > 1
    if a.dk and gl_rows:
        dk = dk_lines(sorted(dates))
        for r in gl_rows:
            r.update(dk.get(norm(r['away']) + '@' + norm(r['home']), {}))
    def write(fn, rows):
        if not rows: return
        cols = []
        for r in rows:
            for k in r:
                if k not in cols: cols.append(k)
        with open(os.path.join(snap, fn), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    write('novig_sog.csv', sog_rows); write('novig_gamelines.csv', gl_rows)
    n_two = sum(1 for r in sog_rows if r['both_sides_takeable']); n_tight = sum(1 for r in sog_rows if r['tight_two_sided'])
    print(f'Novig public capture {now.strftime("%Y-%m-%d %H:%M PT")}: {len(games)} games, {len(sog_rows)} SOG markets '
          f'({n_two} with both sides takeable, {n_tight} tight two-sided <=1.10), {len(gl_rows)} game-line markets -> {snap}')
    for r in gl_rows:
        if r['market'] == 'TOTAL' and r.get('is_main'):
            extra = f" | DK {r.get('dk_total')} O {r.get('dk_over')} U {r.get('dk_under')}" if a.dk else ''
            tie = ' (tied main)' if r.get('main_tied') else ''
            print(f"  {r['game']}: Novig total {r['strike']}{tie} take {r.get('outcome_a')} {r.get('take_a_american')} / {r.get('outcome_b')} {r.get('take_b_american')}{extra}")
            if a.dk and r.get('dk_total') is not None and abs(float(r['dk_total']) - float(r['strike'])) > 1e-9:
                for q in gl_rows:
                    if q['game'] == r['game'] and q['market'] == 'TOTAL' and abs(float(q['strike']) - float(r['dk_total'])) < 1e-9:
                        print(f"      Novig at DK's {q['strike']}: take {q.get('outcome_a')} {q.get('take_a_american')} / {q.get('outcome_b')} {q.get('take_b_american')}")

if __name__ == '__main__':
    main()

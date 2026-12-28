"""Novig trader, Phase 1 (Paper only). Reads Novig shots-on-goal lines and posts the Novig list as maker-only orders.

Run from nhl-sog/ on the box:
  python3 novig/trader.py check  [--env paper|prod]   keys load, clock, account, subaccounts
  python3 novig/trader.py setup  --fund 100           Paper: open a subaccount, make its trading key, fund it
  python3 novig/trader.py probe  [--env paper|prod]   print NHL shots market types and 2 raw markets (to check field names)
  python3 novig/trader.py lines  [--env paper|prod]   save every NHL shots line to novig/lines/ (private)
  python3 novig/trader.py trade  DATE HHMM [--stake 1] [--dry-run]   post that pass's Novig list (Paper)
  python3 novig/trader.py status [--save]             resting orders, fills, positions, balance
  python3 novig/trader.py cancel-all                  cancel every resting order

Safety:
  - LIVE_TRADING is False: setup, trade and cancel-all refuse --env prod. Reading prod lines with a management key is
    allowed (a management key can't place orders).
  - Orders are post-only (tif PO): Novig rejects them rather than let them take liquidity. Each carries a ttl that ends
    5 minutes before the game; Novig also voids every resting order when a game goes live.
  - Caps: --stake per side (default $1), at most --per-game sides per game (default 2), --day-cap dollars per day
    (default $20), and never more than the subaccount balance.
  - A file named novig/STOP stops trading: `trade` then cancels everything and exits.
  - The trading log (novig/trader_log.csv), lines and fills are git-ignored: Novig's member agreement bars redistributing
    its prices, and the repo is public.
Exit code is always 0 for `trade` (the window pass treats it as non-fatal); problems are printed and logged."""
import csv, datetime as dt, json, math, os, re, sys, time, unicodedata, uuid
import novig_api as nv

HERE = nv.HERE; ROOT = nv.ROOT
LIVE_TRADING = False
CONTRACT_USD = 0.01          # docs: a winning contract pays full value, 1 cent; cost = qty x price x 0.01
LOG = os.path.join(HERE, 'trader_log.csv'); STOP = os.path.join(HERE, 'STOP')
LINES_DIR = os.path.join(HERE, 'lines'); FILLS = os.path.join(HERE, 'api_fills.csv')
TTL_BUFFER_S = 300


def arg(name, default=None, cast=str):
    return cast(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


ENV = arg('--env', 'paper')


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', re.sub(r"[^a-z ]", ' ', s)).strip()


def snap_down(p):
    """Novig price grid: 0.001-0.050 step 0.001, 0.055-0.945 step 0.005, 0.950-0.999 step 0.001. Every order buys, so snap down."""
    p = float(p)
    if p < 0.001: return None
    if p <= 0.050: v = math.floor(p * 1000 + 1e-9) / 1000
    elif p < 0.055: v = 0.050
    elif p <= 0.945: v = math.floor(p * 200 + 1e-9) / 200
    elif p < 0.950: v = 0.945
    else: v = min(math.floor(p * 1000 + 1e-9) / 1000, 0.999)
    return f'{v:.3f}'


def items_of(r):
    if isinstance(r, list): return r
    if isinstance(r, dict):
        for k in ('items', 'data', 'markets', 'events', 'results'):
            if isinstance(r.get(k), list): return r[k]
    return []


def next_cursor(r):
    if isinstance(r, dict):
        for k in ('cursor', 'nextCursor', 'next'):
            if r.get(k): return r[k]
    return None


def paged(c, path, query, max_pages=20):
    out, q = [], dict(query)
    for _ in range(max_pages):
        try:
            r = c.call('GET', path, q)
        except nv.NovigError as e:
            if e.status == 400 and int(q.get('limit', 0)) > 25: q['limit'] = 25; r = c.call('GET', path, q)
            else: raise
        out += items_of(r); cur = next_cursor(r)
        if not cur: break
        q['after'] = cur  # docs: pass the previous page's `next` as `after`
    return out


# ---------- market discovery ----------
def shot_types(c):
    r = c.call('GET', '/v3/types/markets')
    names = []
    for t in items_of(r) or (r if isinstance(r, list) else []):
        n = t if isinstance(t, str) else (t.get('marketType') or t.get('name') or t.get('type') or '')
        if 'SHOT' in str(n).upper() and 'BLOCK' not in str(n).upper() and 'ATTEMPT' not in str(n).upper() and 'PROTECTED' not in str(n).upper():
            names.append(n)
    return sorted(set(names))


def player_map(c):
    """marketId -> player name, from GET /v3/catalog/participants (players carry the IDs of the markets about them)."""
    m = {}
    def walk(o):
        if isinstance(o, dict):
            name = o.get('name') or o.get('fullName') or o.get('displayName')
            ids = o.get('marketIds') or o.get('markets')
            if name and isinstance(ids, list):
                for x in ids:
                    mid = x if isinstance(x, str) else (x.get('marketId') if isinstance(x, dict) else None)
                    if mid: m[mid] = name
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    try:
        walk(paged(c, '/v3/catalog/participants', {'league': 'NHL', 'limit': 100}))
    except nv.NovigError as e:
        print(f'participants unavailable ({e.status}); falling back to market descriptions')
    return m


def strike_of(mk):
    for k in ('strike', 'line', 'threshold', 'points', 'value'):
        if mk.get(k) not in (None, ''):
            try: return float(mk[k])
            except (TypeError, ValueError): pass
    d = str(mk.get('description', ''))
    m = re.search(r'(\d+(?:\.\d+)?)\s*\+', d) or re.search(r'(\d+\.5)', d)
    return float(m.group(1)) if m else None


def side_of(o):
    s = str(o.get('side') or '').upper()
    if s in ('OVER', 'UNDER', 'YES', 'NO'): return s
    n = str(o.get('name', '')).upper()
    for w in ('OVER', 'UNDER', 'YES', 'NO'):
        if re.search(rf'\b{w}\b', n): return w
    return ''


def player_from_desc(desc):
    """Novig market descriptions look like 'Timo Meier 5.5 SHOTS_ON_GOAL'; older formats used 'Name - ...'."""
    d = re.sub(r'\s+\d+(?:\.\d+)?\s+[A-Z_]+$', '', str(desc or '')).strip()
    return re.split(r'\s[—–-]\s', d)[0].strip()


def shots_markets(c, types=None):
    types = types or shot_types(c)
    pm = player_map(c); now_ms = int(time.time() * 1000); rows = []
    try:
        events = {e.get('eventId') or e.get('id'): e for e in paged(c, '/v3/catalog/events', {'league': 'NHL', 'limit': 100})}
    except nv.NovigError as e:
        print(f'events unavailable ({e.status})'); events = {}
    for t in types:
        for mk in paged(c, '/v3/catalog/markets', {'league': 'NHL', 'marketType': t, 'limit': 100}):
            if str(mk.get('status', 'OPEN')).upper() not in ('OPEN', 'OPEN_PREGAME'): continue
            outs = {side_of(o): o for o in mk.get('outcomes', [])}
            s = strike_of(mk)
            if s is None or not outs: continue
            yesno = 'YES' in outs or 'NO' in outs
            line = (s - 0.5) if (yesno and float(s).is_integer()) else s
            player = pm.get(mk.get('marketId')) or player_from_desc(mk.get('description', ''))
            ev = events.get(mk.get('eventId'), {})
            starts = mk.get('startsTs') or ev.get('startsTs')
            rows.append(dict(marketId=mk.get('marketId'), eventId=mk.get('eventId'), type=t, player=player, line=line, strike=s,
                             event=ev.get('description', ''), starts_ms=int(starts) if starts else None,
                             over=outs.get('OVER') or outs.get('YES'), under=outs.get('UNDER') or outs.get('NO'), description=mk.get('description', '')))
    return [r for r in rows if not r['starts_ms'] or r['starts_ms'] > now_ms]


def bid(o):
    b = (o or {}).get('bid') or {}
    try: return float(b.get('price')), int(b.get('qty') or 0)
    except (TypeError, ValueError): return None, 0


# ---------- commands ----------
def cmd_check():
    c = nv.Client(ENV, 'mgmt'); sk = c.sync_clock()
    print(f'{ENV}: management key {c.key_id[:8]}... loaded; clock offset {sk} ms')
    try: print('account balance:', c.call('GET', '/v3/account/balance'))
    except nv.NovigError as e: print('account balance:', e)
    try: print('subaccounts:', c.call('GET', '/v3/account/subaccounts'))
    except nv.NovigError as e: print('subaccounts:', e)
    print('trading key:', 'present' if nv.have_key(ENV, 'trading') else 'not set up (run setup)')


def cmd_setup():
    if ENV == 'prod' and not LIVE_TRADING: sys.exit('setup on prod is disabled in Phase 1')
    if nv.have_key(ENV, 'trading'): sys.exit('a trading key already exists in data/secrets/; delete it first only if you mean to replace it')
    fund = arg('--fund', 100.0, float)
    c = nv.Client(ENV, 'mgmt'); c.sync_clock()
    priv, pub = nv.new_trading_keypair()
    r = c.call('POST', '/v3/account/subaccounts', body={'label': 'nhl-sog-paper', 'publicKey': pub, 'algorithm': 'Ed25519'})
    kid = r['keyId']; pem, kidf = nv.key_paths(ENV, 'trading')
    with open(pem, 'wb') as f: f.write(priv)
    with open(kidf, 'w') as f: f.write(kid + '\n')
    os.chmod(pem, 0o600); os.chmod(kidf, 0o600)
    print(f'subaccount opened; trading key {kid[:8]}... saved to data/secrets/')
    t = c.call('POST', f'/v3/account/subaccounts/{kid}/transfer', body={'direction': 'fund', 'amount': f'{fund:.5f}', 'clientTransferId': f'nhl-sog-fund-{uuid.uuid4().hex[:12]}'})
    print('funding accepted (202 means accepted, not moved yet):', t)
    for _ in range(10):
        time.sleep(2)
        r2 = c.call('GET', '/v3/account/subaccounts'); subs = items_of(r2) or (r2 if isinstance(r2, list) else [])
        row = next((s for s in subs if isinstance(s, dict) and s.get('keyId') == kid), None)
        if row and float(row.get('balance') or 0) > 0: print('subaccount balance:', row.get('balance')); return
    print('balance not showing yet; run `check` in a minute')


def cmd_probe():
    c = nv.Client(ENV, 'mgmt'); c.sync_clock()
    types = shot_types(c); print('NHL shot market types:', types or 'none found')
    allt = c.call('GET', '/v3/types/markets'); print('all market types (first 60):', json.dumps(items_of(allt) or allt)[:1500])
    for t in types[:2]:
        mk = paged(c, '/v3/catalog/markets', {'league': 'NHL', 'marketType': t, 'limit': 2}, max_pages=1)
        for m in mk[:2]: print(f'\n--- {t} sample market ---\n' + json.dumps(m, indent=1)[:2500])
    p = c.call('GET', '/v3/catalog/participants', {'league': 'NHL', 'limit': 2})
    print('\n--- participants sample ---\n' + json.dumps(p, indent=1)[:2000])


def cmd_lines():
    c = nv.Client(ENV, 'mgmt'); c.sync_clock()
    rows = shots_markets(c); os.makedirs(LINES_DIR, exist_ok=True)
    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M'); f = os.path.join(LINES_DIR, f'{stamp}_{ENV}.csv')
    with open(f, 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['captured', 'event', 'player', 'line', 'over_bid', 'over_bid_qty', 'under_bid', 'under_bid_qty', 'over_ask', 'under_ask', 'starts_utc', 'marketId', 'type'])
        for r in rows:
            ob, oq = bid(r['over']); ub, uq = bid(r['under'])
            w.writerow([stamp, r['event'], r['player'], r['line'], ob, oq, ub, uq, None if ub is None else round(1 - ub, 3), None if ob is None else round(1 - ob, 3),
                        dt.datetime.fromtimestamp(r['starts_ms'] / 1000, dt.timezone.utc).isoformat() if r['starts_ms'] else '', r['marketId'], r['type']])
    print(f'{len(rows)} NHL shots lines saved to novig/lines/{os.path.basename(f)}')


def log_rows(rows):
    new = not os.path.exists(LOG)
    cols = ['written_utc', 'env', 'list_id', 'game', 'player', 'side', 'line', 'agrees_n', 'fair_p', 'post_p', 'price_sent', 'qty', 'cost_est',
            'own_bid', 'market_offer', 'marketId', 'outcomeId', 'starts_utc', 'ttl_ms', 'status', 'orderId', 'detail']
    with open(LOG, 'a', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
        if new: w.writeheader()
        for r in rows: w.writerow(r)


def cmd_trade():
    try:
        DATE, HHMM = sys.argv[2], sys.argv[3]
    except IndexError:
        print('usage: trade DATE HHMM'); return
    lid = f'{DATE}_{HHMM}'; dry = '--dry-run' in sys.argv
    stake = arg('--stake', 1.0, float); per_game = arg('--per-game', 2, int); day_cap = arg('--day-cap', 20.0, float)
    if ENV == 'prod' and not LIVE_TRADING: print('trade on prod is disabled in Phase 1'); return
    if not nv.have_key(ENV, 'trading'): print(f'novig trader: no {ENV} trading key yet (run setup); skipped'); return
    c = nv.Client(ENV, 'trading'); c.sync_clock()
    if os.path.exists(STOP):
        print('novig/STOP present: cancelling all resting orders and not trading')
        try: c.call('DELETE', '/v3/orders')
        except nv.NovigError as e: print('cancel-all:', e)
        return
    PL = os.path.join(HERE, 'post_log.csv')
    rows = [r for r in csv.DictReader(open(PL)) if r['list_id'] == lid and r['in_band'] == 'True'] if os.path.exists(PL) else []
    if not rows: print(f'novig trader: no in-band sides for {lid}'); return
    done, spent = set(), 0.0
    if os.path.exists(LOG):
        for r in csv.DictReader(open(LOG)):
            if r['env'] == ENV and r['status'] == 'PLACED':
                done.add((r['list_id'][:8], norm(r['player']), r['side'], r['line']))
                if r['list_id'][:8] == DATE: spent += float(r['cost_est'] or 0)
    mkts = shots_markets(nv.Client(ENV, 'mgmt') if nv.have_key(ENV, 'mgmt') else c)
    by_player = {}
    for m in mkts: by_player.setdefault(norm(m['player']), []).append(m)
    rows.sort(key=lambda r: -int(r['agrees_n']))
    per, out, now = {}, [], dt.datetime.now(dt.timezone.utc)
    for r in rows:
        rec = dict(written_utc=now.isoformat(), env=ENV, list_id=lid, game=r['game'], player=r['player'], side=r['side'], line=r['line'],
                   agrees_n=r['agrees_n'], fair_p=r['fair_p'], post_p=r['post_p'])
        key = (DATE, norm(r['player']), r['side'], r['line'])
        if key in done: rec.update(status='SKIPPED_DUPLICATE'); out.append(rec); continue
        if per.get(r['game'], 0) >= per_game: rec.update(status='SKIPPED_PER_GAME_CAP'); out.append(rec); continue
        cands = by_player.get(norm(r['player'])) or []
        if not cands:
            parts = norm(r['player']).split(); cands = [m for k, v in by_player.items() for m in v if parts and k.split()[-1:] == parts[-1:] and k[:1] == parts[0][:1]]
        cands = [m for m in cands if abs(float(m['line']) - float(r['line'])) < 1e-6]
        teams = [w for w in norm(r['game']).replace(' at ', '|').split('|')]
        if len(cands) > 1: cands = [m for m in cands if any(t.split()[-1] in norm(m['event']) for t in teams if t)] or cands
        if len(cands) != 1: rec.update(status='NO_MATCH', detail=f'{len(cands)} candidate markets'); out.append(rec); continue
        m = cands[0]; o = m['over'] if r['side'] == 'OVER' else m['under']; opp = m['under'] if r['side'] == 'OVER' else m['over']
        if not o or not o.get('outcomeId'): rec.update(status='NO_MATCH', detail='outcome missing'); out.append(rec); continue
        price = snap_down(r['post_p'])
        own_b, _ = bid(o); opp_b, _ = bid(opp); offer = None if opp_b is None else round(1 - opp_b, 3)
        ttl = (m['starts_ms'] - TTL_BUFFER_S * 1000 - int(time.time() * 1000)) if m['starts_ms'] else None
        qty = int(stake / (float(price) * CONTRACT_USD)) if price else 0; cost = round(qty * float(price) * CONTRACT_USD, 2)
        rec.update(price_sent=price, qty=qty, cost_est=cost, own_bid=own_b, market_offer=offer, marketId=m['marketId'], outcomeId=o['outcomeId'],
                   starts_utc=dt.datetime.fromtimestamp(m['starts_ms'] / 1000, dt.timezone.utc).isoformat() if m['starts_ms'] else '', ttl_ms=ttl)
        if ttl is not None and ttl < 60_000: rec.update(status='SKIPPED_TOO_CLOSE'); out.append(rec); continue
        if not price or qty <= 0: rec.update(status='SKIPPED_PRICE'); out.append(rec); continue
        if spent + cost > day_cap: rec.update(status='SKIPPED_DAY_CAP'); out.append(rec); continue
        if offer is not None and offer <= float(price):
            rec.update(status='WOULD_CROSS', detail=f'market already offers {offer} (post-only would be rejected); take-at was {r["fair_p"]}'); out.append(rec); continue
        body = {'outcomeId': o['outcomeId'], 'price': price, 'qty': qty, 'tif': 'PO', 'clientId': str(uuid.uuid4())}
        if ttl: body['ttl'] = int(ttl)
        if dry: rec.update(status='DRY_RUN', detail=json.dumps(body)); out.append(rec); continue
        try:
            res = c.call('POST', '/v3/orders', body=body)
            rec.update(status='PLACED', orderId=(res or {}).get('orderId', '')); spent += cost; per[r['game']] = per.get(r['game'], 0) + 1
        except nv.NovigError as e:
            rec.update(status='REJECTED' if e.status in (400, 409, 422) else 'ERROR', detail=e.text[:200])
        out.append(rec)
    if not dry: log_rows(out)
    for r in out: print(f"{r['status']:<20} {r['player']} {r['side']} {r['line']} @ {r.get('price_sent', '')} x{r.get('qty', '')} {r.get('detail', '')}")
    print(f"novig trader {ENV}{' (dry run)' if dry else ''}: {sum(r['status'] in ('PLACED', 'DRY_RUN') for r in out)} of {len(out)} sides posted; ${spent:.2f} committed today")


def cmd_status():
    c = nv.Client(ENV, 'trading')
    for label, path in (('resting orders', '/v3/orders'), ('fills', '/v3/portfolio/fills'), ('positions', '/v3/portfolio/positions')):
        try:
            r = c.call('GET', path); its = items_of(r) or (r if isinstance(r, list) else [])
            print(f'{label}: {len(its)}'); [print('  ', json.dumps(x)[:220]) for x in its[:15]]
            if label == 'fills' and '--save' in sys.argv and its:
                new = not os.path.exists(FILLS)
                seen = set() if new else {row['id'] for row in csv.DictReader(open(FILLS))}
                with open(FILLS, 'a', newline='') as fh:
                    w = csv.writer(fh)
                    if new: w.writerow(['id', 'json'])
                    for x in its:
                        fid = str(x.get('fillId') or x.get('tradeId') or x.get('id'))
                        if fid not in seen: w.writerow([fid, json.dumps(x)])
        except nv.NovigError as e:
            print(f'{label}: {e}')
    if nv.have_key(ENV, 'mgmt'):
        try: print('subaccounts:', nv.Client(ENV, 'mgmt').call('GET', '/v3/account/subaccounts'))
        except nv.NovigError as e: print('subaccounts:', e)


def cmd_cancel_all():
    if ENV == 'prod' and not LIVE_TRADING: sys.exit('prod is disabled in Phase 1')
    print(nv.Client(ENV, 'trading').call('DELETE', '/v3/orders'))


if __name__ == '__main__':
    cmds = {'check': cmd_check, 'setup': cmd_setup, 'probe': cmd_probe, 'lines': cmd_lines, 'trade': cmd_trade, 'status': cmd_status, 'cancel-all': cmd_cancel_all}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: print(__doc__); sys.exit(0)
    try:
        cmds[sys.argv[1]]()
    except (nv.NovigError, FileNotFoundError, OSError) as e:
        print(f'novig trader: {type(e).__name__}: {e}')
        if sys.argv[1] != 'trade': sys.exit(1)

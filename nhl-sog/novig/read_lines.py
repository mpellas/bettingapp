"""Read-only Novig line reader (production by default). Reads every open NHL shots-on-goal line on Novig, saves them to
novig/lines/ (git-ignored), and checks the latest Novig list from the window pass against the live prices.

It can't trade or move money: every request goes through a GET-only client, and it never touches order, transfer or
subaccount routes. It uses your Novig MANAGEMENT key (docs: "any key reads the catalog"), which can't place orders.

Key files (nhl-sog/data/secrets/, git-ignored; see novig/README_KEYS.md):
  novig_prod_mgmt.pem       the .pem file the Novig website downloaded, renamed
  novig_prod_mgmt_key_id    the key ID shown next to it on Profile > Settings > Novig API (one line)

Usage (from nhl-sog/ on the box):
  python3 novig/read_lines.py              read prod lines, save them, compare with today's Novig list
  python3 novig/read_lines.py --probe      also save raw samples (market types, 2 markets, participants) to
                                           novig/lines/probe_<env>.json, to check field names on first run
  python3 novig/read_lines.py --env paper  same against the Paper exchange (play-money prices)
  python3 novig/read_lines.py --date 20261222   compare with that date's list instead of today's

Prices are Novig probabilities: "buy now" for a side = 1 - the best bid on the other side (docs: the book holds only
bids). The list's "take" price is DK no-vig fair; its "post" price is fair minus 2 points."""
import csv, datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import novig_api as nv
import trader as tr  # reuses the read helpers only (market discovery and parsing); nothing here trades

ENV = tr.arg('--env', 'prod')
PT = dt.timezone(dt.timedelta(hours=-8))
DAY = tr.arg('--date', dt.datetime.now(PT).strftime('%Y%m%d'))


class ReadOnlyClient(nv.Client):
    def call(self, method, path, query=None, body=None):
        if method.upper() != 'GET' or body is not None:
            raise PermissionError(f'read_lines is read-only; refused {method} {path}')
        return super().call('GET', path, query)


def pct(p): return '—' if p is None else f'{p * 100:.1f}%'


def main():
    try:
        c = ReadOnlyClient(ENV, 'mgmt')
    except FileNotFoundError as e:
        sys.exit(f'{e}\nSee novig/README_KEYS.md for where the key files go.')
    skew = c.sync_clock()
    print(f'{ENV}: key {c.key_id[:8]}... loaded; clock offset {skew} ms')
    try:
        types = tr.shot_types(c)
    except nv.NovigError as e:
        sys.exit(f'Novig refused the request: {e}\n401 = key or signature problem; 451 or 423 = location or account block.')
    print('NHL shots market types:', ', '.join(types) if types else 'none found')
    os.makedirs(tr.LINES_DIR, exist_ok=True)
    if '--probe' in sys.argv:
        probe = dict(types=c.call('GET', '/v3/types/markets'),
                     markets={t: tr.paged(c, '/v3/catalog/markets', {'league': 'NHL', 'marketType': t, 'limit': 2}, max_pages=1) for t in types[:2]},
                     participants=c.call('GET', '/v3/catalog/participants', {'league': 'NHL', 'limit': 2}))
        f = os.path.join(tr.LINES_DIR, f'probe_{ENV}.json'); json.dump(probe, open(f, 'w'), indent=1)
        print(f'raw samples saved to novig/lines/{os.path.basename(f)}')
    if not types:
        print('No shots market type found. Run with --probe and check the types list.'); return
    rows = tr.shots_markets(c, types)
    stamp = dt.datetime.now(PT).strftime('%Y%m%d_%H%M'); f = os.path.join(tr.LINES_DIR, f'{stamp}_{ENV}.csv')
    with open(f, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['captured_pt', 'event', 'player', 'line', 'over_bid', 'over_bid_qty', 'under_bid', 'under_bid_qty', 'over_buy_now', 'under_buy_now', 'starts_utc', 'marketId', 'type'])
        for r in rows:
            ob, oq = tr.bid(r['over']); ub, uq = tr.bid(r['under'])
            w.writerow([stamp, r['event'], r['player'], r['line'], ob, oq, ub, uq, None if ub is None else round(1 - ub, 3), None if ob is None else round(1 - ob, 3),
                        dt.datetime.fromtimestamp(r['starts_ms'] / 1000, dt.timezone.utc).isoformat() if r['starts_ms'] else '', r['marketId'], r['type']])
    games = len({r['eventId'] for r in rows})
    priced = sum(1 for r in rows if tr.bid(r['over'])[0] is not None or tr.bid(r['under'])[0] is not None)
    print(f'{len(rows)} open shots lines in {games} games ({priced} with resting bids); saved to novig/lines/{os.path.basename(f)}')

    # compare with the window pass's Novig list for the day
    pl = os.path.join(tr.HERE, 'post_log.csv')
    if not os.path.exists(pl): print('No novig/post_log.csv yet; nothing to compare.'); return
    L = [r for r in csv.DictReader(open(pl)) if r['list_id'].startswith(DAY) and r.get('in_band') == 'True']
    if not L: print(f'No in-band Novig list sides for {DAY}.'); return
    idx = {}
    for r in rows: idx.setdefault((tr.norm(r['player']), float(r['line'])), r)
    last = {}
    for r in rows: last.setdefault((tr.norm(r['player']).split(' ')[-1], float(r['line'])), []).append(r)
    print(f'\nNovig list for {DAY} vs live prices (buy now = what you pay to take; lower is better):')
    for s in L:
        key = (tr.norm(s['player']), float(s['line']))
        m = idx.get(key)
        if m is None:
            cand = last.get((tr.norm(s['player']).split(' ')[-1], float(s['line'])), [])
            m = cand[0] if len(cand) == 1 else None
        side = s['side'].upper(); label = f"{s['player']} {'O' if side == 'OVER' else 'U'}{s['line']}"
        fair, post = float(s['fair_p']), float(s['post_p'])
        if m is None: print(f'• {label}: not found on Novig'); continue
        mine, other = (m['over'], m['under']) if side == 'OVER' else (m['under'], m['over'])
        ob, oq = tr.bid(other); bb, bq = tr.bid(mine)
        buy = None if ob is None else 1 - ob
        if buy is not None and buy <= fair + 1e-9: verdict = f'TAKE: buy now {pct(buy)} ≤ fair {pct(fair)}'
        else: verdict = f'post at {pct(post)} (buy now {pct(buy)} > fair {pct(fair)})'
        queue = '' if bb is None else f' · best bid on your side {pct(bb)} x{bq}' + (' (at or above your post)' if bb >= post - 1e-9 else '')
        print(f'• {label}: {verdict}{queue}')


if __name__ == '__main__':
    main()

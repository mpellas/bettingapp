"""Post one window pass's card to Slack (#nhl-cards) through an Incoming Webhook. Display only: reads the pass's outputs,
changes nothing, and never fails the pass (exit 0 on any error).

Usage (from nhl-sog/):  python3 ops/send_cards.py YYYYMMDD HHMM [--dry-run]
Webhook URL: env SLACK_WEBHOOK_URL, else the file data/secrets/slack_webhook (git-ignored). No URL -> prints and skips.

Card contents (phone-sized):
  - games in the pass
  - bets from picks/<DATE>_<HHMM>_post.txt (or "No bets")
  - Novig list: the 5+ of 7 sides at any price (novig/post_log.csv), with the Novig market name
    (OVER 2.5 = 3+ Yes, UNDER 1.5 = 2+ No), post price and take price in precise % (lower is better) and DK
  - game totals (reference only): picks/<DATE>_<HHMM>_totals.txt lines, if present (added 2026-12-21)"""
import json, math, os, sys, time, urllib.request
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
args = [a for a in sys.argv[1:] if not a.startswith('--')]; DRY = '--dry-run' in sys.argv
DATE, HHMM = args[0], args[1]; lid = f'{DATE}_{HHMM}'


def fmt_am(a):
    a = int(a); return f'+{a}' if a > 0 else f'\u2212{abs(a)}'


def market(side, line):
    n = math.ceil(float(line))  # 1.5 -> 2, 2.5 -> 3
    return f"{n}+ {'Yes' if side.upper() == 'OVER' else 'No'}"


def short(name):
    p = str(name).split(); return f'{p[0][0]}. {" ".join(p[1:])}' if len(p) > 1 else str(name)


import importlib.util as _bd_util
_bd_spec = _bd_util.spec_from_file_location("book_display", "/workspace/nhl-sog/ops/book_display.py")
_bd = _bd_util.module_from_spec(_bd_spec)
_bd_spec.loader.exec_module(_bd)

def card():
    msg = _card()
    return _bd.clean_text(msg).rstrip("\n") if _bd.paused() else _bd.strip_shop_at(msg)


def _card():
    hh, mm = int(HHMM[:2]), HHMM[2:]
    when = f"{(hh - 1) % 12 + 1}:{mm} {'AM' if hh < 12 else 'PM'} PT"
    out = [f'*NHL card \u00b7 {DATE[4:6]}/{DATE[6:]} {when}*']
    pf = os.path.join(ROOT, 'picks', f'{DATE}_D_{HHMM}.csv')
    if os.path.exists(pf):
        g = pd.read_csv(pf).game.dropna().unique().tolist()
        out.append('Games: ' + '; '.join(x.replace(' at ', ' @ ') for x in g))
    # 2026-12-29 (user-approved): bets come from the official card picks/<list_id>_card.txt (ops/select_card.py), no prices.
    cf = os.path.join(ROOT, 'picks', f'{lid}_card.txt')
    CARD_FAILED = (not os.path.exists(cf)) or open(cf).read().lstrip().upper().startswith('ERROR')
    if CARD_FAILED:
        shop, other = [], []
    elif os.path.exists(cf):
        cl = [l.strip() for l in open(cf).read().splitlines() if l.strip()]
        if cl and cl != ['NONE']:
            out.append('*Bets:*')
            out += [l if l.startswith('•') else '• ' + l.lstrip('- ').strip() for l in cl]
        else:
            out.append('*Bets:* none')
        shop, other = [], []
    else:
        post = os.path.join(ROOT, 'picks', f'{lid}_post.txt')
        txt = open(post).read() if os.path.exists(post) else ''
        if _bd.paused():
            txt = _bd.clean_post(txt, lid)
        shop = [l.split(' - model')[0].replace('Fliff check: ', '').strip() for l in txt.splitlines() if l.startswith('Fliff check:')]
        other = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith(('Fliff check:', ' ', '\t'))]
    if shop:
        out.append('*Fliff shop list* (bet only at the shown Fliff price or better):')
        out += [f'\u2022 {s}' for s in shop]
    elif other:
        out += other[:6]
    elif not os.path.exists(cf):
        out.append('*Bets:* none')
    lf = os.path.join(ROOT, 'novig', 'post_log.csv')
    L = pd.read_csv(lf) if os.path.exists(lf) else pd.DataFrame()
    L = L[L.list_id == lid] if len(L) else L
    band = L
    def is_o15(r):
        return DATE >= '20261223' and str(r.side).upper() == 'OVER' and abs(float(r.line) - 1.5) < 1e-6

    if False and len(band):  # 2026-12-28: bets and why only on Slack
        out.append('*5+ of 7 sides (not bets):*')
        band_rows = sorted(list(band.itertuples()), key=lambda r: (0 if is_o15(r) else 1))
        for r in band_rows:
            hl = ' \u00b7 *\u2605 O1.5*' if is_o15(r) else ''
            out.append(f'\u2022 *{short(r.player)}* {r.side[0]}{r.line:g} ({r.agrees_n}/7){hl}')
    elif False:
        out.append('No 5+ of 7 sides')
    # 2026-12-21 (user-requested, display only): DK game total + move since open from total_test/pass_totals.py.
    tf = os.path.join(ROOT, 'picks', f'{lid}_totals.txt')
    if False and os.path.exists(tf):  # 2026-12-28 user: no prices on cards
        tl = [l.strip() for l in open(tf).read().splitlines() if l.strip().startswith('- ')]
        if tl:
            out.append('*Game totals (DK market ref, not bets):*')
            out += ['\u2022 ' + l[2:].split(' [')[0] for l in tl]
    return '\n'.join(out)


def main():
    try:
        msg = card()
    except Exception as e:
        print(f'send_cards: could not build card ({e}); skipped'); return
    # 2026-12-29 only (user-requested): passes post just a processing notice; the FINAL CALL card follows separately.
    import datetime as _dt
    _cf = os.path.join(ROOT, 'picks', f'{lid}_card.txt')
    _failed = (not os.path.exists(_cf)) or open(_cf).read().lstrip().upper().startswith('ERROR')
    _t = _dt.datetime.strptime(lid[-4:], '%H%M').strftime('%-I:%M %p')
    _held = f'Card selection failed for NHL pass {_t} PT - final card held, checking'
    if _dt.datetime.now().strftime('%Y%m%d') == '20261229':
        games = [l for l in msg.splitlines() if '@' in l and not l.lower().startswith('bets')]
        msg = 'Processing NHL pass ' + _dt.datetime.strptime(lid[-4:], '%H%M').strftime('%-I:%M %p') + ' PT' + (' - ' + '; '.join(g.strip('\u2022 ').strip().replace('Games: ', '') for g in games) if games else '') + '. Final card to follow.'
        if _failed:
            msg += ' ' + _held + '.'
    elif _failed:
        msg = _held
    if DRY:
        print(msg); return
    url = os.environ.get('SLACK_WEBHOOK_URL', '').strip()
    f = os.path.join(ROOT, 'data', 'secrets', 'slack_webhook')
    if not url and os.path.exists(f):
        url = open(f).read().strip()
    if not url:
        print('send_cards: no webhook URL (data/secrets/slack_webhook); card not sent'); return
    body = json.dumps({'text': msg}).encode()
    for i in range(2):
        try:
            req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=15) as r:
                print(f'send_cards: posted {lid} ({r.status})'); return
        except Exception as e:
            err = e; time.sleep(3)
    print(f'send_cards: post failed ({type(err).__name__}); card not sent')


if __name__ == '__main__':
    main()

"""Post the FINAL CALL for one window pass (scripted replacement for the routine's hand-written final call).

Reads the official card picks/<DATE>_<HHMM>_card.txt (ops/select_card.py) and, for shots-on-goal sides, the reasons in
picks/<DATE>_<HHMM>_card.csv. Writes picks/<DATE>_<HHMM>_final_call.txt (the record) and posts it to Slack through the
same webhook as ops/send_cards.py (env SLACK_WEBHOOK_URL, else data/secrets/slack_webhook). No URL: writes only.
Never changes the card. Exit 0 always (display only).

Usage (from nhl-sog/):  python3 ops/actions/final_call.py YYYYMMDD HHMM [--dry-run]   (--dry-run prints only, writes nothing)
Formats (match the routine's posts):
  FINAL CALL: NHL 12:35 PM PT
  <card line> - why: model +7.4 pts vs no-vig; 5 of 7 tests agree; recent form +15.6 pts vs no-vig.
  <puck line> - why: puck line model edge +5.3 pts over no-vig, market 62%; underdog +1.5.
  Only the FINAL CALL picks above are bets.
  *FINAL CALL: NO BETS* NHL 10:05 AM PT - nothing cleared every gate
  *FINAL CALL: HOLD* ... when ops/actions/pass_audit.py failed for this pass (status/audit_<date>_<HHMM>.txt)
"""
import json, os, re, sys, time, urllib.request
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
args = [a for a in sys.argv[1:] if not a.startswith('--')]; DRY = '--dry-run' in sys.argv
DATE, HHMM = args[0], args[1]; LID = f'{DATE}_{HHMM}'


def when():
    hh, mm = int(HHMM[:2]), HHMM[2:]
    return f"{(hh - 1) % 12 + 1}:{mm} {'AM' if hh < 12 else 'PM'} PT"


def reasons():
    """(player, side, line) -> 'model +X pts vs no-vig; recent +Y pts' from the card csv."""
    f = os.path.join(ROOT, 'picks', f'{LID}_card.csv')
    if not os.path.exists(f):
        return {}
    c = pd.read_csv(f)
    c = c[c.get('on_card', False) == True] if 'on_card' in c else c  # noqa: E712
    return {(str(r.player), str(r.side).upper(), float(r.line)): (str(r.status_reason), r.agrees_n) for r in c.itertuples()}


def why_sog(line, R):
    m = re.match(r'^-?\s*(.+?) \(([A-Z]{2,3})\), .*?, (OVER|UNDER) ([\d.]+), agrees (\d) of 7, model ([+-][\d.]+) pts vs no-vig', line)
    if not m:
        return None
    player, side, ln, agrees, edge = m.group(1), m.group(3), float(m.group(4)), m.group(5), m.group(6)
    sr = R.get((player, side, ln), ('', agrees))[0]
    rec = re.search(r'recent ([+-][\d.]+) pts', sr)
    parts = [f'model {edge} pts vs no-vig', f'{agrees} of 7 tests agree']
    if rec:
        parts.append(f'recent form {rec.group(1)} pts vs no-vig')
    return f"{line.lstrip('- ').strip().split(', agrees')[0]} shots - why: {'; '.join(parts)}."


def why_puck(line):
    m = re.search(r'model edge ([+-][\d.]+) pts(?:, market (\d+)%)?', line)
    if ' puck line' not in line or not m:
        return None
    head = line.lstrip('- ').strip().split(', model edge')[0]
    mk = f', market {m.group(2)}%' if m.group(2) else ''
    return f'{head} - why: puck line model edge {m.group(1)} pts over no-vig{mk}; underdog +1.5.'


def build():
    cf = os.path.join(ROOT, 'picks', f'{LID}_card.txt')
    if not os.path.exists(cf):
        return None  # no scored games in this pass: nothing to call
    lines = [l.strip() for l in open(cf).read().splitlines() if l.strip()]
    if lines and lines[0].upper().startswith('ERROR'):
        return f'*FINAL CALL: CHECK NEEDED* NHL {when()} - the card step failed ({lines[0][:120]}); no bets from this pass until fixed'
    if not lines or lines == ['NONE']:
        return f'*FINAL CALL: NO BETS* NHL {when()} - nothing cleared every gate'
    af = os.path.join(ROOT, 'ops', 'actions', 'status', f'audit_{LID}.txt')
    audit = open(af).read().splitlines() if os.path.exists(af) else []
    if audit and audit[0].startswith('FAIL'):
        why = '; '.join(l[4:].strip() for l in audit[1:] if l.startswith('FAIL'))[:300]
        return (f'*FINAL CALL: HOLD* NHL {when()} - the pipeline self-check failed ({why}). Not bets until checked. '
                'Card as produced:\n' + '\n'.join(l.lstrip('- ').strip() for l in lines))
    R = reasons(); out = [f'FINAL CALL: NHL {when()}']
    for l in lines:
        out.append(why_puck(l) or why_sog(l, R) or l.lstrip('- ').strip())
    out.append('Only the FINAL CALL picks above are bets.')
    return '\n'.join(out)


def post(msg):
    url = os.environ.get('SLACK_WEBHOOK_URL', '').strip()
    f = os.path.join(ROOT, 'data', 'secrets', 'slack_webhook')
    if not url and os.path.exists(f):
        url = open(f).read().strip()
    if not url:
        print('final_call: no webhook URL; written only'); return
    body = json.dumps({'text': msg}).encode()
    for _ in range(2):
        try:
            req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=15) as r:
                print(f'final_call: posted {LID} ({r.status})'); return
        except Exception as e:
            err = e; time.sleep(3)
    print(f'final_call: post failed ({type(err).__name__})')


def main():
    try:
        msg = build()
    except Exception as e:
        print(f'final_call: could not build ({e}); skipped'); return
    if msg is None:
        print(f'final_call: no card for {LID}; nothing to call'); return
    print(msg)
    if not DRY:
        open(os.path.join(ROOT, 'picks', f'{LID}_final_call.txt'), 'w').write(msg + '\n')
        post(msg)


if __name__ == '__main__':
    main()

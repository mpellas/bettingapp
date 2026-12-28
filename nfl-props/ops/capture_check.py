"""NFL capture-failure check (Tester2, Nov 29, 2026; audit item 1). Read-only on frozen code: it reads
data/track/<S>_wkWW.summary.json, which the frozen track.py writes, and never edits track.py or the prereg.

The prereg's data kill rule counts only "no closing snapshot C" as a capture failure. Week 9 lost 91% of its lines
to the outage as "no pregame prediction file created before kickoff" and was never flagged. This check counts both:

    capture failures = no closing snapshot C + no pregame prediction file created before kickoff
    share            = capture failures / lines in D whose outcome is known (n_lines_D - n_pending)

A week over 20% is FAIL. Two consecutive FAIL weeks = STOP RULE TRIGGERED (stop and fix capture). It prints the
frozen rule's own share next to it, so the two can be compared. Writes data/track/capture_check.csv.

    python ops/capture_check.py [--season 2026]     exit 0 ok, 2 if the stop rule is triggered by the latest weeks
"""
import argparse, glob, json, os, re, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACK = os.path.join(ROOT, 'data', 'track')
NO_C = 'no closing snapshot C'
NO_PRE = 'no pregame prediction file created before kickoff'
LIMIT = 0.20


def rows(season):
    out = []
    for f in sorted(glob.glob(os.path.join(TRACK, f'{season}_wk[0-9][0-9].summary.json'))):
        t = json.load(open(f))
        v = t.get('voids_by_reason') or {}
        known = t['n_lines_D'] - (t.get('n_pending') or 0)
        no_c, no_pre = int(v.get(NO_C, 0)), int(v.get(NO_PRE, 0))
        share = (no_c + no_pre) / known if known else None
        out.append({'season': season, 'week': t['week'], 'n_lines_D': t['n_lines_D'], 'n_pending': t.get('n_pending', 0),
                    'no_close_C': no_c, 'no_pregame_file': no_pre, 'capture_fail_share': share,
                    'frozen_rule_share_noC_only': t.get('share_started_no_C_capture_failure'),
                    'status': 'PARTIAL' if t.get('n_pending') else ('FAIL' if share is not None and share > LIMIT else 'ok'),
                    'scored_at': t.get('scored_at')})
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--season', type=int, default=2026)
    a = ap.parse_args()
    d = rows(a.season)
    if d.empty:
        print('no weekly summaries'); return 0
    fail = (d.status == 'FAIL').astype(int)
    d['consecutive_fail'] = fail.groupby((fail != fail.shift()).cumsum()).cumsum() * fail
    d['stop_rule'] = d.consecutive_fail >= 2
    d.to_csv(os.path.join(TRACK, 'capture_check.csv'), index=False)
    for r in d.itertuples():
        fr = '–' if r.frozen_rule_share_noC_only is None else f'{r.frozen_rule_share_noC_only:.0%}'
        print(f'wk{r.week:02d} {r.status:7s} capture failures {r.no_close_C + r.no_pregame_file:3d}/'
              f'{r.n_lines_D - r.n_pending:3d} = {r.capture_fail_share:.0%} (no C {r.no_close_C}, no pregame file '
              f'{r.no_pregame_file}; frozen rule {fr})' + ('  STOP RULE' if r.stop_rule else ''))
    done = d[d.status != 'PARTIAL']
    trig = bool(len(done) and done.stop_rule.iloc[-1])
    print('STOP RULE TRIGGERED: latest two completed weeks both over 20%' if trig else 'stop rule not triggered by the latest completed weeks')
    return 2 if trig else 0


if __name__ == '__main__':
    sys.exit(main())

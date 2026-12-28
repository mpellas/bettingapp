"""Run an nflprops module unchanged (as __main__), but hand it a capture log limited to rows whose raw snapshot JSON exists
on this machine. Used Dec 20, 2026 for week 15: the repo's per-day snapshot archives (data/snapshots/<day>.tar.gz) stop
partway through Dec 14, so 16 week-15 capture rows from a Dec 14 10:05 AM PT pass had no raw files on the cloud machine and
snaplines/pregame refused to run. Only those old rows drop out; D/C for the games that were run come from fresh captures.
Unpack the archives you need first (tar -xzf data/snapshots/<day>.tar.gz -C data/snapshots).

Usage (from nfl-props/):
  python3 ops/run_available_captures.py snaplines 2026 15
  python3 ops/run_available_captures.py nflprops.pregame --season 2026 --week 15"""
import json, os, sys, runpy, tempfile
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT); sys.path.insert(0, str(ROOT / 'src'))
keep = []; drop = 0
for l in open(ROOT / 'data/snapshots/capture_log.jsonl'):
    if not l.strip(): continue
    r = json.loads(l); day = pd.Timestamp(r['captured_at_utc']).tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
    if all((ROOT / 'data/snapshots' / day / f['file']).exists() for f in r.get('files', []) if '_odds_' not in f['file']): keep.append(l)
    else: drop += 1
tmp = Path(tempfile.gettempdir()) / 'capture_log_available.jsonl'; tmp.write_text(''.join(keep))
import nflprops.snapshot as SN; SN.LOG = tmp
import nflprops.snaplines as SL; SL.LOG = tmp
print(f'(capture rows without raw files skipped: {drop})')
if sys.argv[1] == 'snaplines':
    r = SL.derive(int(sys.argv[2]), int(sys.argv[3]), 3.0, 30.0)
    print(pd.DataFrame(r['coverage']).to_string(index=False) if r['coverage'] else 'no captures'); print(json.dumps(r['files'], indent=1))
else:
    mod = sys.argv[1]; sys.argv = [mod] + sys.argv[2:]; runpy.run_module(mod, run_name='__main__', alter_sys=True)

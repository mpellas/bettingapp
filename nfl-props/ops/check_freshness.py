#!/usr/bin/env python3
"""NFL props pre-flight data freshness check (read-only; not part of the frozen code).

Run right before an NFL props pass. It never writes any file.

Checks
  1. --pregame CSV exists, is a valid non-empty CSV (header + at least 1 data row), and its mtime is
     within --max-pregame-min minutes of now (default 120).
  2. --raw-dir exists, contains at least one .json file (directly or in a subfolder), and the newest
     .json file's mtime is within --max-raw-min minutes of now (default 45).
  3. Unless --skip-hb: the capture heartbeat is within --max-hb-min minutes of now (default 25).
     Same source as ops/ensure_capture.sh: the last line starting with "=== " in logs/snapshot_loop.log,
     formatted "=== 2026-12-25T14:14:17-08:00 ===".

Exit 0: one line  OK: ...
Exit 1: one line  STALE: <failed check (age)>; ...

Usage
  python3 ops/check_freshness.py --raw-dir <dir> --pregame <csv>
        [--max-raw-min 45] [--max-pregame-min 120] [--max-hb-min 25] [--skip-hb]
        [--hb-log PATH]   # heartbeat log override, testing only
"""
import argparse
import csv
import datetime as dt
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HB_LOG = os.path.join(ROOT, "logs", "snapshot_loop.log")
HB_RE = re.compile(r"^=== (.*?) ===\s*$")


def age_min(path, now):
    return (now - os.path.getmtime(path)) / 60.0


def fmt(m):
    return f"{m:.1f} min old"


def check_pregame(path, limit, now, fails, info):
    if not os.path.exists(path):
        fails.append(f"pregame file missing ({path})")
        return
    if not os.path.isfile(path):
        fails.append(f"pregame path is not a file ({path})")
        return
    a = age_min(path, now)
    try:
        with open(path, newline="", errors="replace") as f:
            rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    except Exception as e:
        fails.append(f"pregame file unreadable ({path}): {type(e).__name__}: {e}")
        return
    if len(rows) < 2:
        fails.append(f"pregame file empty or header-only ({path}: {len(rows)} non-blank line(s), {fmt(a)})")
    elif len(rows[0]) < 2:
        fails.append(f"pregame file not a valid CSV ({path}: header has {len(rows[0])} column)")
    if a > limit:
        fails.append(f"pregame file stale ({path}: {fmt(a)} > {limit:g} min)")
    info.append(f"pregame {os.path.basename(path)} {fmt(a)} ({max(len(rows) - 1, 0)} rows)")


def newest_json(d):
    best = None
    for root, _dirs, files in os.walk(d):
        for fn in files:
            if fn.endswith(".json"):
                p = os.path.join(root, fn)
                try:
                    m = os.path.getmtime(p)
                except OSError:
                    continue
                if best is None or m > best[0]:
                    best = (m, p)
    return best


def check_raw(d, limit, now, fails, info):
    if not os.path.isdir(d):
        fails.append(f"raw dir missing ({d})")
        return
    best = newest_json(d)
    if best is None:
        fails.append(f"raw dir has no .json files ({d})")
        return
    a = (now - best[0]) / 60.0
    if a > limit:
        fails.append(f"raw JSON stale ({best[1]}: {fmt(a)} > {limit:g} min)")
    info.append(f"newest raw JSON {os.path.relpath(best[1], d)} {fmt(a)}")


def last_heartbeat(log):
    last = None
    with open(log, errors="ignore") as f:
        for line in f:
            if line.startswith("=== "):
                last = line.rstrip("\n")
    return last


def check_hb(log, limit, now, fails, info):
    if not os.path.exists(log):
        fails.append(f"capture heartbeat log missing ({log})")
        return
    line = last_heartbeat(log)
    if line is None:
        fails.append(f"capture heartbeat not found (no '=== ' line in {log})")
        return
    m = HB_RE.match(line)
    try:
        ts = dt.datetime.fromisoformat(m.group(1) if m else line[4:].strip(" ="))
        if ts.tzinfo is None:
            ts = ts.astimezone()
    except Exception:
        fails.append(f"capture heartbeat unparseable ({line!r} in {log})")
        return
    a = (now - ts.timestamp()) / 60.0
    if a > limit:
        fails.append(f"capture heartbeat stale ({ts.isoformat()}: {fmt(a)} > {limit:g} min)")
    info.append(f"heartbeat {ts.isoformat()} {fmt(a)}")


def main():
    ap = argparse.ArgumentParser(description="NFL props pre-flight freshness check (read-only)")
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--pregame", required=True)
    ap.add_argument("--max-raw-min", type=float, default=45)
    ap.add_argument("--max-pregame-min", type=float, default=120)
    ap.add_argument("--max-hb-min", type=float, default=25)
    ap.add_argument("--skip-hb", action="store_true")
    ap.add_argument("--hb-log", default=HB_LOG, help=argparse.SUPPRESS)
    a = ap.parse_args()

    now = time.time()
    fails, info = [], []
    check_pregame(a.pregame, a.max_pregame_min, now, fails, info)
    check_raw(a.raw_dir, a.max_raw_min, now, fails, info)
    if a.skip_hb:
        info.append("heartbeat skipped")
    else:
        check_hb(a.hb_log, a.max_hb_min, now, fails, info)

    if fails:
        print("STALE: " + "; ".join(fails))
        return 1
    print("OK: NFL props inputs fresh: " + "; ".join(info))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        print(f"STALE: freshness check crashed: {type(e).__name__}: {e}")
        sys.exit(1)

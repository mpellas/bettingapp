#!/usr/bin/env python3
"""NFL props pre-flight data freshness check (read-only; not part of the frozen code).

Run right before an NFL props pass. It never writes any file.

Checks (preferring internal timestamps over filesystem mtime so 'touch' cannot fool freshness):
  1. --pregame CSV exists, is a valid non-empty CSV (header + at least 1 data row), and its
     internal timestamp (companion .meta.json -> CSV timestamp column -> ISO UTC in filename ->
     mtime fallback) is within --max-pregame-min minutes of now (default 120).
  2. --raw-dir exists, contains at least one .json file (directly or in a subfolder), and the newest
     .json file's internal timestamp (JSON timestamp field -> ISO UTC in filename -> mtime fallback)
     is within --max-raw-min minutes of now (default 45).
  3. Unless --skip-hb: the capture heartbeat text inside logs/snapshot_loop.log ("=== <ISO> ===")
     is within --max-hb-min minutes of now (default 25).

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
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HB_LOG = os.path.join(ROOT, "logs", "snapshot_loop.log")
HB_RE = re.compile(r"^=== (.*?) ===\s*$")
FNAME_TS_RE = re.compile(r"(\d{8}T\d{6}Z)")
TS_KEYS = (
    "captured_at_utc", "created_at_utc", "fetched_at_utc", "pull_time_utc",
    "timestamp_utc", "scored_utc", "written_utc", "captured_at", "created_at",
    "fetched_at", "created_at_pt", "timestamp", "lastUpdated", "last_update",
)


def parse_iso_ts(val):
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        m = FNAME_TS_RE.search(val)
        if not m:
            return None
        try:
            t = dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        except ValueError:
            return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.timestamp()


def filename_ts(path):
    m = FNAME_TS_RE.search(os.path.basename(path))
    if not m:
        return None
    try:
        return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).timestamp()
    except ValueError:
        return None


def fmt(m):
    return f"{m:.1f} min old"


def pregame_timestamp(path, rows):
    # 1. Companion .meta.json (e.g. pregame_20261226T001251Z.meta.json)
    base, _ext = os.path.splitext(path)
    meta_path = base + ".meta.json"
    if os.path.isfile(meta_path):
        try:
            meta = json.load(open(meta_path))
            if isinstance(meta, dict):
                for k in TS_KEYS:
                    ts = parse_iso_ts(meta.get(k))
                    if ts is not None:
                        return ts, f"meta.json:{k}"
        except Exception:
            pass
    # 2. Timestamp column inside the CSV itself
    if len(rows) >= 2:
        hdr = [c.strip() for c in rows[0]]
        for k in TS_KEYS:
            if k in hdr:
                idx = hdr.index(k)
                vals = [parse_iso_ts(r[idx]) for r in rows[1:] if len(r) > idx]
                vals = [v for v in vals if v is not None]
                if vals:
                    return max(vals), f"csv_col:{k}"
    # 3. ISO UTC timestamp embedded in filename (pregame_YYYYMMDDTHHMMSSZ.csv)
    fts = filename_ts(path)
    if fts is not None:
        return fts, "filename"
    # 4. Fallback to filesystem mtime only if no internal timestamp exists
    return os.path.getmtime(path), "mtime_fallback"


def json_timestamp(path):
    # 1. Top-level JSON timestamp keys or max item lastUpdated
    try:
        with open(path, errors="replace") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k in TS_KEYS:
                ts = parse_iso_ts(data.get(k))
                if ts is not None:
                    return ts, f"json:{k}"
            # Check items/data list for internal lastUpdated / captured_at
            # Note: ESPN odds/props items carry market lastUpdated (can be hours before snapshot),
            # so if filename carries snapshot capture time (YYYYMMDDTHHMMSSZ), prefer the newer of
            # snapshot filename vs item lastUpdated.
            item_ts = []
            for list_key in ("items", "data", "events"):
                seq = data.get(list_key)
                if isinstance(seq, list):
                    for it in seq[:50]:
                        if isinstance(it, dict):
                            for k in TS_KEYS:
                                ts = parse_iso_ts(it.get(k))
                                if ts is not None:
                                    item_ts.append(ts)
                                    break
            fts = filename_ts(path)
            if fts is not None:
                return fts, "filename"
            now_ts = time.time() + 300
            valid_items = [t for t in item_ts if t <= now_ts]
            if valid_items:
                return max(valid_items), "json:items"
    except Exception:
        pass
    # 2. ISO UTC timestamp embedded in filename
    fts = filename_ts(path)
    if fts is not None:
        return fts, "filename"
    # 3. Fallback to mtime only when no internal timestamp exists
    return os.path.getmtime(path), "mtime_fallback"


def check_pregame(path, limit, now, fails, info):
    if not os.path.exists(path):
        fails.append(f"pregame file missing ({path})")
        return
    if not os.path.isfile(path):
        fails.append(f"pregame path is not a file ({path})")
        return
    try:
        with open(path, newline="", errors="replace") as f:
            rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    except Exception as e:
        fails.append(f"pregame file unreadable ({path}): {type(e).__name__}: {e}")
        return
    ts, src = pregame_timestamp(path, rows)
    a = (now - ts) / 60.0
    if len(rows) < 2:
        fails.append(f"pregame file empty or header-only ({path}: {len(rows)} non-blank line(s), {fmt(a)} [{src}])")
    elif len(rows[0]) < 2:
        fails.append(f"pregame file not a valid CSV ({path}: header has {len(rows[0])} column)")
    if a > limit:
        fails.append(f"pregame file stale ({path}: {fmt(a)} > {limit:g} min [{src}])")
    info.append(f"pregame {os.path.basename(path)} {fmt(a)} [{src}] ({max(len(rows) - 1, 0)} rows)")


def newest_json(d):
    best = None
    for root, _dirs, files in os.walk(d):
        for fn in files:
            if fn.endswith(".json"):
                p = os.path.join(root, fn)
                try:
                    ts, src = json_timestamp(p)
                except OSError:
                    continue
                if best is None or ts > best[0]:
                    best = (ts, src, p)
    return best


def check_raw(d, limit, now, fails, info):
    if not os.path.isdir(d):
        fails.append(f"raw dir missing ({d})")
        return
    best = newest_json(d)
    if best is None:
        fails.append(f"raw dir has no .json files ({d})")
        return
    ts, src, p = best
    a = (now - ts) / 60.0
    if a > limit:
        fails.append(f"raw JSON stale ({p}: {fmt(a)} > {limit:g} min [{src}])")
    info.append(f"newest raw JSON {os.path.relpath(p, d)} {fmt(a)} [{src}]")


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
        fails.append(f"capture heartbeat stale ({ts.isoformat()}: {fmt(a)} > {limit:g} min [log_text])")
    info.append(f"heartbeat {ts.isoformat()} {fmt(a)} [log_text]")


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

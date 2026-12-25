#!/usr/bin/env python3
"""Sync graded shot counts (actual only) from data/s2026.pkl into graded/YYYYMMDD.csv.

Read-only unless at least one actual differs and --dry-run is not set.
Never changes nv_over_C, line_C, status, or any other column. Rewrites a file
only by splicing the actual field in place, so every other byte stays identical.

Usage:
  python3 ops/sync_graded_actuals.py [--days 5] [--all] [--dry-run]

--days N   graded files whose YYYYMMDD is within the last N PT calendar days,
           i.e. date >= today_PT - N days (default 5).
--all      every graded/2026*.csv instead of the rolling window.
20261012 and 20261013 are always skipped.
"""
import argparse
import csv
import datetime as dt
import glob
import io
import os
import re
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PT = ZoneInfo("America/Los_Angeles")
SKIP = {"20261012", "20261013"}
NAME_RE = re.compile(r"^(\d{8})\.csv$")


def field_spans(line):
    """Return (fields, spans) for one CSV record. spans are [start, end) in the line text, excluding the newline."""
    fields = []
    spans = []
    i = 0
    n = len(line)
    while True:
        start = i
        if i < n and line[i] == '"':
            i += 1
            buf = []
            while i < n:
                if line[i] == '"':
                    if i + 1 < n and line[i + 1] == '"':
                        buf.append('"')
                        i += 2
                        continue
                    i += 1
                    break
                buf.append(line[i])
                i += 1
            fields.append("".join(buf))
            # quoted field ends at closing quote; trailing chars before comma stay in the span
            while i < n and line[i] != ",":
                i += 1
        else:
            while i < n and line[i] != ",":
                i += 1
            fields.append(line[start:i])
        spans.append((start, i))
        if i >= n:
            break
        i += 1  # skip comma
        if i == n:
            fields.append("")
            spans.append((i, i))
            break
    return fields, spans


def format_actual(old, shots):
    """Keep the cell's existing integer vs one-decimal style."""
    shots = int(shots)
    if old.strip() == "":
        return None  # do not fill blanks
    if "." in old:
        return f"{shots}.0"
    return str(shots)


def parse_id(value):
    value = (value or "").strip()
    if value == "":
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def load_shots(path):
    import pandas as pd
    df = pd.read_pickle(path)
    out = {}
    for pid, gid, shots in zip(df["playerId"], df["gameId"], df["shots"]):
        out[(int(pid), int(gid))] = int(shots)
    return out


def select_files(graded_dir, days, all_files, today):
    chosen = []
    cutoff = (today - dt.timedelta(days=days)).strftime("%Y%m%d")
    for path in sorted(glob.glob(os.path.join(graded_dir, "2026*.csv"))):
        m = NAME_RE.match(os.path.basename(path))
        if not m:
            continue
        day = m.group(1)
        if day in SKIP:
            continue
        if not all_files and day < cutoff:
            continue
        chosen.append(path)
    return chosen


def sync_file(path, shots, dry_run):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")
    # keep line endings exactly
    parts = text.splitlines(keepends=True)
    if not parts:
        return 0
    header_line = parts[0]
    header_body = header_line.rstrip("\r\n")
    header, _ = field_spans(header_body)
    id_col = "nhl_id" if "nhl_id" in header else ("playerId" if "playerId" in header else None)
    if id_col is None or "gameId" not in header or "actual" not in header:
        print(f"SKIP {os.path.basename(path)}: missing nhl_id/playerId, gameId, or actual", file=sys.stderr)
        return 0
    i_id = header.index(id_col)
    i_gid = header.index("gameId")
    i_act = header.index("actual")
    changed = 0
    new_parts = [header_line]
    for line in parts[1:]:
        if line.strip() == "":
            new_parts.append(line)
            continue
        nl = ""
        body = line
        if body.endswith("\r\n"):
            nl = "\r\n"
            body = body[:-2]
        elif body.endswith("\n"):
            nl = "\n"
            body = body[:-1]
        elif body.endswith("\r"):
            nl = "\r"
            body = body[:-1]
        fields, spans = field_spans(body)
        if len(fields) != len(header) or i_act >= len(fields):
            new_parts.append(line)
            continue
        pid = parse_id(fields[i_id])
        gid = parse_id(fields[i_gid])
        if pid is None or gid is None or (pid, gid) not in shots:
            new_parts.append(line)
            continue
        old = fields[i_act]
        if old.strip() == "":
            new_parts.append(line)
            continue
        try:
            old_n = float(old)
        except ValueError:
            new_parts.append(line)
            continue
        want = shots[(pid, gid)]
        if old_n == float(want):
            new_parts.append(line)
            continue
        repl = format_actual(old, want)
        if repl is None or repl == old:
            new_parts.append(line)
            continue
        a, b = spans[i_act]
        # If the original field was quoted, keep quotes around the replacement.
        original_field = body[a:b]
        if original_field.startswith('"'):
            repl_text = '"' + repl + '"'
        else:
            repl_text = repl
        body = body[:a] + repl_text + body[b:]
        new_parts.append(body + nl)
        changed += 1
    if changed and not dry_run:
        new_raw = "".join(new_parts).encode("utf-8")
        tmp = path + ".sync_tmp"
        with open(tmp, "wb") as fh:
            fh.write(new_raw)
        os.replace(tmp, path)
    return changed


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sync graded actual shot counts from data/s2026.pkl (actual column only).")
    ap.add_argument("--days", type=int, default=5, help="rolling PT window in days (default 5)")
    ap.add_argument("--all", action="store_true", help="check every graded/2026*.csv")
    ap.add_argument("--dry-run", action="store_true", help="report changes without writing")
    ap.add_argument("--graded-dir", default=os.path.join(ROOT, "graded"))
    ap.add_argument("--s2026", default=os.path.join(ROOT, "data", "s2026.pkl"))
    ap.add_argument("--today", default=None, help="override PT today YYYY-MM-DD (testing)")
    args = ap.parse_args(argv)
    if args.days < 0:
        raise SystemExit("--days must be >= 0")
    today = dt.date.fromisoformat(args.today) if args.today else dt.datetime.now(PT).date()
    shots = load_shots(args.s2026)
    files = select_files(args.graded_dir, args.days, args.all, today)
    updated_rows = 0
    updated_files = 0
    for path in files:
        n = sync_file(path, shots, args.dry_run)
        if n:
            updated_rows += n
            updated_files += 1
            mode = "would update" if args.dry_run else "updated"
            print(f"{mode} {n} row(s) in {os.path.relpath(path, ROOT) if path.startswith(ROOT) else path}")
    prefix = "DRY-RUN " if args.dry_run else ""
    print(f"{prefix}OK: checked {len(files)} files, updated {updated_rows} rows across {updated_files} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())

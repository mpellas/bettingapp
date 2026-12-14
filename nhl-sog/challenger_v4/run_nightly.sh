#!/bin/bash
# challenger v4 nightly (PAPER ONLY; approved by yinzerduck in the Betting App room, Dec 6 2026).
# Forward-only (slate dates >= 20261207): rebuilds the stored-DFO slot table from captures/, scores each player-line once, grades finals,
# writes challenger_v4/forward_log.csv, forward_summary.md, forward_majority.csv. Free NHL.com endpoints only; no Odds API / Fliff credits,
# no frozen file, no --rescore. Idempotent. Run AFTER ensure_capture/fetch has refreshed data/s2026.pkl and after that night's games are final.
# Usage: challenger_v4/run_nightly.sh [YYYYMMDD ...]   (default: every date from 20261207 through today PT)
set -u -o pipefail
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
PY=${PYTHON:-python3}
mkdir -p challenger_v4/logs
LOG=challenger_v4/logs/nightly_$(TZ=America/Los_Angeles date +%Y%m%d).log
echo "[$(TZ=America/Los_Angeles date '+%F %T PT')] v4 run_nightly start $*" >> "$LOG"
$PY challenger_v4/pull_onice.py --workers 4 2>&1 | tail -2 >> "$LOG"   # free shift charts + play-by-play for newly completed games (opponent D-unit feature)
$PY challenger_v4/forward_v4.py "$@" 2>&1 | tee -a "$LOG"
rc=${PIPESTATUS[0]}
echo "[$(TZ=America/Los_Angeles date '+%F %T PT')] v4 run_nightly exit $rc" >> "$LOG"
exit $rc

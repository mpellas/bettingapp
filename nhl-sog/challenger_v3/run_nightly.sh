#!/bin/bash
# challenger v3 nightly (paper only; approved by yinzerduck in the Betting App room, Nov 29 2026).
# Forward-only (slate dates >= 20261130): logs v3 probabilities + grades to challenger_v3/forward_log.csv,
# maintains shadow/skip_over25/ and shadow/skip_home_under/, and writes challenger_v3/forward_tags.csv.
# Network: free NHL.com score + boxscore endpoints only. No Odds API / Fliff credits, no frozen file, no --rescore.
# Usage: challenger_v3/run_nightly.sh [YYYYMMDD ...]   (default: every date from 20261130 through today PT)
# Safe to re-run (idempotent): probabilities are written once per player-line and never recomputed.
set -u -o pipefail
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
PY=${PYTHON:-python3}
mkdir -p challenger_v3/logs
LOG=challenger_v3/logs/nightly_$(TZ=America/Los_Angeles date +%Y%m%d).log
echo "[$(TZ=America/Los_Angeles date '+%F %T PT')] run_nightly start $*" >> "$LOG"
$PY challenger_v3/forward_v3.py "$@" 2>&1 | tee -a "$LOG"
rc=${PIPESTATUS[0]}
echo "[$(TZ=America/Los_Angeles date '+%F %T PT')] run_nightly exit $rc" >> "$LOG"
exit $rc

#!/bin/bash
# One-off diagnostic: re-run the challenger step for the latest scored pass in a throwaway copy, output to status/.
cd "$(dirname "$0")/../.." || exit 0
D=$(TZ=America/Los_Angeles date +%Y%m%d); P=$(ls picks/${D}_D_[0-9][0-9][0-9][0-9].csv 2>/dev/null | tail -1)
OUT=ops/actions/status/diag_challenger_${D}.txt
[ -n "$P" ] || { echo "no pass file for $D" > "$OUT"; exit 0; }
rm -rf /tmp/diag && mkdir -p /tmp/diag && cp -a . /tmp/diag/nhl-sog 2>/dev/null
( cd /tmp/diag/nhl-sog && timeout 600 python3 challenger/predict_challenger.py "$D" --window-only --picks "$P" ) > "$OUT" 2>&1
echo "exit $?" >> "$OUT"

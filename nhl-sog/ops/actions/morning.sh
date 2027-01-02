#!/bin/bash
# Morning job (runbook step M): refresh data, grade yesterday, run the paper-test graders, health check. Run from nhl-sog/.
# Slack posts (health check, Monday weekly report) happen only when SLACK_WEBHOOK_URL is set.
set -u
PY=${PYTHON:-python3}
T="$PY ops/actions/throttle.py"   # NHL calls: 2 threads, backoff on 429 (shared runner IPs)
Y=${1:-$(TZ=America/Los_Angeles date -d yesterday +%Y%m%d)}
if [ "${SKIP_IF_DONE:-}" = true ] && [ -f "ops/actions/status/health_$(TZ=America/Los_Angeles date +%Y%m%d).txt" ]; then
  echo "today's morning job already ran; skipping (GitHub started this scheduled run late)"; exit 0
fi
step(){ echo "::group::$1"; shift; timeout 1200 "$@"; rc=$?; echo "::endgroup::"; [ $rc -ne 0 ] && echo "WARN step failed (exit $rc): $*"; return 0; }
bash ops/actions/refresh_data.sh
if [ -f "picks/${Y}_D.csv" ]; then step grade $T grade.py "$Y"; else echo "no picks/${Y}_D.csv: nothing to grade for $Y"; fi
step sync_actuals $T ops/sync_graded_actuals.py
step grade_report $T grade_report.py
step majority $T majority/grade_majority.py
step extra_markets $T extra_markets/grade_extra_nhl.py "$Y"
step v5 $PY challenger_v5/grade_v5.py
step v6 $PY challenger_v6/grade_v6.py
step points $T points_test/grade_pt.py
step pick_rule $PY pick_rule_test/grade_pick_rule.py
step cal2 $PY sidecars/cal2/grade_cal2.py
step site $PY site/build_site.py
# weekly drill (Wednesdays): the same subset checks each week; the Wednesday idea scout reads the file and reports flags
if [ "$(TZ=America/Los_Angeles date +%u)" = 3 ]; then
  step drill $PY -m research.kit.examples.weekly_drill --out "ops/actions/status/drill_$(TZ=America/Los_Angeles date +%Y%m%d).txt"
fi
# health check: posts to Slack only if SLACK_WEBHOOK_URL is set; its text is always kept for the phone summaries
mkdir -p ops/actions/status
step health $PY ops/health_check.py > "ops/actions/status/health_$(TZ=America/Los_Angeles date +%Y%m%d).txt" 2>&1

#!/bin/bash
# Morning job (runbook step M): refresh data, grade yesterday, run the paper-test graders, health check. Run from nhl-sog/.
# Slack posts (health check, Monday weekly report) happen only when SLACK_WEBHOOK_URL is set.
set -u
PY=${PYTHON:-python3}
Y=${1:-$(TZ=America/Los_Angeles date -d yesterday +%Y%m%d)}
step(){ echo "::group::$1"; shift; timeout 1200 "$@"; rc=$?; echo "::endgroup::"; [ $rc -ne 0 ] && echo "WARN step failed (exit $rc): $*"; return 0; }
bash ops/actions/refresh_data.sh
if [ -f "picks/${Y}_D.csv" ]; then step grade $PY grade.py "$Y"; else echo "no picks/${Y}_D.csv: nothing to grade for $Y"; fi
step sync_actuals $PY ops/sync_graded_actuals.py
step grade_report $PY grade_report.py
step majority $PY majority/grade_majority.py
step extra_markets $PY extra_markets/grade_extra_nhl.py "$Y"
step v5 $PY challenger_v5/grade_v5.py
step v6 $PY challenger_v6/grade_v6.py
step points $PY points_test/grade_pt.py
step pick_rule $PY pick_rule_test/grade_pick_rule.py
step cal2 $PY sidecars/cal2/grade_cal2.py
step site $PY site/build_site.py
step health $PY ops/health_check.py

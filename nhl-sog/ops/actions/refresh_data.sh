#!/bin/bash
# Data refresh (runbook step M1); also the fallback when a pass finds stale inputs. Run from nhl-sog/.
# Re-pulls the last 3 game dates (picks up NHL stat corrections) and adds last night, then rebuilds every input the
# passes need. SAFE: data/s2026.pkl is backed up first and restored if the fetch fails or would lose rows.
set -u
PY=${PYTHON:-python3}
step(){ local name=$1; shift; echo "::group::$name"; timeout 900 "$@"; local rc=$?; echo "::endgroup::"; [ $rc -ne 0 ] && echo "WARN refresh step $name failed (exit $rc)"; return $rc; }
cp -p data/s2026.pkl /tmp/s2026_before_refresh.pkl
BEFORE=$($PY -c "import pandas as pd;print(len(pd.read_pickle('data/s2026.pkl')))")
$PY - <<'PY'
import pandas as pd
d = pd.read_pickle('data/s2026.pkl'); k = d.gameDate.astype(str).str[:10]
last3 = sorted(k.unique())[-3:]
d[~k.isin(last3)].to_pickle('data/s2026.pkl'); print('dropped', last3, 'for re-pull')
PY
# NHL calls go through ops/actions/throttle.py (2 threads, backoff on 429): runner IPs are shared and rate-limited
T="$PY ops/actions/throttle.py"
step fetch $T fetch.py
FRC=$?
AFTER=$($PY -c "import pandas as pd;print(len(pd.read_pickle('data/s2026.pkl')))" 2>/dev/null || echo 0)
if [ $FRC -ne 0 ] || [ "$AFTER" -lt "$BEFORE" ]; then
  cp -p /tmp/s2026_before_refresh.pkl data/s2026.pkl
  echo "REFRESH: fetch failed or lost rows (exit $FRC, rows $BEFORE -> $AFTER); data/s2026.pkl restored"
else
  echo "REFRESH: game logs $BEFORE -> $AFTER rows"
fi
step live_copy $PY shadow/gamelog.py
step blocks $T fetch_blocks.py
step blocks_v6 $T challenger_v6/build_blocks_v6.py
step team_games $T challenger/fetch_team.py
step puckline_teams $T models_extra/puckline/build_team_all.py
step points_data $T points_test/build_data_pt.py
step gap_check $T check_gaps.py --days 14 --box
$PY ops/check_freshness.py || true
exit 0

#!/bin/bash
# Morning data refresh (runbook step M1), also used as a fallback when a pass finds stale inputs. Run from nhl-sog/.
# Re-pulls the last 3 game dates (picks up NHL stat corrections) and adds last night, then rebuilds every input the
# passes need. Each step logs; a failing builder is reported and the next runs (check_freshness decides if a pass may run).
set -u
PY=${PYTHON:-python3}
step(){ echo "::group::$1"; shift; timeout 900 "$@"; rc=$?; echo "::endgroup::"; [ $rc -ne 0 ] && echo "WARN refresh step failed (exit $rc): $*"; return 0; }
$PY - <<'PY'
import pandas as pd
d = pd.read_pickle('data/s2026.pkl'); k = d.gameDate.astype(str).str[:10]
last3 = sorted(k.unique())[-3:]
d[~k.isin(last3)].to_pickle('data/s2026.pkl'); print('dropped', last3, 'for re-pull')
PY
step fetch $PY fetch.py
step live_copy $PY shadow/gamelog.py
step blocks $PY fetch_blocks.py
step blocks_v6 $PY challenger_v6/build_blocks_v6.py
step team_games $PY challenger/fetch_team.py
step puckline_teams $PY models_extra/puckline/build_team_all.py
step points_data $PY points_test/build_data_pt.py
step gap_check $PY check_gaps.py --days 14 --box
$PY ops/check_freshness.py || true

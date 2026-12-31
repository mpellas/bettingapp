#!/bin/bash
# Prepare a fresh runner checkout for the NHL pipeline. Idempotent. Run from the repo root.
#  - /workspace -> repo root (scripts hard-code /workspace/nhl-sog/...)
#  - prior-season game logs data/s2021..s2025.pkl rebuilt from the public parquet export (features.py globs data/s*.pkl)
#  - folders the pipeline writes but git doesn't keep (sheets/, logs/)
set -euo pipefail
ROOT=$(pwd)
if [ "$(readlink -f /workspace 2>/dev/null)" != "$ROOT" ]; then sudo ln -sfn "$ROOT" /workspace 2>/dev/null || ln -sfn "$ROOT" /workspace; fi
# challenger/select.py shadows the standard 'select' module when a script in challenger/ runs on GitHub's Python, where
# 'select' is a separate extension (built into the interpreter elsewhere). Import the real one at interpreter start, before
# the script's folder joins sys.path, for every Python process (including subprocesses). Repo files stay untouched.
SP=$(python3 -c "import site; print(site.getsitepackages()[0])")
echo "import select, selectors, socket" > "$SP/zz_bettingapp_preimport.pth" 2>/dev/null || sudo sh -c "echo 'import select, selectors, socket' > '$SP/zz_bettingapp_preimport.pth'"
python3 nhl-sog/ops/actions/restore_generated.py || echo "WARN: generated data not restored"
cd nhl-sog
mkdir -p sheets/display logs captures
python3 - <<'PY'
import os, pandas as pd
for y in range(2021, 2026):
    out = f'data/s{y}.pkl'
    if not os.path.exists(out):
        pd.read_parquet(f'../data/nhl/{y}/skater_shots.parquet').to_pickle(out)
print('prior-season logs ready')
PY
python3 shadow/gamelog.py || echo "WARN: live game-log copy not rebuilt"
timeout 600 python3 models_extra/puckline/build_team_all.py >/dev/null 2>&1 || echo "WARN: puck line team data not rebuilt"
# points test: MoneyPuck team data (not redistributable, so never committed) is fetched when the cache didn't bring it
[ -f points_test/data/mp_all_teams.csv ] || timeout 900 python3 ops/actions/throttle.py points_test/build_data_pt.py >/dev/null 2>&1 || echo "WARN: points test data not rebuilt"
echo "prep ok: /workspace -> $(readlink -f /workspace)"

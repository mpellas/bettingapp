#!/bin/bash
# Prepare a fresh runner checkout for the NHL pipeline. Idempotent. Run from the repo root.
#  - /workspace -> repo root (scripts hard-code /workspace/nhl-sog/...)
#  - prior-season game logs data/s2021..s2025.pkl rebuilt from the public parquet export (features.py globs data/s*.pkl)
#  - folders the pipeline writes but git doesn't keep (sheets/, logs/)
set -euo pipefail
ROOT=$(pwd)
if [ "$(readlink -f /workspace 2>/dev/null)" != "$ROOT" ]; then sudo ln -sfn "$ROOT" /workspace 2>/dev/null || ln -sfn "$ROOT" /workspace; fi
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
echo "prep ok: /workspace -> $(readlink -f /workspace)"

#!/bin/bash
# Shadow mode: keep the state branch's code identical to main (where model and rule changes are committed), while its
# data (captures, picks, sheets, graded, logs) stays the pipeline's own. Copies from origin/main: every tracked .py/.sh,
# the pin files (*.sha1, FREEZE_LOCK.json), models/, book settings and the workflows' helper folder. Run from the repo root.
set -euo pipefail
git fetch -q --depth 1 origin main
MAIN=$(git rev-parse FETCH_HEAD)
FILES=$(git ls-tree -r --name-only "$MAIN" -- nhl-sog | grep -E '\.(py|sh|sha1)$|FREEZE_LOCK\.json$|^nhl-sog/models/|^nhl-sog/ops/book_settings\.json$|^nhl-sog/ops/actions/|PREREG\.md$|FREEZE_AMENDMENT_.*\.md$|config\.json$|RULES\.md$|features\.json$' || true)
[ -n "$FILES" ] && echo "$FILES" | xargs -d '\n' git checkout "$MAIN" --
echo "sync_code: $(echo "$FILES" | wc -l) code/pin files synced from main ${MAIN:0:7}"

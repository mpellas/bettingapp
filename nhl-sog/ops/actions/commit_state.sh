#!/bin/bash
# Commit and push pipeline outputs to the state branch (run from the repo root). Safe to call often; no-op when clean.
# Captures and sheets are git-ignored on main (raw odds / duplicate outputs) but the pipeline needs them the next day,
# so they're force-added here. Novig prices, secrets and MoneyPuck data stay ignored and are never added.
set -u
MSG=${1:-"pipeline: update"}
BR=${STATE_BRANCH:-pipeline}
# one path per call: a missing path makes the whole 'git add' fail and add nothing
for p in nhl-sog docs; do [ -e "$p" ] && { git add -A -- "$p" || echo "commit_state: add failed for $p"; }; done
for p in nhl-sog/captures nhl-sog/sheets; do [ -e "$p" ] && { git add -f -- "$p" 2>/dev/null || true; }; done
for p in nhl-sog/novig/quotes_log.csv nhl-sog/novig/fills.csv nhl-sog/novig/post_log.csv nhl-sog/data/secrets \
         nhl-sog/points_test/data nhl-sog/models_extra/data; do
  git diff --cached --quiet -- "$p" 2>/dev/null || git reset -q -- "$p"
done
# never stage Novig price files, keys or secrets (guard: only reset when something matched; an empty
# 'git reset --' would unstage everything)
BAD=$(git diff --cached --name-only | grep -E '_novig|\.pem$|/secrets/' || true)
[ -n "$BAD" ] && echo "$BAD" | xargs -d '\n' git reset -q --
if git diff --cached --quiet; then echo "commit_state: nothing to commit"; exit 0; fi
git commit -q -m "$MSG" && echo "commit_state: $(git log --oneline -1)"
for i in 1 2 3; do
  git push -q origin "HEAD:$BR" && { echo "commit_state: pushed to $BR"; exit 0; }
  echo "commit_state: push failed (try $i); rebasing on origin/$BR"
  git fetch -q --depth 50 origin "$BR" && git rebase -q "origin/$BR" || { git rebase --abort 2>/dev/null; sleep 5; }
done
echo "commit_state: PUSH FAILED after 3 tries"; exit 1

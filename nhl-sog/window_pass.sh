#!/bin/bash
# One-command NHL window pass (2026-11-29, Tester1, from audit PR #2 item 4).
# Runs the order that used to live only in the routine prompts (NOTES.md "Window-only extra passes"):
#   verify_freeze.py -> ops/check_freshness.py -> predict.py -> challenger/predict_challenger.py -> shop_gate.py -> recent_form.py -> build_sheet.py -> fliff_prices.py
# Wrapper only: calls the existing scripts unchanged, never --rescore, touches no frozen file.
# The room post (picks/<date>_<T>_room.txt) and FINAL CALL are still written by the routine from the outputs.
#
# Usage: ./window_pass.sh YYYYMMDD [HHMM] [--dry-run] [--no-fliff]
#   HHMM defaults to the PT clock at start (the list tag).
#   --dry-run prints the commands only. --no-fliff stops before fliff_prices.py (no Odds API credit).
# Exit: 0 done, 3 NO_WINDOW_GAMES (nothing to do), otherwise the failing step's code; the log names the step.
set -u -o pipefail
cd "$(dirname "$(readlink -f "$0")")" || exit 1
DATE=""; T=""; DRY=0; FLIFF=1
for a in "$@"; do case "$a" in
  --dry-run) DRY=1;; --no-fliff) FLIFF=0;;
  [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) DATE=$a;;
  [0-9][0-9][0-9][0-9]) T=$a;;
  *) echo "unknown arg: $a"; exit 2;; esac; done
[ -n "$DATE" ] || { sed -n 2,13p "$0"; exit 2; }
[ -n "$T" ] || T=$(TZ=America/Los_Angeles date +%H%M)
PY=${PYTHON:-python3}
BOOK_PAUSED=0
BOOK_STATE=$($PY ops/book_display.py status) || { echo "FAILED: cannot read book settings"; exit 1; }
[ "$BOOK_STATE" = paused ] && BOOK_PAUSED=1
[ "$BOOK_PAUSED" = 1 ] && FLIFF=0
mkdir -p logs; LOG=logs/window_${DATE}_${T}.log
P=picks/${DATE}_D_${T}.csv; G=picks/${DATE}_D_${T}_GATE.csv
S=sheets/${DATE}_D_${T}_picks.xlsx; POST=picks/${DATE}_${T}_post.txt
say(){ echo "[$(TZ=America/Los_Angeles date '+%F %T PT')] $*" | tee -a "$LOG"; }
run(){ # run NAME FATAL(1/0) CMD...
  local name=$1 fatal=$2; shift 2
  say "STEP $name: $*"
  [ $DRY = 1 ] && return 0
  "$@" 2>&1 | tee -a "$LOG"; local rc=${PIPESTATUS[0]}
  if [ $rc -ne 0 ]; then
    if [ "$name" = predict ] && [ $rc -eq 3 ]; then say "NO_WINDOW_GAMES (predict exit 3), stopping"; exit 3; fi
    if [ $fatal = 1 ]; then say "FAILED at step $name (exit $rc); later steps not run"; exit $rc; fi
    say "WARN step $name exit $rc (shadow only), continuing"
  fi
}
need(){ [ $DRY = 1 ] || [ -s "$1" ] || { say "FAILED: expected output $1 missing"; exit 4; }; }
if [ "$BOOK_PAUSED" = 1 ]; then say "window pass $DATE tag $T (dry_run=$DRY)"; else say "window pass $DATE tag $T (dry_run=$DRY fliff=$FLIFF)"; fi
run verify_freeze 1 $PY verify_freeze.py   # Tester2 hash lock: exit 1 "HASH MISMATCH" stops the pass, no picks
run freshness 1 $PY ops/check_freshness.py   # pre-flight: halt loudly if game logs / live copy / blocks are stale
run predict 1 $PY predict.py "$DATE" --window-only --hhmm "$T"; need "$P"
run challenger 0 $PY challenger/predict_challenger.py "$DATE" --window-only --picks "$P"
# 2026-12-18 (user-approved, paper): challenger v5 (shrink + team strength, challenger_v5/PREREG.md) logs P(over) for this pass. Non-fatal; never changes picks.
run challenger_v5 0 $PY challenger_v5/score_v5.py "$DATE" "$T"
# 2026-12-18 (user-approved, paper): challenger v6 (v5-B + opponent blocks, 25/75 DK blend; challenger_v6/PREREG.md). Non-fatal; never changes picks.
run challenger_v6 0 $PY challenger_v6/score_v6.py "$DATE" "$T"
# 2026-12-18 (user-requested, paper): assists/points test (market + defense, player model; points_test/PREREG.md). Non-fatal; never changes picks.
run points_test 0 $PY points_test/score_pt.py "$DATE" "$T"
run shop_gate 1 $PY shop_gate.py "$DATE" "D_$T"; need "$G"
run recent_form 1 $PY recent_form.py "$P"
if [ "$BOOK_PAUSED" = 1 ]; then
  run build_sheet 1 $PY ops/book_display.py build "$P" "$G" "$S" --post "$POST"; need "$S"
else
  run build_sheet 1 $PY build_sheet.py "$P" "$G" "$S" --post "$POST"; need "$S"
  if [ $FLIFF = 1 ]; then run fliff_prices 1 $PY fliff_prices.py "$DATE" "$POST"; else say "SKIP fliff_prices (--no-fliff)"; fi
  # 2026-12-28 (user-requested): remove shop-at display text and retain the original internally for grading.
  run clean_post 1 $PY ops/book_display.py clean-new-post "$POST"
fi
# 2026-12-29 (user-approved: "Drop the dk no vig test" / "Yes turn it on"): official card without the DraftKings blended-EV check.
# Reads the sheet only; writes picks/<date>_<HHMM>_card.txt (or NONE) + picks/<date>_<HHMM>_card.csv. Never rewrites the post or sheets. Non-fatal.
# 2026-12-30 6:39 AM PT (user: "Only overs and underdog puck lines"): score the paper puck line model for the date BEFORE card
# selection so its underdog +1.5 picks can go on the card. Idempotent: a game's first valid evaluation is final and already
# evaluated games are skipped, so the routine's later score_today.py call adds nothing twice. Model and rule unchanged. Non-fatal.
run puckline_score 0 $PY models_extra/puckline/score_today.py "$DATE" || true
# 2026-12-30: card = SOG overs passing every gate + puck line model underdog +1.5 picks for this pass's games (not repeated from an
# earlier card today). Qualifying SOG unders go to picks/<list_id>_paper_unders.txt + shadow/card_unders_paper/forward.csv (paper).
# Puck line picks for this pass with card status -> picks/<list_id>_paper_puck.txt.
run select_card 0 $PY ops/select_card.py "$DATE" "$T" || true
# Re-render the display copy (sheets/display/) so card sides show "On the card". Display copy only; the internal sheet and post are not touched. Non-fatal.
if [ "$BOOK_PAUSED" = 1 ]; then run display_card 0 $PY ops/book_display.py render "$S" || true; fi
# 2026-12-06 (user-approved, display only): flag tags for the majority list -> picks/<date>_<HHMM>_majority_flags.txt + majority/flags_log.csv (dates >= 20261207). Non-fatal; no pick/gate effect.
run majority_flags 0 $PY majority/majority_flags.py "$DATE" "$T"
# 2026-12-19 (user-requested, display only): Novig price list for the 5+ of 7 sides in band -> picks/<date>_<HHMM>_novig.txt + novig/post_log.csv. Non-fatal; no pick/gate effect.
run novig_post 0 $PY novig/novig_post.py "$DATE" "$T"
# 2026-12-25 (user-approved, local only): decision-time Novig public quote snapshot -> novig/quotes_log.csv (gitignored). Non-fatal.
run novig_quotes 0 $PY novig/capture_novig_quotes.py --league NHL --gamelines || true
# 2026-12-25 (user-approved, paper only): c3ab760178+cal1 recalibration sidecar -> sidecars/cal1/forward_picks.csv. Non-fatal; never changes official picks or gates.
# 2026-12-30 3:00 PM PT: disabled; cal1 is retired and its output is ignored.
# run cal1_paper 0 $PY sidecars/cal1/log_cal1.py "$DATE" "$T" || true
# 2026-12-20 (user-requested, display only): blended probability reference (Dec 20 audit 25/75 calibrated-champion blend) -> picks/<date>_<HHMM>_blend.txt. Non-fatal; no pick/gate effect.
run blend_ref 0 $PY blend_ref/blend_ref.py "$DATE" "$T" || true
# 2026-12-21 (user-requested, display only): DK game total at decision time + move since open -> picks/<date>_<HHMM>_totals.txt + total_test/forward_totals.csv. Non-fatal; no pick/gate effect.
run pass_totals 0 $PY total_test/pass_totals.py "$DATE" "$T" || true
# 2026-12-20 (user-requested, display only): post the card to Slack #nhl-cards via webhook (SLACK_WEBHOOK_URL or data/secrets/slack_webhook). Non-fatal.
run send_cards 0 $PY ops/send_cards.py "$DATE" "$T" || true
if [ "$BOOK_PAUSED" = 1 ]; then
  say "DONE: picks $P, gate $G, sheet $S (internal), display sheet sheets/display/${DATE}_D_${T}_picks.xlsx, post $POST"
else
  say "DONE: picks $P, gate $G, sheet $S, post $POST"
fi

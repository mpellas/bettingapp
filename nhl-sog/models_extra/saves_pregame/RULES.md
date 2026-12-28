# NHL total-saves PREGAME paper rules (fixed 2026-12-05 PT, BEFORE any pregame saves pick was scored)

PAPER ONLY. Never a real bet. Off the SOG card. These rules are not changed after seeing results; a change is a new
version with a new date and a fresh record.

Purpose: `models_extra/grade_shadow.py` can only score a goalie AFTER the game, because its features come from the
goalie's own post-game box row, so those sides are written after puck drop (written_before_start False) and a goalie
who did not play never gets a side. This scorer locks each side BEFORE puck drop.

## Model and selection (copied unchanged from the frozen shadow models; nothing is retrained or retuned)
- Models: `saves` = frozen `models_extra/models/saves.txt` (LightGBM, negative-binomial dispersion k from
  `saves.json`). `saves_bc` = the same model + the bias correction grade_shadow uses: the mean of (actual saves -
  model mean) over 2026 goalie-games (starter or >= 30 min) dated STRICTLY BEFORE the game date (needs >= 50 such
  games, else 0). Neither model knows who is starting.
- Features: the same `train_and_backtest.load_saves` code as the leakage-tested backtest and grade_shadow, strictly
  prior games only. For a game not yet played a placeholder goalie-game row and two placeholder team rows are
  appended; the placeholder's own values are never used (every feature is shifted by one game). Needs >= 5 prior games.
- Line and price: the latest captured DraftKings (ESPN provider 100) **D snapshot** (150-210 minutes before the start)
  already on the box, captured before puck drop, with BOTH an over and an under price for the same line (side
  assignment = `grade_extra_nhl.lines_of`, the same parsing the nightly grade uses). No price is invented, no other
  book, no Fliff or Odds API call, no C (close) snapshot.
- Side rule (the frozen `tb.attach_prices_and_pick`, called as is): P(over) from the model mean and k; edge = model
  probability - the side's own captured implied probability (vig included); a side qualifies if edge > 0; if both do,
  the larger edge; otherwise no side.
- Price band: only the -150 end is enforced. A side at -155 or worse is still written (so the record matches
  grade_shadow) but is flagged in_band False and never counts, never goes on a card, never gets reported as a bet.
- Units at the actual locked price, 1u risk: win = +100/-price (or +price/100), loss = -1, push = 0.
- Both models are logged side by side (they are one goalie-line each, usually the same side).

## Starter handling (new here; it never changes which side is chosen, only whether a goalie-line is scored)
The saves models do not know the starter, so a posted line on a backup or a goalie who is not playing would otherwise
be scored. Starter info is the latest snapshot of Daily Faceoff + GameDay Tweets taken through Tester2's logger
(`tester2-review/goalie_log_20261129/goalie_log.py snapshot`, free public pages, written to OUR folder) at scoring
time. If that fetch fails, Tester2's own `goalie_log.csv` is used only if its latest snapshot for the date is <= 6 h old.
For the goalie with the posted line, matching by accent-insensitive last name:
1. CONFIRMED: any source says Confirmed for this goalie and no source says Confirmed for someone else -> scored,
   `starter_status = confirmed`.
2. PROJECTED: no source says Confirmed, no GDT guess is "alternating" or "back to back", and every source that names a
   goalie for the team names this goalie (Daily Faceoff Likely/Unconfirmed, GDT "Guess: starter") -> scored,
   `starter_status = projected`.
3. Otherwise NOT scored, reason logged in `skipped_log.csv`: confirmed_other_goalie, confirmation_conflict,
   gdt_alternating, gdt_back_to_back, sources_name_other_goalie, no_starter_info.
A skipped goalie-game may be scored on a later run the same day if the information improves and puck drop has not
happened. The starter is never guessed silently: every pick carries starter_status, the sources' words
(`starter_sources`) and the snapshot time. A projected starter who turns out not to play grades as a void (no row in
the NHL box), is counted separately, and is never replaced by anyone else.
Records are always reported split by starter_status; the confirmed and projected groups are never merged without
saying so.

## Locking and forward-record rules
- Only games whose puck drop is after the scoring time are scored; a started game is refused (logged, nothing written).
- A scored goalie-game (event + goalie) is final: never rewritten, never re-scored, no `--rescore`.
- `written_before_start` = scored_utc < game start. Only written_before_start True counts.
- Never backfilled, never retroactive. The validation replays (past dates) go to scratch files, never the forward file.
- A game with no D snapshot at scoring time (for example later in the day than the daily pass) is simply not scored.
- Only the in-band, written_before_start, graded forward sides count toward the ~100-side review bar, per model.
  Nothing here goes on the real card before that and a separate user decision.

## Grading
`grade.py` fills results from real NHL stats (api.nhle.com goalie summary rows the nightly grade already refreshes in
`models_extra/data/forward/goalie_all.pkl`), matched on the goalie's NHL id and the ET game date; the game must be
final per the ESPN box already cached by `extra_markets` (or 4 h after the start). Over wins if saves > line, under
wins if saves < line, equal is a push. A goalie with no NHL row in a finished game is VOID_dnp (no units). The ESPN
graded result is carried as a cross-check column; a disagreement is flagged, the NHL stats result stands.

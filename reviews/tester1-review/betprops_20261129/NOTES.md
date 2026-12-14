# BetProps one-night cross-check (Tester1 owns, Tester2 cross-checks). Paper, read-only, no login, no credits.
Source: bet-props.com/Nhl/odds public page + the page's own per-game JSON (/api/nhl_odds/?match_id&token from the page).
Recon 2026-11-29 5:57 PM PT for Nov 30 slate (6 games): free view shows only 10-17 players/game, the rest "locked" (premium).
Shots ("skott") book-lines: fanduel 52, bet365 45, betmgm 17, unibet 3. Pinnacle and DraftKings player shots: none posted yet.
Board lists offshore/exchange books (bethard, betsson, unibet, polymarket, kalshi); those stay out of band/edge math.
Plan: snapshots at ~12:45 PM and ~3:45 PM PT Nov 30 (routine, muted) -> compare BetProps Pinnacle/DK shots vs our DK D capture
and OddsPapi Pinnacle for the same player/line/time. Pinnacle pull is Yinzer's (OddsPapi key).
Nov 30 snapshots done: raw/20261130_1246 (213 shots book-lines; pinnacle 7) and raw/20261130_1550 (260; pinnacle 7). Free view still partial (locked players).
Next: after Yinzer's Dec 1 ~9 AM OddsPapi pull (nhl-sog/oddspapi_test/betprops_xcheck_20261130/), compare BetProps pinnacle rows vs OddsPapi Pinnacle, and BetProps lines vs our DK D captures (picks/20261130_D_*.csv). Offshore books excluded from edge/band math.

## Result (Dec 1, 9:35 AM PT) — compare.py -> compare_rows.csv, dk_vs_pinnacle_1245.csv
- BetProps Pinnacle vs OddsPapi Pinnacle: 12:46 snapshot 7/7 exact. 3:50 snapshot 5/7 exact; Drysdale (Pin moved 3:42 PM to +128/-171) and Rinzel (moved 3:14 PM to -160) still showed old prices on BetProps -> its Pinnacle feed lagged 8-36+ min.
- Coverage: BetProps free view had 75-81 player-lines, only 7 with Pinnacle; no DraftKings NHL shots at all. Only 8 of our 80 DK D-capture player-lines appear on the free view. OddsPapi Pinnacle covers 62 of 80.
- Rest of BetProps books: bet365/betmgm/fanduel (not usable in Oregon) and offshore bethard/betsson/unibet (excluded).
- OddsPapi file labels every game home/away reversed (e.g. "Toronto at Philadelphia" for PHI@TOR, "Nashville at Ottawa" for OTT@NSH per NHL schedule). Player teams are right.
Verdict: BetProps adds nothing usable over OddsPapi + our DK captures.

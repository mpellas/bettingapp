# Dec 31, 2026 8:14 AM PT pass: added to the pipeline record on Jan 1, 2027

The GitHub pipeline started on Dec 31 after the window for the four 11:00 AM PT games (PIT@OTT, CAR@DET, MTL@TBL,
WSH@CBJ) had closed. The previous runner scored them in its 8:14 AM pass. To keep the season record complete:

- `picks/20261231_D_0814.csv`, `picks/20261231_D_0814_GATE.csv` and
  `challenger/shadow/20261231_D_3386583f18_0814.csv` are that runner's original files, copied unchanged from `main`.
- `picks/20261231_D.csv` = the pipeline's own 74 rows plus those 67 rows (no game overlap).
- `graded/20261231.csv` was regraded with `grade.py 20261231`: 141 lines (OK 138, VOID_dnp 2, VOID_noC 1). The 74
  lines graded earlier are unchanged. Closing lines come from the pipeline's own C captures.
- `sheets/20261231_D_0814_picks.xlsx` is **reconstructed**: the original workbook and the raw line captures it was
  built from are not in git. It was rebuilt with `ops/book_display.py build` from the original D and GATE files, then
  its seven vote columns (`sig_champ` ... `sig_move`), `agrees_n`, `disagrees_n` and `agrees_all_n` were replaced with
  the independent vote rebuild from those GATE snapshots (`research/kit/votes.py`, which reproduces 2,325 of 2,325
  logged vote counts). Its counts match the runner's posted card (`picks/20261231_0814_card.csv` on `main`) on all 8
  sides that card lists. Prices, statuses and the extra (`sig_x_*`) columns come from the rebuild and may differ from
  what was posted; only the vote counts feed the 5+ of 7 record.

Effect: 8 more sides at 5+ of 7 on Dec 31 (7-1).

Also added on Jan 1: the same pass's 146 assists/points paper-test lines (`points_test/forward_log.csv`, list
`20261231_0814`), copied unchanged from `main` and appended to the log (no game overlap with the pipeline's own lines).

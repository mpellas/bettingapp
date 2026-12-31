# PRE-REGISTRATION: pick-rule paper test (Over 1.5 at 5+ of 7; model edge of 4+ pts), paper only

Status: binding from the commit that adds this file with `FROZEN.sha1` to `main`. Approved by yinzerduck (Mike) on 2026-12-30 in chat ("Yes", to writing the two pre-registrations into the repo).
Champion: `c3ab760178+blk`, unchanged. This test only grades sides the pipeline already produces. It changes no list, card, gate, sheet, pick or bet.
Price is out of scope: both arms are judged against DK's no-vig probability, whatever price is taken.

## Why
The Dec 29 vote audit rebuilt all 7 test votes for 12,116 sides (Oct 17–Dec 27; counts matched the logged `agrees_n` on 2,325 of 2,325 graded sides). About 85 candidate rules were tried; two survived:
1. **Over 1.5 at 5+ of 7:** +9.2 pts over DK no-vig (+3.7 to +14.6), n 320, z 3.3. It holds in Oct 17–Nov 4, before any list was posted (+13.0, n 77), and since Dec 14 (+11.4, n 71). Found among about 12 slices, so it needs a forward test.
2. **Model edge of 4+ pts** (side the live champion favors, p_model − DK no-vig ≥ 4 pts): edge +2.8 (+0.9 to +4.7), n 2,528; closing-line value +0.24 pts (+0.18 to +0.31), positive in 11 of 11 weeks. Edge rises with model edge; below 4 pts there is none.

Fitted vote models and performance-weighted votes were worse than DK out of sample and are not tested here.

## Arms (constants in `config.json`)
**Arm 1, Over 1.5 at 5+ of 7**
- Rows of `majority/graded_sides.csv` with side OVER, line 1.5, `agrees_n` ≥ 5, result W or L. Each side counts once, on the first list it appeared on (that file's existing dedupe).
- Joined to `graded/<slate>.csv` on (slate, nhl_id, line) for DK no-vig at D (`nv_over`) and the close. Status OK or VOID_noC counts for edge; CLV needs status OK and `line_C == line`.
- Any price. No other filter.

**Arm 2, model edge of 4+ pts**
- Every status-OK line in `graded/<slate>.csv`. Side = OVER if `p_model_over − nv_over ≥ 0.04`, UNDER if `nv_over − p_model_over ≥ 0.04`; other lines don't count.
- `p_model_over` is the live champion probability as logged.

**Metrics**
- Edge = hit (1/0) minus DK no-vig probability of the side at D, in points.
- CLV = DK no-vig at close minus at D, toward the side, in points.
- Intervals: game-clustered bootstrap (resample gameId), 2,000 draws, seed 5.
- Two arms, so each arm's decision uses a one-sided 1.25% bound (Bonferroni; 2.5% one-sided in total).

## Window
- **Start:** the Jan 5, 2027 slate. That's after v5 and v6 reach their end size (v5 1,126 of 1,500 lines and v6 1,020 of 1,500 on the Dec 30 health check; both expected to finish by about Jan 3). If the Jan 4 health check doesn't show both complete, a dated amendment here, committed before Jan 5's first pass, moves the start to the first slate after both are complete.
- **Arm 1 ends** at the first whole slates totaling 350 sides from at least 120 games. INCONCLUSIVE if not reached by the Apr 15, 2027 slate.
- **Arm 2 ends** at the first whole slates totaling 1,000 sides with a close from at least 120 games. INCONCLUSIVE if not reached by the Mar 31, 2027 slate.
- Rows after an arm's window are never used for its decision.

## Decision
- **Arm 1 PASS:** the edge's one-sided 1.25% lower bound is above 0, and mean CLV is at or above 0. Otherwise FAIL.
- **Arm 1 futility:** one look only, on the first 150 sides. If the edge's 95% upper bound is below 0, the arm stops as FAIL.
- **Arm 2 PASS:** CLV's one-sided 1.25% lower bound is above 0. Otherwise FAIL. Edge is report only.
- **Report only:** hit rate vs no-vig; arm 1 by market probability (under 55%, 55–60%, over 60%); arm 2 by model-edge band.
- **Power (planning, from the backtest's spread):** arm 1 about 0.8 if the true edge is +8 pts, about 0.4 if +5. Arm 2 about 0.95 if CLV stays near +0.2 pts.

## What follows
- A PASS earns a review and the owner's sign-off. Either arm could then become a display rule (for example "Over 1.5 at 5+" or "model edge 4+" tags on the card). Nothing about price or sizing follows from this test.
- A PASS doesn't change the champion, the 7 tests or the 5+ list.
- **No changes mid-window.** A bug gets a dated amendment here, with earlier rows reported separately.
- If the champion changes mid-window (an R1 promotion), both arms continue and report rows before and after the change separately. The decision uses all window rows.

## Backtest check (Dec 30, report only, not evidence)
`python3 pick_rule_test/grade_pick_rule.py --since 20261105 --until 20261227 --all` reproduces the audit:
- Arm 1: 243 sides, hit 63.4% vs no-vig 55.4%, edge +8.0 (+1.8 to +14.0).
- Arm 2 (from Oct 17): edge +2.8, CLV +0.24.

## Pinned
- `FROZEN.sha1`: `grade_pick_rule.py`, `config.json`. The grader refuses to run if either changes.
- `WATCH.sha1`: `majority/grade_majority.py`, `evidence.py`, `models/CURRENT`. A change is reported in the summary, not fatal.
- If the box's copies of watched files differ from these hashes at its first pull, re-record `WATCH.sha1` before Jan 5 with a dated line here.
- This file is fixed by the commit that adds it; edits are dated amendments only.

## Running it
`python3 pick_rule_test/grade_pick_rule.py` after the nightly grade. It writes `pick_rule_test/forward_summary.md`. Interim looks are report only.

- 2026-12-30: Live majority/grade_majority.py differed from the recorded WATCH.sha1 hash (41d27c40 -> e842e982; the live copy includes handling for paused lists). The hash was re-recorded in WATCH.sha1 before the Jan 5, 2027 start. evidence.py and models/CURRENT matched and were left as recorded.

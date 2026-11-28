# NFL point-spread model — scope only (not built)

Dated: Tue Nov 24, 2026, evening PT (America/Los_Angeles). Paper only. Nothing in this note is a pick, a schedule, or a code change.

This would be a **sidecar**, in the same spirit as the NHL points/saves shadow models: a frozen model picks **one side per game** at a real captured price, then the pick is graded cover / loss / push and units. It stays off the real card until about 100 forward graded sides. It does not touch `track.py`, `predict.py`, `prereg_2026_wk5-18_PUBLISHED_20261005.yaml`, or the SOG logic. No `--rescore`, no Odds API, no invented or backfilled prices, no retroactive card picks.

`sidecars/extra_markets/graded/nfl_spread.csv` is still **raw two-sided ATS data**, not a model result. Do not read its 100-100-2 style record or unit total as performance.

---

## 1. What we capture today (live and going forward)

**Source.** The existing ESPN snapshot loop (`scripts/snapshot_loop.sh`, supervised) already saves a DraftKings-via-ESPN **game odds** file next to every propBets page: `{event}_odds_{timestamp}Z.json`, provider id 100, name DraftKings. This has been in the pinned loop since captures began on 2026-10-04. No new feed and no loop change are needed. Player props in the same feed still have **no prices**; game lines do.

Each odds file includes current (and ESPN "open") **spread, moneyline, and total**, with American prices on both sides. Example fields: `details` (`KC -15.5`), `spread`, `awayTeamOdds.current.pointSpread` / `spread.american`, and the home-side equivalents.

**Inventory, through the Nov 24 afternoon PT loop.** About 37,500 odds files across 43 snapshot days (2026-10-04 through 2026-11-24), 117 events. The loop was healthy as of 4:12 PM PT Nov 24, with the next kickoff about 25 hours out (week 12, GB at LA). All 16 week-12 games already have odds files on disk.

**Windows (same as `snaplines.py` / `grade_extra_nfl.py`).**

- **D** = last capture at or before reported kickoff minus 3 hours, with a spread. This is the decision-time line.
- **C (close)** = last capture in the final 30 minutes before actual kickoff. No fallback if that window is empty. Used only for CLV, not as the bet price.

The existing `ops/close_window_capture.sh` routine is what keeps the box awake for that 30-minute C window. The background loop alone is not enough, because the box can suspend when no session is active.

**Prices exist, and they are real DK prices.** `nfl_spread.csv` already grades both sides of 101 games (202 sides) from weeks 4–11, every row with a `line_D` and `price_D`. 64 of those 101 games also have a close line and price. Prices are ordinary spread juice, mostly −125 to +105; no captured D or close price was worse than −125.

**Close gaps (37 games, 74 sides) are known capture misses, not missing prices on the feed.** Week 4 is only the two late games after snapshots started (DET at CAR, ATL at NO). Almost all of weeks 9–11 Sunday slates have D but no C (the Nov 9 outage, paused Sunday passes, and the Nov 22 usage stop). A few TNF/MNF games also missed C. When D exists, ATS can still be graded at the D price. Missing C only blanks CLV.

**D can be stale when midweek captures stop.** By definition every D is at least 3 hours before kickoff. The median is 3.2 hours (right at the window). But 26 games, mostly weeks 9–10 Sundays, have a D taken 48–75 hours early — the last file before the outage. Going forward, a live pick should skip a game rather than use a two-day-old D.

**Not useful for this market today.**

- Sunday price-shop workbooks under `props-finder/analysis/` (weeks 6–8) are **player props only** (PrizePicks / DK / Fliff yards and similar). No game spread sheet.
- Fliff is not being pulled for NFL spreads. The 10-credit daily cap is already spoken for by NHL shots.
- `sidecars/oddsapi/` is the Odds API yards-prop helper. It must not be used.

---

## 2. Free historical data

**Primary source: nflverse / Lee Sharpe schedules** (`spread_line`, `home_spread_odds`, `away_spread_odds`, plus moneyline and total). Free. Documented as the **closing** spread, source Pro-Football-Reference. Sign convention is the opposite of a sportsbook card: **`spread_line` is positive when the home team is favored**, and it lines up with `result` (`home_score - away_score`). Home covers when `result - spread_line > 0`; push when equal. To compare with our captured DK lines, the home betting spread is `-spread_line`.

**Coverage in the Nov 24 9:10 AM PT raw cache** (`data/cache/raw/schedules.parquet`; this is the file the MNF refresh actually updated):

| Span | REG games | Closing line | Closing spread odds | Results |
|---|---|---|---|---|
| 1999–2005 | 1,768 | all | none | all |
| 2006–2009 | 1,024 | all | 891 (gaps, worst in 2006 and 2008) | all |
| 2010–2025 | 4,175 | all | 4,174 | all |
| 2026 weeks 1–11 | 163 | all 163 | all 163 | all 163 |
| 2026 weeks 12–18 | 109 | week 12 only (16 current lines) | same | none yet |

The one 2010–2025 regular-season game missing spread odds is `2017_04_CHI_GB` (line 7.5, no juice). Including playoffs, 2010–2025 has 4,362 complete priced closes. Historical juices in 2010–2025 never reached −150 (home odds ranged from −140 to +126), so the −150 price-band end almost never binds on a standard spread.

**Do not invent −110 for 1999–2005 (or other oddless rows) when scoring units.** Those seasons can still be used to fit a margin / power-rating model, because the closing *line* is real. Unit backtests should use only rows that already have odds, ideally 2010–2025.

**Check against our captured DK closes (64 games with a real C).** After converting sign, **the nflverse close *line* matched our DK close on 64/64 games.** On the 15 games where our line moved from D to C, nflverse followed C in every case, never D. **Prices matched on 59/64**; the other five were the same line with a few cents of different juice (for example DEN at LAC week 5, our close LAC +3.5 −118 vs nflverse −112). So nflverse is a high-quality closing book for training, but official live grades should always use our captured DK price, not the nflverse juice.

**When we have no C, do not backfill a DK close from nflverse.** On the 37 games with D only, nflverse differed from our D line on 15 games — expected, because the close moved after our last D file. nflverse may still be used later as research-only CLV, clearly labeled as a PFR close, not a captured DK close.

**Caveat on our processed cache.** `data/cache/schedules.parquet` (mtime Nov 21, 6:00 PM PT) is stale: 2026 lines and results stop at week 4, and those week-4 lines still looked like our D, not the close. Training and any 2026 join should use a fresh nflverse load or `data/cache/raw/schedules.parquet`.

**Other free inputs already on the box, or loadable the same way:** nflverse player week stats and snap counts (2015–2026), schedules rest / roof / surface / temp / wind, and the evidence-cache injury files. Play-by-play EPA is free from nflverse but is not in the current cache; it is optional for a later revision, not required for a first margin model.

**Week 12 nflverse lines are already posted.** Treat them as current PFR lines that will become closes after the games. They are not a substitute for our timestamped DK D snapshot at decision time.

---

## 3. Proposed model, backtest, and grading rules

**Approach (v1).** A simple, leak-free **team power-rating / expected-margin** model, trained only on games already final at forecast time:

- Predict expected home margin from prior-game team strength (rolling or week-by-week ratings), home-field, rest, and maybe travel / roof. Start with schedules and results; add offensive and defensive efficiency from nflverse weekly stats if it helps the backtest.
- Compare that expected margin to the market line (nflverse close in backtests; captured DK D line live), same sign convention.
- Turn the margin edge into a cover probability with a historically estimated residual distribution (NFL margin noise is typically around 13–14 points). Implied probability comes from the **real American price** on that side, no-vig against the other side when both prices exist.
- Pick **at most one side per game**, and only when the model probability beats the no-vig implied probability by the edge floor. If neither side clears, no bet.

Avoid a heavy in-sample fitter that just chases closing lines. The question is whether a pregame rating has a durable ATS edge after juice.

**Walk-forward / out-of-sample plan.**

1. Fit ratings week by week (or season by season) using only prior results. No same-week or post-kickoff information.
2. Train and tune on 2010–2022 (or a rolling origin). Validate 2023–2025 fully out of sample, reporting cover rate, units, and ROI **at nflverse closing prices**, including pushes as units 0. Also show a seasonal walk-forward (train through N−1, test N) across 2010–2025.
3. After a freeze, run a **labeled research backtest** on 2026 weeks 4–11 at our captured **D** line and price (101 games, real DK juice). This is out-of-sample if the model never saw 2026, but it is **not** an official paper pick and does not go on the card. No retroactive FINAL CALL.
4. Official paper starts on a published freeze date, at the next slate (earliest: week 12, GB at LA, Wed Nov 25). Only those forward sides count toward the ~100-side bar, same rule as the NHL extra models.

**Decision and grading rules (proposed, to lock at freeze).**

- **Decision snapshot = D** (last capture ≤ kickoff − 3 hours). That is the line and the DK price the pick is graded at.
- **Skip** if there is no D, or if that D is stale (proposal: no file in a tighter pre-window such as [kickoff − 12 hours, kickoff − 3 hours]). Do not reach back to a midweek file and do not invent a line.
- **Edge floor:** start from the NHL SOG rule of 5 probability points (`p_model − no-vig ≥ 0.05`) on the picked side. With typical margin variance that is roughly 1.5–2 points of spread edge. Tune only on the historical walk-forward, then freeze. Do not loosen it after looking at 2026.
- **Price band:** enforce only the −150 end. A side priced −155 or worse is out of band. Plus prices are fine. (Standard spreads rarely hit this.)
- **One side per game.** Never grade both sides as model picks.
- **ATS at the captured D price.** Cover if `team_score − opponent_score + team_spread > 0`; loss if `< 0`; **push if equal** (integer lines are common: 2,202 of 4,175 regular-season games in 2010–2025). Push units = 0. Win units = American profit on 1 unit; loss = −1. Same `ats` / `units` helpers already in `grade_extra_nfl.py`.
- **Close / CLV** is informational only, and only when a real C snapshot exists. Never backfill C from nflverse or from D.
- **In-band** means the side cleared the edge floor and the −150 band at D. The ~100-side bar counts **forward, in-band, decided** sides only (covers + losses; pushes can be reported but should not pad the bar).
- Paper only. Off the real card until the bar is met and reviewed.

---

## 4. What would be new, and rough usage cost

**No new capture, and no Fliff or Odds API spend.** DK spread lines and prices are already in the snapshot loop. Week 12 is already being captured. C still depends on the existing close-window routine that keeps the box awake; that work is already needed for props and for spread CLV, not a new market cost.

**New sidecar work (build later, not now), analogous to `nhl-sog/models_extra/`:**

| Piece | What it does | Usage |
|---|---|---|
| One-time `train_and_backtest` | Walk-forward, 2023–2025 OOS, optional labeled 2026 week 4–11 D-price research backtest; write a frozen artifact | One working session. No recurring agent cost. |
| `grade_shadow`-style forward grader | On each week’s `track_week.sh` run (already hooked for two-sided spread grading), pick the frozen model’s D side, append-only to a forward picks file, fill PENDING when the game is final | A few extra seconds on the weekly track hook that already runs. No new routine required for grading. |
| Optional light paper card | Short TNF / Sunday / MNF note of paper spread sides (or NO BETS), room only, not a FINAL CALL, until the 100-side bar | One short pass per slate if we want visibility. Cheapest path is to skip this and only post a weekly graded update with the track results. |

**100-side timing.** Weeks 12–18 are 109 remaining regular-season games. If the model almost always picks a side, the bar can be reached this season. A real 5-point probability floor will likely select far fewer games (often something like 20–40%), in which case the official count would slip into 2027. That is acceptable; do not loosen the floor to chase the bar.

**Do not add** a second snapshot loop, a Fliff spread shop, or Odds API game-line pulls.

---

## 5. Blockers and recommendation

**No hard blocker.** The live DK prices, the D/C windows, the ATS grader, and a long free closing-price history are already in place. This can be a paper sidecar without editing the frozen yards track.

**Soft issues to respect.**

- Official paper cannot include retroactive week 4–11 picks, even though those D prices are a clean research OOS set once the model is frozen on pre-2026 data.
- A strict edge floor may leave us short of 100 forward sides this season.
- D staleness after capture outages: skip, don’t improvise.
- Missing C is normal after a suspended box or a paused Sunday pass; grade at D anyway, leave CLV blank.
- Use fresh / raw nflverse schedules, not the stale processed `data/cache/schedules.parquet`.
- nflverse close *juice* is not always identical to DK; use it only in historical backtests.
- Fliff credits should stay on NHL shots until (if ever) a later shop-at test is approved.
- The two-sided `nfl_spread.csv` record must not be treated as this model’s record.

**Recommendation.** Yes — build this next as a frozen paper sidecar, not as part of the yards track. Train a walk-forward margin / power-rating model on nflverse closes (units on 2010–2025 only), freeze it, then start official one-sided paper picks at captured DK D prices from a published date (week 12 at the earliest). Hook grading into the existing `track_week.sh` extra-markets step. Keep it off the real card, and off FINAL CALL, until about 100 forward in-band graded sides. No new capture, no Fliff, no Odds API, no price invention.

Wait for approval before any of that is built or scheduled.

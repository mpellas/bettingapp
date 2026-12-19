# Amendment 2026-12-18: opponent shot blocking added to the live champion

Approved by yinzerduck, 2026-12-18 8:22 PM PT ("Put it into the live model"). This takes effect with Saturday Dec 19's first window pass.

## What changed
- **The LightGBM model `c3ab760178` is unchanged.** Its file, features and k are the same.
- **`predict.py` scales its mean:** `mu = mu_raw × exp(−0.0255 × z)`, where `z = (opponent blocks per game over its last 20 games before the slate − 13.934) / 1.509`.
  - Code: `blocks_adj.py`. Constants: `models/blocks_adj.json`. Data: `data/team_blocks_2026.csv`, refreshed each morning by `fetch_blocks.py`.
  - Missing data, or fewer than 5 games, means no change.
- **New columns in each pass file:** `mu_raw` (the LightGBM mean) and `opp_blk_r20`.
  - `mu`, `p_model_over`, the sheet, the gates and the 7 tests all use the adjusted mean.
  - Analyses that need the raw model should use `mu_raw` (fall back to `mu` before Dec 19).
- **Size:** the scaling ranges from about 0.94 to 1.07, and on the Dec 18 slate from 0.973 to 1.023. Replaying Dec 18 with it, the largest change in P(over) was 1.8 points and no pick changed, because picks still use 95% book / 5% model.
- **Evidence:** fit on the 5,201 logged player-games from Oct 17 to Dec 17, d = −0.0255 (game-clustered 95% range −0.0451 to −0.0038).
  - In-sample line log loss went from 0.68557 to 0.68491.
  - About 10 inputs were tested, so this could be chance.
- **Lock:** `blocks_adj.py` and `models/blocks_adj.json` are added to `verify_freeze.py` and re-locked (FREEZE_LOCK_HISTORY.jsonl).

## How it's checked
- **Challenger v6:** the forward test "v6 vs v5_B" checks blocking on fresh games. Challengers v5 and v6 now read `mu_raw`, so their preregistered "champion" is still the raw LightGBM (see their PREREG amendments).
- **`grade_report.py`:** its champion line (`p_model_over`) now tracks the live model including blocking. Treat Dec 19 as a break when comparing before and after.
- **If it doesn't hold up:** if v6's window ends with v6 not beating v5_B, set `d` to 0 in `models/blocks_adj.json` (dated note plus re-lock) or revert this commit.

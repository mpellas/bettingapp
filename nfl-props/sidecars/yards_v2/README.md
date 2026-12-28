# NFL Yards v2 Calibration / `rec_yds` Sidecar Challenger (Paper Only)

Built 2026-11-26 by Tester2. Zero frozen `nfl-props` files touched (15/15 prereg `sha1sum` hashes verified unchanged).

## Problem Targeted
- Frozen `2026_wk5-18` raw `p_over_D` suffers severe upper-tail overconfidence (`LL 0.70921`, `Brier 0.25732` on 2026 wk5–11 `n=761`; `65–70%` bin hits `45.5%` vs `67.1%` predicted; `shadow_modelled_ledger.csv` `n=124` hits `46.8%`, `-15.72u`).
- Existing frozen `hier_stacker` (`p_over`) fixes proper scoring (`LL 0.69207`, `Brier 0.24946`), but shrinks `c_m` to `~0.03–0.05` so probabilities cap near `52–54%` (producing 0 PASS in `props-finder` v2).

## Model Form (Strict Walk-Forward, `(season, week) < t`)
Market-anchored tanh tail-damped logit shrinkage with pre-specified cap `tau = logit(0.65) = 0.61904`:
```
logit(p) = logit(p_mkt) + c_m * tau * tanh((logit(p_model) - logit(p_mkt)) / tau),  c_m >= 0
```
- `C4_rec_only`: applies `c_rec_yds >= 0` (`0.2769` entering 2026 wk11) on `rec_yds` only; `pass_yds` and `rush_yds` stay at market. Zero intercept (`a_m = 0`) so it cannot cheat by betting season under base rates.
- `C2_tail_damp_pos`: same across all 3 markets with `c_m >= 0` (`pass_yds = 0.0000`, `rec_yds = 0.2769`, `rush_yds = 0.0877`).
- `C3_tail_damp_a`: adds mildly regularized intercept (`sigma_a = 0.08`) to separate pure signal from 2026's 54.6% under base-rate drift.

## Reproduction
```bash
/workspace/nfl-props/.venv/bin/python /workspace/nfl-props/sidecars/yards_v2/eval_yards_v2.py
/workspace/nfl-props/.venv/bin/python /workspace/nfl-props/sidecars/yards_v2/eval_shadow_and_freeze.py
```
Strict zero-leakage test (perturbing `week >= t` outcomes and `week > t` features) passes with `0.000000000000` max abs diff across all candidates.

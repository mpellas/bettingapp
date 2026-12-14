# nflreadpy paper review (Tester2, Sun Nov 29 2026, PT)
BACKTEST ONLY, not forward results. Paper only. Nothing in /workspace/nfl-props was edited; frozen sidecar code is imported read-only.

- `.venv/` separate venv: nflreadpy 0.1.5 + pandas/pyarrow (nfl-props venv untouched)
- `pull.py` nflreadpy pulls (Nov 29 5:07 PM PT) -> `data/` (schedules 2025-26, injuries 2021-26, weekly rosters + depth charts 2026)
- `backtest_inj_qb.py` Part A wrapper (run with /workspace/nfl-props/.venv/bin/python); reproduces the frozen baseline picks exactly (wk9-11 research CSV, wk12 forward ledger)
- `partA_picks_wk9_12.csv` every game x model decision; `partA_results.csv` W-L/units table; `partA_coefs.csv` walk-forward coefficients
- `partB_capture_failures.csv` per-game cause of each "no pregame prediction file" failure

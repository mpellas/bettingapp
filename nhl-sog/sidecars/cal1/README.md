# sidecars/cal1 (`c3ab760178+cal1`)

Paper-only recalibration sidecar on top of the frozen NHL SOG champion (`c3ab760178`).
Applies a 4-parameter log-linear mean correction + volume-scaled Negative Binomial dispersion.
**Never touches live picks, official cards, gates, or frozen files.**

- `fit_cal1.py`: Refits `params.json` and runs strictly time-ordered walk-forward validation (`BACKTEST.md`).
- `log_cal1.py`: Forward paper logger wired as a non-fatal step in `window_pass.sh`; appends `c3ab760178+cal1` probabilities to `forward_picks.csv`.
- `params.json`: Current fitted parameters.
- `BACKTEST.md`: Out-of-sample walk-forward log-loss, Brier score, and calibration tables.

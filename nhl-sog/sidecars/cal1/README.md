# sidecars/cal1 (`c3ab760178+cal1`): RETIRED Dec 30, 2026

**Retired; replaced by the pre-registered `sidecars/cal2` (see `sidecars/cal2/PREREG.md` and IDEAS.md row 24).** cal1 was never pre-registered or pinned, so its forward log (`forward_picks.csv`) is not evidence for anything. The Dec 29 review found its walk-forward leak-free but its fit contaminated: it mixed raw and blocking-adjusted means, included the Oct 11–16 slates and rebuilt rows, and `fit_cal1.py` rewrites `params.json` on every run. The files stay for the record. The non-fatal `log_cal1.py` step in `window_pass.sh` can be removed on the box; until then it does no harm, and its output is ignored.

Original description: paper-only recalibration sidecar on top of the frozen NHL SOG champion (`c3ab760178`). It applied a 4-parameter log-linear mean correction plus a volume-scaled negative binomial dispersion and never touched live picks, official cards, gates or frozen files.

- `fit_cal1.py`: refits `params.json` and runs a time-ordered walk-forward validation (`BACKTEST.md`).
- `log_cal1.py`: forward paper logger (non-fatal step in `window_pass.sh`); appends probabilities to `forward_picks.csv`.
- `params.json`: last fitted parameters.
- `BACKTEST.md`: walk-forward log loss, Brier score and calibration tables.

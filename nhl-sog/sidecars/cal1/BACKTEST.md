# c3ab760178+cal1 — Paper-Only Recalibration Backtest

Generated 2026-12-26T00:39:24+00:00. **Paper-only sidecar**: never alters live picks, official card, or gates.

## Specification
- Mean correction: `mu_cal = exp(a0 + a1 * log(mu))`
- Volume-scaled NB dispersion: `k_cal = exp(b0 + b1 * log(mu_cal))`
- Regularized MLE (L2 = `1e-3` toward frozen champion `a0=0, a1=1, b0=log(k_base), b1=0`).
- Full-sample fitted params (5718 rows, 20261011..20261222): `a0=+0.0826`, `a1=0.9017`, `b0=2.8679` (base `log(k)=3.0849`), `b1=-0.1673`.

## Strictly Out-of-Sample Walk-Forward Results (Zero Leakage)
- Evaluation window: **20261102..20261222** (4169 graded lines across 39 slates; each slate fit strictly on `slate < test_slate` with >=1,500 prior rows).

| Model | OOS Log-Loss | OOS Brier | Forward-Only Log-Loss |
|---|---:|---:|---:|
| Champion (`c3ab760178`) | 0.68584 | 0.24632 | 0.68585 |
| **Recalibrated (`c3ab760178+cal1`)** | **0.68543** (-0.00041) | **0.24611** (-0.00020) | **0.68529** (-0.00055) |
| DK No-Vig | 0.68367 | 0.24529 | 0.68415 |

## Calibration by Shot Line (OOS Walk-Forward)
| Line | n | Champion P(Over) | cal1 P(Over) | DK No-Vig | Actual Over | Champ Err | cal1 Err |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.5 | 2639 | 50.77% | 51.00% | 51.52% | 51.80% | -1.03pp | -0.80pp |
| 2.5 | 1293 | 43.80% | 42.87% | 45.50% | 45.09% | -1.29pp | -2.22pp |
| 3.5 | 224 | 43.25% | 40.93% | 46.02% | 40.18% | +3.07pp | +0.75pp |

## Calibration by Predicted-Mean Bucket (OOS Walk-Forward)
| Predicted `mu` Bucket | n | Champion P(Over) | cal1 P(Over) | DK No-Vig | Actual Over | Champ Err | cal1 Err |
|---|---:|---:|---:|---:|---:|---:|---:|
| <1.7 | 1172 | 43.12% | 43.96% | 46.92% | 46.76% | -3.64pp | -2.80pp |
| 1.7-2.1 | 1339 | 52.10% | 52.09% | 52.67% | 51.68% | +0.42pp | +0.41pp |
| 2.1-2.6 | 1029 | 48.05% | 47.31% | 47.86% | 48.69% | -0.64pp | -1.38pp |
| >=2.6 | 629 | 49.69% | 47.63% | 49.39% | 48.49% | +1.20pp | -0.86pp |

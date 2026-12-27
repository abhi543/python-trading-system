# Phase 14 Calibration & Interval Coverage Results

Method: Temperature scaling fitted **strictly on the held-out validation split**, evaluated on the purged test split. Prediction intervals use validation-split empirical residual quantiles (10th / 90th percentile, target **80%** coverage).

## Selected Models — Calibration Metrics

| Horizon | Selected Model | Calibrated? | Temperature | Brier Score | ECE | 80% PI Coverage | Avg Interval Width |
|---|---|---|---:|---:|---:|---:|---:|
| `30M` | `baseline_historical_mean` | No (prior) | 1.0 | 0.64811 | 0.03276 | 82.51% | 0.754% |
| `1H` | `baseline_historical_mean` | No (prior) | 1.0 | 0.64218 | 0.00468 | 83.83% | 1.057% |
| `2H` | `hist_gbdt` | Yes | 5.0 (cap) | 0.63510 | 0.03265 | 83.68% | 1.650% |
| `3H` | `hist_gbdt` | Yes | 5.0 (cap) | 0.64628 | 0.00788 | 76.21% | 1.663% |

**Interpretation:** ML candidates consistently hit the temperature cap (`T = 5.0`), confirming they are overconfident when trained on only 5 days of data. Temperature scaling pulls probabilities back toward honest uncertainty. Confidence is explicitly labeled as NOT a guaranteed probability of profit.

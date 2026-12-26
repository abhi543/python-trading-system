# Model Comparison — Phase 4 (`nifty50_v1`)

> **Honest Verdict:** On the current **5-trading-day** `nifty50_v1` dataset (`2026-12-18` → `2026-12-24`), **complex ML models do NOT reliably beat simple baselines out-of-sample.** None of these models are promoted to `PRODUCTION`; all remain `VALIDATION`.

## Direction Models (Calibrated Probabilities)

### Horizon `1h` (`train=7,550`, `val=2,250`, `test=2,250`, `features=258`)
| Model | Val Log-Loss | Val Acc | Test Log-Loss | Test Acc | Brier | ECE | Signals (≥55%) | Net Exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline_majority` | 3.8026 | 0.313 | 3.5619 | 0.357 | 1.271 | 0.635 | 0 | +0.000% |
| `baseline_class_freq` ⭐ *(val winner)* | **1.1023** | 0.313 | 1.0935 | 0.357 | 0.663 | 0.015 | 0 | +0.000% |
| `logistic_regression` | 1.1409 | 0.251 | **1.0898** | 0.397 | 0.661 | 0.028 | 1 | +0.066% |
| `lightgbm_direction` | 1.1396 | 0.245 | 1.1141 | 0.315 | 0.677 | 0.068 | 0 | +0.000% |
| `random_forest` | 1.1127 | 0.258 | 1.0908 | **0.420** | 0.661 | 0.074 | 0 | +0.000% |

### Horizon `2h` (`train=6,050`, `val=1,800`, `test=1,800`, `features=248`)
| Model | Val Log-Loss | Val Acc | Test Log-Loss | Test Acc | Brier | ECE | Signals (≥55%) | Net Exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline_majority` | 3.8517 | 0.304 | 2.5346 | 0.543 | 0.904 | 0.449 | 1,800 | +0.056% |
| `baseline_class_freq` | 1.1049 | 0.304 | **1.0849** | 0.543 | 0.658 | 0.196 | 0 | +0.000% |
| `logistic_regression` ⭐ *(val winner)* | **1.1029** | 0.349 | 1.1224 | 0.263 | 0.683 | 0.128 | 0 | +0.000% |
| `lightgbm_direction` | 1.1405 | 0.248 | 1.1420 | 0.264 | 0.695 | 0.131 | 0 | +0.000% |
| `random_forest` | 1.1043 | 0.332 | 1.0918 | 0.404 | 0.662 | 0.052 | 0 | +0.000% |

### Horizon `3h` (`train=3,000`, `val=1,200`, `test=1,300`, `features=223`)
| Model | Val Log-Loss | Val Acc | Test Log-Loss | Test Acc | Brier | ECE | Signals (≥55%) | Net Exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline_majority` | 4.1526 | 0.250 | 4.2248 | 0.237 | 1.508 | 0.755 | 0 | +0.000% |
| `baseline_class_freq` | 1.1022 | 0.250 | **1.1005** | 0.237 | 0.668 | 0.104 | 0 | +0.000% |
| `logistic_regression` | 1.1187 | 0.372 | 1.3498 | 0.201 | 0.819 | 0.276 | 237 | -0.510% |
| `lightgbm_direction` ⭐ *(val winner)* | **1.0950** | 0.399 | 1.2404 | 0.213 | 0.755 | 0.216 | 19 | -0.415% |
| `random_forest` | 1.0973 | 0.385 | 1.1035 | **0.351** | 0.670 | 0.001 | 0 | +0.000% |

## Quantile / Return Models (`Q10`, `Q50`, `Q90`)

| Horizon | Model | Val MAE | Test MAE | Q10–Q90 Coverage (target ≈0.80) | Dir Acc | Avg Width |
|---|---|---:|---:|---:|---:|---:|
| `1h` | `baseline_zero_return` ⭐ | **0.00321** | **0.00302** | **0.787** | 0.415 | 0.00910 |
| `1h` | `ridge_regression` | 0.00391 | 0.00303 | 0.731 | **0.573** | 0.00785 |
| `1h` | `lightgbm_quantile` | 0.00398 | 0.00335 | 0.661 | 0.496 | 0.00709 |
| `2h` | `baseline_zero_return` ⭐ | **0.00422** | **0.00376** | **0.842** | 0.316 | 0.01224 |
| `2h` | `ridge_regression` | 0.00477 | 0.00423 | 0.686 | **0.472** | 0.01022 |
| `2h` | `lightgbm_quantile` | 0.00540 | 0.00439 | 0.600 | 0.441 | 0.00900 |
| `3h` | `baseline_zero_return` ⭐ | **0.00546** | **0.00477** | **0.735** | 0.298 | 0.01346 |
| `3h` | `ridge_regression` | 0.00631 | 0.00939 | 0.305 | 0.304 | 0.01099 |
| `3h` | `lightgbm_quantile` | 0.00555 | 0.00621 | 0.490 | **0.371** | 0.00812 |

## Key Takeaway
The `NoTradeEngine` and strict chronological purging **worked exactly as intended**: when ML models overfit the tiny 5-day window (e.g., `3h` `logistic_regression` losing `-0.510%` net per signal on test, `lightgbm_direction` losing `-0.415%`), the system refused to auto-promote them and clearly flagged that **more historical days** are required.

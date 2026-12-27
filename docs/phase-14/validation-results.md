# Phase 14 Out-of-Sample Validation Results

Dataset: `nifty50_v1` — **5 IST trading days**, **50 NSE stocks**, **273 features**, runtime **90.51s**.
Split method: strictly chronological, synchronized across all 50 stocks, with purge gap `== horizon_bars`.

## Selected Model per Horizon (Lowest Calibrated Log-Loss)

| Horizon | Valid Rows | Train / Val / Test | Purge | Selected Model | Log-Loss | Baseline Log-Loss | Beats Baseline? | 80% PI Coverage |
|---|---:|---|---:|---|---:|---:|---|---:|
| `30M` | 17,250 | 8,600 / 2,550 / 2,550 | 6 | `baseline_historical_mean` | 1.07170 | 1.07170 | No | 82.51% |
| `1H` | 15,750 | 7,850 / 2,350 / 2,350 | 12 | `baseline_historical_mean` | 1.06259 | 1.06259 | No | 83.83% |
| `2H` | 12,750 | 6,350 / 1,900 / 1,900 | 24 | `hist_gbdt` | 1.04818 | 1.06027 | Yes | 83.68% |
| `3H` | 9,750 | 3,350 / 1,350 / 1,450 | 36 | `hist_gbdt` | 1.06649 | 1.17850 | Yes | 76.21% |

## Key Observations
- On `30M` and `1H`, no ML candidate beat `baseline_historical_mean` out-of-sample on log-loss, so the engine honestly selected the baseline.
- On `2H` and `3H`, `hist_gbdt` improved log-loss and Brier score over baselines; on `3H`, it also beat `no_change` on MAE (`0.004743` vs `0.004883`).
- `random_forest` regressor severely under-covered the 80% interval on `2H` (`29.26%`) and `3H` (`37.52%`) — clear overfitting on 5 days.
- **Production verdict:** `production_ready = False` for all 4 horizons until **30+ trading days** of out-of-sample history are collected.

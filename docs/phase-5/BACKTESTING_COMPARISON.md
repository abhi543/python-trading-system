# Backtesting Comparison — Phase 4 vs Phase 5 (`nifty50_v1`)

> **Honest Verdict:** On the **5-trading-day** `nifty50_v1` dataset, the **Phase 5 validation-weighted ensemble reduced out-of-sample error (log-loss) across all three horizons** and cut `3h` losing signals from **19 (`-0.415%` net)** to **0**. However, overall predictive edge is still near chance because only 5 trading days exist — so Phase 5 stays in **`VALIDATION` / `PRACTICE_ONLY`** mode and is **NOT auto-promoted**.

**Environment:** Regime = `TRANSITION` (`conf=0.45`), Round-Trip NSE Intraday Cost = `0.1467%`, Health = `INSUFFICIENT_DATA`, Selection = `GLOBAL_FALLBACK`.

## Horizon `1h` (`bullish=0, bearish=0, no_trade=50`)
| Strategy | Test Acc | Log-Loss ↓ | Brier ↓ | ECE ↓ | Q10–Q90 Cov | MAE | Signals | Net Exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phase 4 Best Single (`baseline_class_freq`) | 0.357 | 1.0935 | 0.663 | **0.015** | **0.787** | 0.00302 | 0 | +0.000% |
| Phase 5 Simple Average Ensemble | 0.374 | 1.0936 | 0.663 | 0.019 | 0.784 | **0.00301** | 0 | +0.000% |
| Phase 5 Validation-Weighted Ensemble ⭐ | **0.375** | **1.0934** | 0.663 | 0.020 | 0.784 | **0.00301** | 0 | +0.000% |

## Horizon `2h` (`bullish=0, bearish=0, no_trade=50`)
| Strategy | Test Acc | Log-Loss ↓ | Brier ↓ | ECE ↓ | Q10–Q90 Cov | MAE | Signals | Net Exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phase 4 Best Single (`logistic_regression`) | 0.263 | 1.1224 | 0.683 | 0.128 | **0.842** | **0.00376** | 0 | +0.000% |
| Phase 5 Simple Average Ensemble | 0.301 | 1.1057 | 0.671 | 0.058 | 0.789 | 0.00400 | 0 | +0.000% |
| Phase 5 Validation-Weighted Ensemble ⭐ | **0.304** | **1.1049** | **0.671** | **0.055** | 0.789 | 0.00400 | 0 | +0.000% |

## Horizon `3h` (`bullish=0, bearish=0, no_trade=50`)
| Strategy | Test Acc | Log-Loss ↓ | Brier ↓ | ECE ↓ | Q10–Q90 Cov | MAE | Signals | Net Exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phase 4 Best Single (`lightgbm_direction`) | **0.213** | 1.2404 | 0.755 | 0.216 | **0.735** | **0.00477** | 19 | **-0.415%** |
| Phase 5 Simple Average Ensemble | 0.191 | 1.1775 | 0.718 | 0.198 | 0.620 | 0.00647 | 0 | +0.000% |
| Phase 5 Validation-Weighted Ensemble ⭐ | 0.194 | **1.1757** | **0.717** | **0.193** | 0.620 | 0.00647 | 0 | +0.000% |

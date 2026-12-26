# AI Model Architecture — Phase 4

## Overview

Phase 4 implements a **shared global machine-learning prediction engine** covering all **50 NSE Nifty stocks** across three independent intraday forecast horizons:

| Horizon | Target Definition | Completed 5-min Bars |
|---|---|---|
| `1h` | Next 1 hour within same IST trading session | 12 bars |
| `2h` | Next 2 hours within same IST trading session | 24 bars |
| `3h` | Next 3 hours within same IST trading session | 36 bars |

No overnight returns are mixed into intraday labels.

## Core Design Principles

1. **Shared Global Models:** Instead of 50 isolated stock models, each horizon uses one pooled model trained across all 50 stocks with:
   - Stock identity (`cat_symbol`, integer-encoded strictly from training categories)
   - Sector identity (`cat_sector`, integer-encoded strictly from training categories)
   - Cross-sectional ranks and market-wide features from Phase 3
   - Individual stock price, technical, volume, statistical, and temporal features
2. **Independent Prediction Heads:**
   - Direction head (multiclass probability vector `[P(DOWN), P(NEUTRAL), P(UP)]`)
   - Return quantile head (`Q10`, `Q50`, `Q90` return estimates, monotonic `Q10 ≤ Q50 ≤ Q90`)
3. **Strict Modularity:** Abstract interfaces in [interfaces.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/models/interfaces.py) (`DirectionModel`, `ReturnQuantileModel`) let any candidate algorithm be trained, evaluated, calibrated, and swapped identically.
4. **Research & Prediction Only:** Zero live broker order execution exists in Phase 4.

## Package Layout

```text
quant/models/
  __init__.py
  config.py          # Horizons, class ordering, IntradayCostConfig, NoTradeConfig
  interfaces.py      # DirectionModel & ReturnQuantileModel ABCs
  dataset.py         # Feature/label inner-join, train-only selection & imputation
  baselines.py       # MajorityClassBaseline, HistoricalFrequencyBaseline, ZeroReturnBaseline
  linear.py          # LogisticDirectionModel, RidgeReturnModel
  gbdt.py            # LightGBMDirectionModel, LightGBMQuantileModel, RandomForestDirectionModel
  calibration.py     # TemperatureCalibrator (fitted strictly on val split)
  no_trade.py        # NoTradeEngine (research decision classification)
  validation.py      # purged_chronological_splits, classification/quantile/cost metrics
  train.py           # Reproducible experiment runner + SHA-256 artifact bundling
  predictor.py       # Cached inference runner for 1 / 10 / 50 stocks
```

## Model Candidates

| Role | Direction Models | Return / Quantile Models |
|---|---|---|
| Baselines | `MajorityClassBaseline`, `HistoricalFrequencyBaseline` | `ZeroReturnBaseline` (training residual Q10/Q90) |
| Regularized Linear | `LogisticDirectionModel` (balanced weights, L2) | `RidgeReturnModel` (L2 + residual Q10/Q90) |
| Gradient Boosted Trees | `LightGBMDirectionModel` (`HistGradientBoosting` fallback) | `LightGBMQuantileModel` (pinball α=0.10/0.50/0.90) |
| Experimental Comparison | `RandomForestDirectionModel` | — |

## Deployment Split

Heavy ML dependencies (`scikit-learn`, `scipy`, `joblib`, `lightgbm`) live in `requirements-ml.txt` so Vercel serverless remains lightweight. Model training and batch inference run locally or in a persistent Python worker.

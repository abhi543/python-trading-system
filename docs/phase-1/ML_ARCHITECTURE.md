# Shared Global ML Architecture — Nifty 50 Multi-Horizon Engine

> **Phase 1 Status:** Architecture blueprint only. No models were trained and no ML libraries were added during Phase 1.

## 1. Shift from Per-Stock Ridge to Shared Global Models

- **Current (`app/services/ai_predictor.py`):** Trains a separate pure-NumPy Ridge Regression per stock on ~5 days of 5m bars to predict `30m–60m`. Good as a lightweight Vercel prototype, but limited sample size (~300 bars/model) and no cross-stock learning.
- **Target:** **Shared global models trained simultaneously across all 50 Nifty stocks** (~50× more training rows per window), enabling better generalization across volatility regimes and fewer spurious fits.

## 2. Preserving Stock & Sector Identity

To prevent a global model from treating a low-beta FMCG stock (`ITC`) identically to a high-beta bank/metal stock (`ICICIBANK`, `TATASTEEL`), include:
- **Normalized stationary features:** Returns divided by rolling volatility (`z-scored` / ATR-normalized), relative volume (`RVOL`), distance from EMA/VWAP in ATR units.
- **Static/categorical identity embeddings:** `symbol` ID (categorical native support in LightGBM/XGBoost or target-encoded rolling beta/volatility profile) and `sector_id`.
- **Cross-sectional rank features:** Within each timestamp across all 50 stocks (e.g., 1h return rank, RVOL rank, sector-relative strength).

## 3. Independent Multi-Horizon Outputs (`1h`, `2h`, `3h`)

Train **separate model pipelines per horizon** (`horizon_min` ∈ `{60, 120, 180}`):
- **Classification head:** Predicts `P(Up)`, `P(Neutral)`, `P(Down)` (or binary `P(ret > +threshold)` with probability calibration via Platt scaling / isotonic regression).
- **Regression / Quantile heads:** Predicts **Q10** (downside risk), **Q50** (median expected return), and **Q90** (upside potential) using pinball/quantile loss — giving true uncertainty bands rather than a single point target.

## 4. Candidate Model Progression

| Stage | Model Family | Role | Key Dependencies (Future Phase) |
|---|---|---|---|
| **Baseline** | Logistic Regression / Ridge | Fast benchmark; sanity check against leakage | `scikit-learn` |
| **Core Production** | **LightGBM** | Primary global tabular model (classification + Q10/Q50/Q90 quantile) | `lightgbm`, `scikit-learn` |
| **Core Production** | **XGBoost** | Secondary GBDT for ensemble diversity | `xgboost` |
| **Core Diversity** | **Random Forest** | Low-variance bagging benchmark | `scikit-learn` |
| **Experimental (Later)** | LSTM / GRU / Temporal Fusion Transformer | Sequence modeling only *after* tabular GBDTs show verified live edge | `torch` / `pytorch-forecasting` |

## 5. Validation & Leakage Prevention (Mandatory Rules)

- **Strict Walk-Forward / Purged Time-Series CV:** Never use random K-Fold. Apply **purge gap** equal to the maximum horizon (`180m`) between train and validation timestamps so future targets never leak across the split.
- **No Unfinished Candles:** Features at timestamp `t` use only bars strictly closed at or before `t`.
- **Cross-Sectional Timestamp Integrity:** All 50 stocks are split by the **same timestamp cutoff** (never train on Stock A tomorrow to predict Stock B today).
- **Evaluation Metrics:** Direction Hit Rate, **Brier Score & Log-Loss** (calibration), **MAE / RMSE**, **Pinball Loss & Q10–Q90 Coverage %** (target ~80% coverage), and simulated net-of-cost expectancy.

## 6. Model Registry & Ensemble Engine

- Register every run in **`model_versions`** (and **MLflow** once deployed) with exact `feature_ver`, `train_start/end`, validation metrics, and serialized artifact URI.
- Ensemble combines calibrated probabilities and median quantile returns across `LightGBM`, `XGBoost`, and `Logistic/Ridge` using out-of-sample inverse-log-loss weighting, feeding downstream `model_predictions` + `prediction_outcomes`.

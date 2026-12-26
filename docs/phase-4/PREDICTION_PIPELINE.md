# Prediction Pipeline — Phase 4

## Workflow

[predictor.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/quant/models/predictor.py) implements `QuantPredictor` with **strict separation** between model training and inference:

1. Load latest validated completed-bar feature snapshot per symbol (from Phase 3 `features.parquet` / DB).
2. Load versioned model bundle once per horizon (`1h`, `2h`, `3h`) and cache in memory (`_cache`) — never reloads per stock.
3. Apply training-split imputation medians and categorical vocabularies from the bundle.
4. Compute calibrated direction probabilities (`DOWN`, `NEUTRAL`, `UP`).
5. Compute monotonic return quantiles (`Q10 ≤ Q50 ≤ Q90`) and corresponding price levels (`P0 × (1 + q)`).
6. Run `NoTradeEngine.evaluate()` to classify `UP_CANDIDATE`, `DOWN_CANDIDATE`, `NO_TRADE`, `INSUFFICIENT_DATA`, or `MODEL_UNAVAILABLE` with explicit reason string.
7. Return structured prediction dicts ready for DB persistence (`model_predictions`) and secured API responses.

## Operational Guarantees

- **No retraining inside inference:** Models are trained offline/scheduled via `quant/models/train.py`.
- **Single-stock and 50-stock batch support:** `predict_batch()` handles 1, 10, or 50+ stocks cleanly in milliseconds.
- **Graceful degradation:** Missing model bundle returns `MODEL_UNAVAILABLE` instead of crashing or fabricating predictions.
- **Idempotency:** Prediction records key on `(symbol, horizon, prediction_timestamp, model_id)`.

# Phase 14 Prediction Ledger

- Persistent historical forecasts are stored in the existing `model_predictions` / `prediction_outcomes` tables (no duplicate ledger tables created).
- `GET /api/forecast-history/<symbol>` reads strictly from persisted DB records.
- Original predictions are never overwritten or deleted; losing forecasts are retained.
- Empty histories return `count: 0` with an explicit note rather than fabricated rows.

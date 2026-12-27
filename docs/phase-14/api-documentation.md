# Phase 14 API Documentation

| Endpoint | Method | Description |
|---|---|---|
| `/api/forecasts` | GET | Paginated & filterable 50-stock × 4-horizon table (`symbol`, `horizon`, `direction`, `data_quality`, `limit`, `offset`). |
| `/api/forecast/<symbol>` | GET | All 4 horizons (`30M`, `1H`, `2H`, `3H`) for one NSE stock. |
| `/api/forecast/<symbol>/<horizon>` | GET | Single stock + single horizon canonical payload. |
| `/api/forecast-performance` | GET | Purged out-of-sample metrics, baseline comparison, calibration & PI coverage. |
| `/api/forecast-history/<symbol>` | GET | Persistent logged DB history (returns empty list when none logged; never fabricated). |
| `/api/forecast-model-health` | GET | Honest per-horizon health & degradation alerts (`auto_retrain_enabled=false`). |

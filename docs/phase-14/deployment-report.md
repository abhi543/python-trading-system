# Phase 14 Deployment Report

- **Codebase:** `quant/forecasting/` (`__init__.py`, `config.py`, `targets.py`, `calibration.py`, `monitor.py`, `engine.py`), `app/services/phase14_forecast_service.py`, `app/templates/forecasts.html`.
- **Snapshot:** `app/data/phase14_snapshot.json` (served read-only by Vercel without blocking Flask or running training in serverless).
- **Routes added:**
  - UI: `/forecasts` (linked in `base.html` under **BOTS**).
  - APIs: `/api/forecasts`, `/api/forecast/<symbol>`, `/api/forecast/<symbol>/<horizon>`, `/api/forecast-performance`, `/api/forecast-history/<symbol>`, `/api/forecast-model-health`.
- **Safety:** `live_trading_enabled = False`, `auto_retrain_enabled = False`, `auto_promote_enabled = False`.
- **Next step for Phase 15:** Accumulate **30–90+ trading days** of real intraday data via `start_market_worker.bat`, re-run `python -m quant.forecasting.engine`, and evaluate real live-logged outcomes from `model_predictions` before considering any model promotion.

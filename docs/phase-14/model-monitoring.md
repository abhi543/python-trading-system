# Phase 14 Model Monitoring

Implemented in `quant/forecasting/monitor.py` and exposed at `GET /api/forecast-model-health`:
- Tracks data staleness (`stale_after_minutes = 30`).
- Tracks trading-day depth (`min_days_for_promotion = 30`).
- Flags `UNDERPERFORMS_BASELINE` if test `log_loss > baseline + 0.02`.
- Flags `INTERVAL_MISCALIBRATION` if empirical 80% PI coverage falls outside `[65%, 95%]`.
- Hard-locked safeguards: `auto_retrain_enabled = False`, `auto_promote_enabled = False`.

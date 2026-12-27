# Phase 14 Architecture

## Overview
Phase 14 adds an independent 4-horizon intraday price forecasting engine (`quant/forecasting/`) alongside the existing Phase 4–13 modules.

## Pipeline Flow
1. `quant/forecasting/targets.py` — Deduplicates candles, normalizes timestamps to `Asia/Kolkata`, builds strictly in-session targets (`30M=6`, `1H=12`, `2H=24`, `3H=36` 5m bars).
2. `quant/forecasting/engine.py` — Runs purged chronological walk-forward validation (`purge_bars == horizon_bars`), benchmarks 3 baselines vs 3 ML models independently per horizon, applies validation-only temperature calibration and residual-quantile 80% prediction intervals.
3. `quant/forecasting/monitor.py` — Evaluates staleness, history depth (`min 30 trading days`), baseline comparison, and interval coverage. Auto-retrain and auto-promotion are locked OFF.
4. `app/services/phase14_forecast_service.py` — Read-only serving layer reading `app/data/phase14_snapshot.json` without blocking Flask.
5. `app/routes/api.py` & `app/templates/forecasts.html` — Exposes 6 REST APIs and the `/forecasts` dashboard view.

## Hybrid Trading Boundary
- Phase 14 **only produces forecasts**.
- It cannot place broker orders, modify risk limits, or override `app/services/permission_gate.py`.

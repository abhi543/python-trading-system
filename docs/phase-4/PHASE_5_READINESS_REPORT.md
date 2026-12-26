# Phase 5 Readiness Report

## What Is Ready Now

- **Persistent Storage:** Neon PostgreSQL live at Alembic head `0003_phase4_models` (all Phase 2, 3, and 4 tables migrated safely).
- **Data Pipeline:** MarketDataProvider abstraction + Yahoo Finance adapter + CandleValidator + local `start_market_worker.bat` ready to accumulate daily 5m candles for all 50 Nifty stocks.
- **Feature Engine:** Phase 3 modular feature pipeline (`299` columns, leakage-audited, Parquet snapshots).
- **ML Prediction Engine:** Modular `quant/models/` suite comparing Baselines, Logistic Regression, Ridge Regression, LightGBM (direction + Q10/Q50/Q90), and Random Forest with purged chronological validation, temperature calibration, NSE cost modeling, and `NoTradeEngine`.
- **Governance:** SHA-256 checksummed model bundles, `VALIDATION` default status, zero auto-promotion, zero automated live trading.

## Critical Blockers Before Live Confidence / Phase 5

1. **Data History Depth (Top Priority):** Only **5 IST trading days** exist in `nifty50_v1`. Accumulate **30–90+ trading days** of validated 5m candles via the market worker (or add a historical provider with longer 5m retention) before trusting any out-of-sample metric or promoting any model to `PRODUCTION`.
2. **Multi-Fold Regime Coverage:** Re-run `purged_chronological_splits(n_splits=5)` once history depth permits, evaluating trending, sideways, volatile, bullish, and bearish regimes separately.
3. **Edge Verification After Costs:** Do not move to live trading research until a calibrated model beats `baseline_class_freq` and `baseline_zero_return` consistently out-of-sample **with positive net expectancy after NSE intraday costs**.
4. **Frontend UI Wiring:** Connect the 5 planned dashboard views to the completed Phase 4 FastAPI endpoints once the FastAPI worker host is reachable by the frontend.
5. **No Live Broker Orders:** Phase 4 remains strictly research and paper-only.

> **Stop Rule:** Phase 5 has **not** been started.

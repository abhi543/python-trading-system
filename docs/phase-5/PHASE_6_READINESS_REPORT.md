# Phase 6 Readiness Report

## Ready Now
- Full Phase 5 intelligence stack (`quant/intelligence/`), Neon PostgreSQL schema (`0004_phase5_intelligence`), FastAPI `/api/intelligence/*`, and live `/ai-lab` UI upgrades.
- Honest comparative backtesting framework (Phase 4 best single vs. simple ensemble vs. validation-weighted ensemble).
- Immutable `prediction_outcomes` matcher (`accountability.py`).

## Mandatory Gate Before Phase 6
1. Collect **30–90+ IST trading days** of validated 5m candles via `start_market_worker.bat`.
2. Re-run `quant.models.train` and `quant.intelligence.pipeline` to verify whether Phase 5 **actually improves** out-of-sample log-loss, calibration, coverage, and net expectancy after NSE costs.
3. Run `match_due_prediction_outcomes()` daily after market close to populate real live `prediction_outcomes`.
4. Do **not** begin Phase 6 or live broker execution until explicit user approval.

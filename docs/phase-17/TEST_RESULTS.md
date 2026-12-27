# Phase 17 Test Results
Covered by `tests/test_phase17_risk_intelligence.py`:
- Portfolio exposure & concentration alerts.
- Dynamic risk adjustment clamping (`<= 1.0`), drawdown halt, broker inconsistency block.
- Tick-size & stop-loss direction validation, cost-aware R:R.
- Atomic idempotent approvals & concurrent thread safety.
- Synthetic stress tests.
- All 5 `/api/risk/v2/*` endpoints and `/risk-center` UI.

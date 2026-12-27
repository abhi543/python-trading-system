# API Documentation — Phase 10

- `POST /api/platform/risk-plan` — Runs `evaluate_trade_approval()` with user-supplied `RiskProfile`, returning decision, whole-share quantity, risk budget, remaining daily risk, 10 check states, and plain-English reasons.
- `POST /api/platform/risk-calc` — Existing Phase 7 transparent position-risk calculator (preserved).

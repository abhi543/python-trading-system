# Phase 17 API Documentation
| Endpoint | Method | Description |
|---|---|---|
| `/api/risk/v2/portfolio` | GET | Real paper-book exposure, margin, drawdown & alerts. |
| `/api/risk/v2/stress-test` | GET | 8 synthetic stress scenarios against current paper exposure. |
| `/api/risk/v2/evaluate` | POST | Atomic pre-trade evaluation returning `APPROVED` / `APPROVED_WITH_REDUCED_SIZE` / `REJECTED` / `TEMPORARILY_BLOCKED` / `MANUAL_REVIEW_REQUIRED`. |
| `/api/risk/v2/audit-log` | GET | Append-only risk decision audit history. |
| `/api/risk/v2/health` | GET | Shadow-mode status, config version, Zerodha `NOT_CONNECTED`. |

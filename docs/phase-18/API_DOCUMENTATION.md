# Phase 18 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/execution/v2/health` | GET | OMS mode, Zerodha status, state counts, halt flag. |
| `/api/execution/v2/orders` | GET | Order monitor & lifecycle histories. |
| `/api/execution/v2/submit` | POST | Idempotent risk-authorized paper/shadow submission. |
| `/api/execution/v2/reconcile` | GET | Internal vs broker reconciliation report. |
| `/api/execution/v2/halt` | POST | Emergency stop for new entries (no blind liquidation). |

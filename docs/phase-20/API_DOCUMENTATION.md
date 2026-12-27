# Phase 20 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/positions/v2/active` | GET | Real open paper positions from DB. |
| `/api/positions/v2/evaluate` | POST | Evaluate one position and return one of 7 audited decisions. |
| `/api/positions/v2/history` | GET | Immutable position management decision audit trail. |
| `/api/positions/v2/kill-switch` | POST | Pause automated position actions without blind liquidation. |
| `/api/positions/v2/health` | GET | Mode, live-trading lock & configurable rule snapshot. |

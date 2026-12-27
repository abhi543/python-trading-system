# Phase 21 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/performance/v2/overview` | GET | Realized net P&L, drawdown, costs & degradation alerts. |
| `/api/performance/v2/strategies` | GET | Conservative strategy classifications (`min_trades=20`). |
| `/api/performance/v2/models` | GET | Phase 14 horizon benchmarks & Phase 15 observed 1H by regime. |
| `/api/performance/v2/candidates` | GET/POST | Isolated shadow candidate registry (`auto_promote=false`). |
| `/api/performance/v2/health` | GET | Governance flags (`auto_modify_live=false`). |

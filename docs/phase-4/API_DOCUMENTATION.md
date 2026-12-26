# API Documentation — Phase 4

All Phase 4 endpoints are mounted in [app/fastapi_app.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/fastapi_app.py) alongside Phase 2 and Phase 3 endpoints. Existing Flask routes (`/`, `/bot`, `/health`) remain unchanged.

## Authentication

- Read endpoints require standard service/API key authentication where configured.
- Mutating admin endpoints (`POST /api/models/train`, `validate`, `promote`) require admin authentication headers (`app/security.py`).
- No stack traces, credentials, or internal secrets are returned in error responses.

## Endpoints

### Model Management
| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/models/health` | Loaded bundle status, DB connectivity, artifact root status |
| `GET` | `/api/models/registry` | All registered models and lifecycle statuses |
| `GET` | `/api/models/versions` | Available model versions grouped by horizon |
| `GET` | `/api/models/performance` | Validation and out-of-sample test metrics |
| `GET` | `/api/models/training-runs` | Historical training runs and split metadata |
| `POST` | `/api/models/train` | Trigger controlled offline training run (admin auth) |
| `POST` | `/api/models/validate` | Run validation check on a registered model (admin auth) |
| `POST` | `/api/models/promote` | Promote an `APPROVED`/`VALIDATION` model to `PRODUCTION` (admin auth) |

### Predictions & Accountability
| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/predictions/latest` | Latest forecasts across all available Nifty 50 stocks |
| `GET` | `/api/predictions/{symbol}` | Latest `1h`/`2h`/`3h` forecast for a single symbol |
| `GET` | `/api/predictions/{symbol}/history` | Historical predictions and realized outcomes |
| `GET` | `/api/predictions/market-overview` | Aggregated bullish/bearish/NO_TRADE counts and data health |
| `GET` | `/api/predictions/no-trade` | Stocks currently gated by `NoTradeEngine` with reason codes |
| `GET` | `/api/predictions/performance` | Realized forecast accuracy, coverage, and horizon breakdown |

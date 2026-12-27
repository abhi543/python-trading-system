# API Documentation — Phase 7

New Flask endpoints (`app/routes/api.py`):
- `GET /api/platform/market` — Indices, regime, breadth, sector rankings from Neon.
- `POST /api/platform/risk-calc` — Transparent NSE intraday position-risk calculator.
- `GET /api/platform/data-health` — Live Neon table counts, freshness age, and integration status.

Existing Phase 1–6 Flask (`/api/ai-lab/*`, `/api/quote/*`, `/api/bot/*`) and auth-protected FastAPI endpoints (`/api/data-health`, `/api/features/*`, `/api/models/*`, `/api/predictions/*`, `/api/intelligence/*`, `/api/accountability/*`, `/api/monitoring/*`, `/api/learning/*`, `/api/paper/*`) remain intact.

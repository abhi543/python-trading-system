# API Documentation — Phase 6

Auth-protected FastAPI endpoints (`X-API-Key`):
- `GET /api/accountability/overview`, `/predictions`, `/outcomes`, `/performance`
- `GET /api/monitoring/model-health`, `/drift`
- `GET /api/learning/status`
- `POST /api/learning/retraining-requests`
- `GET /api/paper/performance`

Public read-only Flask endpoint (lightweight Neon PostgreSQL query for Vercel):
- `GET /api/ai-lab/accountability`

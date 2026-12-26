# API Documentation — Phase 5

All FastAPI endpoints in [app/fastapi_app.py](file:///c:/python/python_marathon/generalist/apps/complete/Trading/app/fastapi_app.py) require worker/admin authentication (`X-API-Key`):

- `GET /api/intelligence/overview`
- `GET /api/intelligence/regime` & `/regime/history`
- `GET /api/intelligence/ensemble` & `/ensemble/performance`
- `GET /api/intelligence/quality`
- `GET /api/intelligence/opportunities` & `/opportunities/{horizon_or_symbol}`
- `GET /api/intelligence/no-trade`
- `GET /api/intelligence/model-health` & `/model-drift`
- `GET /api/intelligence/prediction-accountability`
- `GET /api/intelligence/performance-comparison`

Public read-only Flask endpoint (lightweight Neon PostgreSQL query, zero ML deps on Vercel):
- `GET /api/ai-lab/intelligence`
